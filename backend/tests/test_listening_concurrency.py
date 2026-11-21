from final_stabilization_test_support import historical_inventory
from tts_reuse_test_support import ColdAudioCache
from tts_reuse_test_support import without_tts_reuse
from writing_diag_test_support import historical_writing_file
from speaking_quote_test_support import without_speaking_quote
"""Two-worker dialogue acquisition, fake providers/time only."""
import asyncio
import ast
import hashlib
import json
from pathlib import Path
import re
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
import httpx
import openai
from app.services import listening_audio as audio
from app.core import listening_tts_diagnostics as diag
from test_listening_retry import SCRIPT, timeout, response
from test_listening_provider_diagnostics import status_error


def index_of(kwargs): return int(re.search(r'number (\d+)',kwargs['input']).group(1))-1


class ConcurrentTests(ColdAudioCache,unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.active=0; self.maximum=0; self.calls=[]; self.completed=[]; self.cancelled=[]; self.clients=[]; self.closes=[]

    def client(self, operation):
        async def create(**kwargs):
            index=index_of(kwargs); self.calls.append((index,kwargs)); self.active+=1
            self.maximum=max(self.maximum,self.active)
            try:
                result=await operation(index)
                self.completed.append(index)
                return result
            except asyncio.CancelledError:
                self.cancelled.append(index); raise
            finally: self.active-=1
        async def close():
            self.assertEqual(self.active,0,'Client closed while sibling still using it')
            self.closes.append(len(self.calls))
        client=NS(audio=NS(speech=NS(create=AsyncMock(side_effect=create))),close=AsyncMock(side_effect=close))
        self.clients.append(client); return client

    async def run_audio(self, clients, script=SCRIPT, decode=None):
        audio.SEGMENT_CACHE=audio.SegmentCache()
        with patch.object(audio.provider,'_get_client',side_effect=clients) as factory, patch.object(audio,'decode_mp3',side_effect=decode or (lambda b:b)), patch.object(audio,'encode_mp3',side_effect=lambda pcm:pcm) as encode, patch.object(diag.logger,'warning') as warning, patch.object(diag.logger,'info') as info:
            try: result=await audio.generate_listening_audio(script,'B1',AsyncMock())
            except BaseException as error: result=error
        for call in factory.call_args_list: self.assertEqual(call.kwargs,{'max_retries':0,'timeout':60.0})
        self.assertEqual(self.active,0)
        return result,encode,factory,warning,info

    def assert_audio(self,result):
        self.assertEqual(result,b''.join((b'\0'*9600 if i else b'')+bytes([i+1])*4 for i in range(12)))

    async def ordinary(self,index):
        await asyncio.sleep(0); return response(index)

    async def test_twelve_calls_two_inflight_exact_arguments_order_pauses_and_no_duplication(self):
        result,encode,factory,_,_=await self.run_audio([self.client(self.ordinary)])
        self.assert_audio(result); self.assertEqual(self.maximum,2); self.assertEqual(len(self.calls),12)
        expected=audio.parse_turns(SCRIPT)
        for index,kwargs in self.calls:
            self.assertEqual(kwargs['input'],expected[index].text); self.assertEqual(kwargs['voice'],expected[index].voice)
            self.assertEqual(kwargs['response_format'],'mp3')
        factory.assert_called_once(); encode.assert_called_once_with(result); self.clients[0].close.assert_awaited_once()

    async def test_shuffled_completion_keeps_index_order(self):
        first=asyncio.Event()
        async def shuffled(index):
            if index==0: await first.wait()
            else:
                await asyncio.sleep(0)
                if index==5: first.set()
            return response(index)
        result,*_=await self.run_audio([self.client(shuffled)])
        self.assertNotEqual(self.completed,list(range(12))); self.assert_audio(result); self.assertEqual(self.maximum,2)

    async def test_seventh_turn_timeout_fresh_client_same_turn_one_retry(self):
        async def first(index):
            await asyncio.sleep(0)
            if index==6: raise timeout(True)
            return response(index)
        result,_,factory,_,_=await self.run_audio([self.client(first),self.client(self.ordinary)])
        self.assert_audio(result); self.assertEqual(len(self.calls),13); self.assertEqual(self.maximum,2)
        repeated=[kwargs for i,kwargs in self.calls if i==6]
        self.assertEqual(len(repeated),2); self.assertEqual(repeated[0],repeated[1]); self.assertEqual(factory.call_count,2)
        for client in self.clients: client.close.assert_awaited_once()

    async def test_two_simultaneous_timeouts_only_one_budget_no_background_work(self):
        both=asyncio.Event()
        async def failing(index):
            if self.active==2: both.set()
            await both.wait(); raise timeout()
        result,encode,factory,warning,_=await self.run_audio([self.client(failing),self.client(self.ordinary)])
        self.assertIsInstance(result,audio.AudioFailure); self.assertEqual(result.category,'PROVIDER')
        self.assertEqual(len(self.calls),2); self.assertLessEqual(factory.call_count,2); encode.assert_not_called()
        self.clients[0].close.assert_awaited_once()
        self.assertEqual(warning.call_args.args[2:4],('LISTENING_TTS_PROVIDER','PROVIDER'))

    async def test_retry_timeout_does_not_retry_again(self):
        async def failing(index):
            await asyncio.sleep(0)
            if index==1: raise timeout()
            return response(index)
        result,encode,factory,_,_=await self.run_audio([self.client(failing),self.client(failing)])
        self.assertIsInstance(result,audio.AudioFailure); self.assertEqual(factory.call_count,2)
        self.assertEqual(sum(i==1 for i,_ in self.calls),2); self.assertLessEqual(len(self.calls),13); encode.assert_not_called()

    async def test_later_timeout_after_recovery_has_no_second_retry(self):
        async def initial(index):
            await asyncio.sleep(0)
            if index==1: raise timeout()
            return response(index)
        async def later(index):
            await asyncio.sleep(0)
            if index==7: raise timeout()
            return response(index)
        result,encode,factory,_,_=await self.run_audio([self.client(initial),self.client(later)])
        self.assertIsInstance(result,audio.AudioFailure); self.assertEqual(factory.call_count,2)
        self.assertEqual(sum(i==1 for i,_ in self.calls),2); self.assertEqual(sum(i==7 for i,_ in self.calls),1); encode.assert_not_called()

    async def test_terminal_http_errors_no_retry_cancel_and_await_sibling(self):
        for kind,code in [(openai.RateLimitError,429),(openai.BadRequestError,400),(openai.InternalServerError,503)]:
            with self.subTest(code=code):
                both=asyncio.Event(); old=len(self.calls)
                async def operation(index):
                    if self.active==2: both.set()
                    await both.wait()
                    if index==0: raise status_error(kind,code)
                    await asyncio.Event().wait()
                result,encode,factory,_,_=await self.run_audio([self.client(operation)])
                self.assertIsInstance(result,audio.AudioFailure); factory.assert_called_once(); encode.assert_not_called()
                self.assertEqual(len(self.calls)-old,2); self.assertIn(1,self.cancelled); self.clients[-1].close.assert_awaited_once()

    async def test_first_terminal_error_wins_over_sibling_cleanup_error(self):
        both=asyncio.Event()
        async def operation(index):
            if self.active==2: both.set()
            await both.wait()
            if index==0: raise audio.AudioFailure('CONFIG')
            try: await asyncio.Event().wait()
            except asyncio.CancelledError: raise audio.AudioFailure('INTERNAL')
        result,_,_,warning,_=await self.run_audio([self.client(operation)])
        self.assertEqual(result.category,'CONFIG'); self.assertEqual(warning.call_args.args[4],0)

    async def test_media_decode_failures_do_not_retry_or_return_partial_audio(self):
        for media in [True,False]:
            with self.subTest(media=media):
                async def operation(index):
                    await asyncio.sleep(0)
                    return NS(headers={'content-type':'text/html'},read=lambda:b'bad') if media and index==0 else response(index)
                def decode(body):
                    if not media: raise audio.AudioFailure('DECODE')
                    return body
                result,encode,factory,_,_=await self.run_audio([self.client(operation)],decode=decode)
                self.assertIsInstance(result,audio.AudioFailure); self.assertEqual(result.category,'MEDIA' if media else 'DECODE')
                factory.assert_called_once(); encode.assert_not_called(); self.clients[-1].close.assert_awaited_once()

    async def cancel_run(self, deadline=False):
        both=asyncio.Event()
        async def operation(index):
            if self.active==2: both.set()
            await asyncio.Event().wait()
        client=self.client(operation)
        actual_wait_for=asyncio.wait_for
        async def controlled_wait_for(awaitable,timeout):
            if timeout!=180: return await actual_wait_for(awaitable,timeout)
            task=asyncio.create_task(awaitable)
            await both.wait(); task.cancel()
            try: await task
            except asyncio.CancelledError: raise TimeoutError() from None
        with patch.object(audio.provider,'_get_client',return_value=client), patch.object(diag.logger,'warning'), patch.object(audio.asyncio,'wait_for',side_effect=controlled_wait_for if deadline else actual_wait_for):
            task=asyncio.create_task(audio.generate_listening_audio(SCRIPT,'B1',AsyncMock()))
            if deadline:
                with self.assertRaises(audio.AudioFailure) as failed: await task
                self.assertEqual(failed.exception.category,'TIMEOUT')
            else:
                await both.wait(); task.cancel()
                with self.assertRaises(asyncio.CancelledError): await task
        client.close.assert_awaited_once(); self.assertEqual(self.active,0); self.assertEqual(sorted(self.cancelled),[0,1])

    async def test_caller_cancellation_drains_children_and_client(self): await self.cancel_run()

    async def test_whole_180_deadline_drains_children_and_client(self): await self.cancel_run(True)

    async def test_narrator_is_still_serial(self):
        script='The family arrives home after their morning school lessons. They prepare their evening dinner together in the kitchen.\n\nThe family arrives home after their morning school lessons. They prepare their evening dinner together in the kitchen.'
        active=0;maximum=0;calls=[]
        async def create(**kwargs):
            nonlocal active,maximum
            active+=1;maximum=max(maximum,active);calls.append(kwargs)
            await asyncio.sleep(0);active-=1;return response(0)
        client=NS(audio=NS(speech=NS(create=AsyncMock(side_effect=create))),close=AsyncMock())
        result,*_=await self.run_audio([client],script)
        self.assertIsInstance(result,bytes);self.assertEqual(maximum,1)
        self.assertEqual([c['input'] for c in calls],list(dict.fromkeys(c.text for c in audio.narration_chunks(script))))
        self.assertEqual(result,b'\1'*4+b'\0'*(audio.RATE*550//1000*2)+b'\1'*4)
        client.close.assert_awaited_once()

    async def test_installed_sdk_shares_async_client_for_two_calls(self):
        active=0;maximum=0;both=asyncio.Event()
        async def handler(request):
            nonlocal active,maximum
            active+=1;maximum=max(maximum,active)
            if active==2: both.set()
            try:
                await both.wait();return httpx.Response(200,content=b'fixture',headers={'content-type':'audio/mpeg'})
            finally:active-=1
        transport=httpx.MockTransport(handler)
        async with openai.AsyncOpenAI(api_key='offline-fixture',max_retries=0,timeout=60.0,http_client=httpx.AsyncClient(transport=transport)) as client:
            await asyncio.gather(*(client.audio.speech.create(input='Offline text',voice=voice,model='tts-1',response_format='mp3') for voice in ['nova','onyx']))
            self.assertEqual(maximum,2)
        self.assertTrue(client.is_closed())

    async def test_virtual_timing_progresses_other_turns_while_seventh_times_out(self):
        now=0; pending=[];attempts={};slow_seen=asyncio.Event();completed_while_slow=[]
        async def virtual(index):
            attempts[index]=attempts.get(index,0)+1
            duration=60 if index==6 and attempts[index]==1 else 10 if index==6 else 20
            future=asyncio.get_running_loop().create_future();pending.append((now+duration,index,future,attempts[index]))
            if index==6 and attempts[index]==1:slow_seen.set()
            await future
            if index==6 and attempts[index]==1:raise timeout()
            if slow_seen.is_set() and attempts.get(6)==1 and index!=6:completed_while_slow.append(index)
            return response(index)
        clients=[self.client(virtual),self.client(virtual)]
        task=asyncio.create_task(self.run_audio(clients))
        for _ in range(2000):
            for _ in range(12): await asyncio.sleep(0)
            if task.done():break
            live=[p for p in pending if not p[2].done()]
            if live:
                now=min(p[0] for p in live)
                for deadline,_,future,_ in live:
                    if deadline==now:future.set_result(None)
        self.assertTrue(task.done(),'Virtual scheduler did not settle')
        result,*_=await task;self.assert_audio(result)
        serial=11*20+60+10
        self.assertEqual(serial,290);self.assertLess(now,180);self.assertLess(now,serial)
        self.assertTrue(completed_while_slow);self.assertEqual(self.maximum,2);self.assertEqual(len(self.calls),13)
        root=Path(__file__).resolve().parents[2]
        (root/'docs/tts-concurrent-timing-evidence.json').write_text(json.dumps({'serialSeconds':serial,'concurrentSeconds':now,'maxInFlight':self.maximum,'calls':len(self.calls),'otherTurnsProgressedWhileSlow':True},indent=2))


class PreservationTests(unittest.TestCase):
    def test_scope_and_integrity_functions_unchanged(self):
        root=Path(__file__).resolve().parents[2];before=json.loads((root/'docs/tts-concurrent-baseline.json').read_text())
        current={p.relative_to(root).as_posix():hashlib.sha256(without_speaking_quote(p.relative_to(root).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (root/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts and historical_writing_file(p)}
        current=historical_inventory(current,before)
        self.assertEqual({n for n in set(before)|set(current) if before.get(n)!=current.get(n)},{'backend/app/services/listening_audio.py'})
        original=ast.parse((root/'docs/tts-concurrent-before-listening_audio.py.txt').read_text());now=ast.parse(without_tts_reuse('backend/app/services/listening_audio.py',(root/'backend/app/services/listening_audio.py').read_bytes()).decode())
        for name in ['AudioFailure','Turn','parse_turns','decode_mp3','encode_mp3','close_client','generate_listening_audio']:
            self.assertEqual(ast.dump(next(n for n in original.body if getattr(n,'name',None)==name)),ast.dump(next(n for n in now.body if getattr(n,'name',None)==name)),name)
