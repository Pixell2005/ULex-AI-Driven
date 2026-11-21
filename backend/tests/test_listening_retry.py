from final_stabilization_test_support import historical_inventory
from tts_reuse_test_support import ColdAudioCache
from writing_diag_test_support import historical_writing_file
from speaking_quote_test_support import without_speaking_quote
"""Bounded same-turn recovery and cleanup, entirely offline."""
import asyncio
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
import httpx
import openai
from tts_concurrent_test_support import without_tts_concurrent
from app.services import listening_audio as audio
from app.core import listening_tts_diagnostics as diag
from test_listening_provider_diagnostics import REQUEST, status_error

SCRIPT = '\n'.join(f'Speaker {i % 2 + 1}: This is English test turn number {i + 1}.' for i in range(12))


def response(index):
    return NS(headers={'content-type':'audio/mpeg'}, read=lambda: bytes([index + 1]) * 4)


def timeout(wrapped=False):
    error = httpx.ReadTimeout('DO_NOT_LOG_TIMEOUT', request=REQUEST)
    if not wrapped:
        return error
    wrapper = openai.APITimeoutError(REQUEST)
    wrapper.__cause__ = error
    return wrapper


class RetryTests(ColdAudioCache,unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.events=[]; self.calls=[]; self.created=[]

    def client(self, label, items=None, create=None, close=None):
        async def speech(**kwargs):
            self.calls.append(kwargs.copy()); self.events.append(label+':call')
            item=items.pop(0)
            if isinstance(item,BaseException): raise item
            return item
        async def cleanup(): self.events.append(label+':close')
        return NS(audio=NS(speech=NS(create=AsyncMock(side_effect=create or speech))), close=AsyncMock(side_effect=close or cleanup))

    async def run_audio(self, clients, *, decode=None, encode=None):
        audio.SEGMENT_CACHE=audio.SegmentCache()
        def factory(**kwargs):
            self.assertEqual(kwargs,{'max_retries':0,'timeout':60.0})
            self.events.append('factory'); client=clients.pop(0); self.created.append(client); return client
        with patch.object(audio.provider,'_get_client',side_effect=factory) as factory_mock, \
             patch.object(audio,'decode_mp3',side_effect=decode or (lambda body:body)), \
             patch.object(audio,'encode_mp3',side_effect=encode or (lambda pcm:pcm)) as encoded, \
             patch.object(diag.logger,'warning') as warning, patch.object(diag.logger,'info') as info:
            try: result=await audio.generate_listening_audio(SCRIPT,'B1',AsyncMock())
            except BaseException as error: result=error
        self.assertIsNone(diag.current.get())
        return result,encoded,factory_mock,warning,info

    def assert_failure(self,result):
        self.assertIsInstance(result,audio.AudioFailure)
        self.assertEqual(str(result),'Listening audio could not be generated.')

    async def test_twelve_turn_success_exactly_twelve_calls_and_one_close(self):
        client=self.client('a',[response(i) for i in range(12)])
        result,_,factory,warning,info=await self.run_audio([client])
        self.assertIsInstance(result,bytes); self.assertEqual(len(self.calls),12)
        factory.assert_called_once(); client.close.assert_awaited_once(); warning.assert_not_called()
        self.assertFalse(any('listening_tts_retry' in str(c) for c in info.call_args_list))

    async def test_second_turn_recovers_once_same_arguments_pcm_order_and_no_duplicate(self):
        first=self.client('a',[response(0),timeout(True)])
        replacement=self.client('b',[response(i) for i in range(1,12)])
        result,encoded,factory,_,_=await self.run_audio([first,replacement])
        self.assertIsInstance(result,bytes); self.assertEqual(len(self.calls),13)
        self.assertEqual(self.calls[1],self.calls[2])
        expected=b''.join((b'\0'*(audio.RATE*200//1000*2) if i else b'') + bytes([i+1])*4 for i in range(12))
        self.assertEqual(result,expected); encoded.assert_called_once_with(expected)
        self.assertEqual([call['input'] for call in self.calls], [t.text for t in audio.parse_turns(SCRIPT)][:2]+[t.text for t in audio.parse_turns(SCRIPT)][1:])
        self.assertEqual(self.events[:5],['factory','a:call','a:call','a:close','factory'])
        self.assertEqual(factory.call_count,2); first.close.assert_awaited_once(); replacement.close.assert_awaited_once()

    async def test_retry_read_timeout_stops_immediately(self):
        a=self.client('a',[response(0),timeout()]); b=self.client('b',[timeout()])
        result,encoded,factory,_,_=await self.run_audio([a,b])
        self.assert_failure(result); self.assertEqual(result.category,'PROVIDER'); self.assertEqual(len(self.calls),3)
        self.assertEqual(factory.call_count,2); encoded.assert_not_called()
        a.close.assert_awaited_once(); b.close.assert_awaited_once()

    async def test_later_eighth_turn_timeout_has_no_second_retry(self):
        a=self.client('a',[response(0),timeout()]); b=self.client('b',[*[response(i) for i in range(1,7)],timeout()])
        result,encoded,factory,_,_=await self.run_audio([a,b])
        self.assert_failure(result); self.assertEqual(len(self.calls),9); self.assertEqual(factory.call_count,2)
        encoded.assert_not_called(); b.close.assert_awaited_once()

    async def test_non_retryable_provider_types_never_replace_client(self):
        for error in [httpx.ConnectTimeout('private'),httpx.WriteTimeout('private'),httpx.PoolTimeout('private'),openai.APITimeoutError(REQUEST),openai.APIConnectionError(request=REQUEST),status_error(openai.BadRequestError,400),status_error(openai.RateLimitError,429),status_error(openai.AuthenticationError,401),status_error(openai.PermissionDeniedError,403),status_error(openai.NotFoundError,404),status_error(openai.ConflictError,409),status_error(openai.UnprocessableEntityError,422),status_error(openai.APIStatusError,418),status_error(openai.InternalServerError,503),RuntimeError('private')]:
            with self.subTest(kind=type(error).__name__):
                a=self.client('a',[error]); before=len(self.calls)
                result,encoded,factory,_,_=await self.run_audio([a])
                self.assert_failure(result); factory.assert_called_once(); self.assertEqual(len(self.calls)-before,1)
                a.close.assert_awaited_once(); encoded.assert_not_called()

    async def test_media_error_no_retry_and_cleanup(self):
        a=self.client('a',[NS(headers={'content-type':'text/html'},read=lambda:b'bad'),*[response(i) for i in range(1,12)]])
        result,encoded,factory,_,_=await self.run_audio([a])
        self.assert_failure(result); self.assertEqual(result.category,'MEDIA'); factory.assert_called_once()
        encoded.assert_not_called(); a.close.assert_awaited_once()

    async def test_decode_failure_no_retry_and_cleanup(self):
        a=self.client('a',[response(i) for i in range(12)])
        def fail(_): raise audio.AudioFailure('DECODE')
        result,encoded,factory,_,_=await self.run_audio([a],decode=fail)
        self.assert_failure(result); self.assertEqual(result.category,'DECODE'); factory.assert_called_once()
        encoded.assert_not_called(); a.close.assert_awaited_once()

    async def test_encode_failure_no_retry_and_cleanup(self):
        a=self.client('a',[response(i) for i in range(12)])
        def fail(_): raise audio.AudioFailure('ENCODE')
        result,_,factory,_,_=await self.run_audio([a],encode=fail)
        self.assert_failure(result); self.assertEqual(result.category,'ENCODE'); factory.assert_called_once(); a.close.assert_awaited_once()

    async def test_combine_failure_no_retry_and_cleanup(self):
        a=self.client('a',[response(i) for i in range(12)])
        with patch.object(audio,'MAX_SECONDS',.1): result,encoded,factory,_,_=await self.run_audio([a])
        self.assert_failure(result); self.assertEqual(result.category,'COMBINE'); factory.assert_called_once()
        encoded.assert_not_called(); a.close.assert_awaited_once()

    async def test_close_errors_do_not_replace_success_failure_or_recovery(self):
        async def broken(): raise RuntimeError('DO_NOT_LOG_CLEANUP')
        a=self.client('a',[response(i) for i in range(12)],close=broken)
        result,*_=await self.run_audio([a]); self.assertIsInstance(result,bytes)
        a=self.client('a',[RuntimeError('private')],close=broken)
        result,*_=await self.run_audio([a]); self.assert_failure(result)
        a=self.client('a',[timeout()],close=broken); b=self.client('b',[response(i) for i in range(12)],close=broken)
        result,*_=await self.run_audio([a,b]); self.assertIsInstance(result,bytes)

    async def test_replacement_creation_failure_closes_failed_client_and_fails_safely(self):
        a=self.client('a',[timeout()])
        with patch.object(audio.provider,'_get_client',side_effect=[a,RuntimeError('DO_NOT_LOG_CONFIG')]):
            with self.assertRaises(audio.AudioFailure) as failed: await audio.generate_listening_audio(SCRIPT,'B1',AsyncMock())
        self.assertEqual(failed.exception.category,'CONFIG'); a.close.assert_awaited_once()

    async def test_cancellation_closes_client_and_propagates(self):
        started=asyncio.Event()
        async def pending(**_): started.set(); await asyncio.Event().wait()
        a=self.client('a',create=pending)
        with patch.object(audio.provider,'_get_client',return_value=a):
            task=asyncio.create_task(audio.generate_listening_audio(SCRIPT,'B1',AsyncMock()))
            await started.wait(); task.cancel()
            with self.assertRaises(asyncio.CancelledError): await task
        a.close.assert_awaited_once(); self.assertIsNone(diag.current.get())

    async def test_cleanup_self_cancellation_does_not_replace_success(self):
        async def cancel_close(): raise asyncio.CancelledError()
        a=self.client('a',[response(i) for i in range(12)],close=cancel_close)
        result,*_=await self.run_audio([a]); self.assertIsInstance(result,bytes)

    async def test_stalled_cleanup_is_bounded(self):
        async def stalled(): await asyncio.Event().wait()
        a=self.client('a',close=stalled)
        await asyncio.wait_for(audio.close_client(a),timeout=2)
        a.close.assert_awaited_once()

    async def test_sink_failure_does_not_disable_retry(self):
        a=self.client('a',[timeout()]); b=self.client('b',[response(i) for i in range(12)])
        # Override the runner's safe sinks at the actual logger method boundary.
        original=diag.retry
        def broken_sink(value):
            with patch.object(diag.logger,'info',side_effect=RuntimeError('private')): original(value)
        with patch.object(diag,'retry',side_effect=broken_sink): result,*_=await self.run_audio([a,b])
        self.assertIsInstance(result,bytes)

    async def test_retry_metadata_is_fixed_and_private(self):
        a=self.client('a',[timeout(True)]); b=self.client('b',[response(i) for i in range(12)])
        result,_,_,warning,info=await self.run_audio([a,b])
        self.assertIsInstance(result,bytes)
        logs='\n'.join(call.args[0] % call.args[1:] for call in warning.call_args_list+info.call_args_list)
        self.assertIn('retry_attempted=true retry_reason=READ_TIMEOUT retry_succeeded=false',logs)
        self.assertIn('retry_succeeded=true',logs)
        for private in [SCRIPT,'DO_NOT_LOG','nova','onyx','Authorization','session_id','user_id','https://']: self.assertNotIn(private,logs)


class PreservationTests(unittest.TestCase):
    def test_only_approved_production_scope(self):
        root=Path(__file__).resolve().parents[2]
        before=json.loads((root/'docs/tts-retry-baseline.json').read_text())
        now={p.relative_to(root).as_posix():hashlib.sha256(without_speaking_quote(p.relative_to(root).as_posix(),without_tts_concurrent(p.relative_to(root).as_posix(),p.read_bytes()))).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (root/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts and historical_writing_file(p)}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},{'backend/app/services/listening_audio.py','backend/app/core/listening_tts_diagnostics.py'})

    def test_audio_integrity_parser_and_outer_timeout_ast_unchanged(self):
        root=Path(__file__).resolve().parents[2]
        before=ast.parse((root/'docs/tts-retry-before-listening_audio.py.txt').read_text())
        now=ast.parse(without_tts_concurrent('backend/app/services/listening_audio.py',(root/'backend/app/services/listening_audio.py').read_bytes()).decode())
        for name in ['AudioFailure','Turn','parse_turns','decode_mp3','encode_mp3','generate_listening_audio']:
            self.assertEqual(ast.dump(next(n for n in before.body if getattr(n,'name',None)==name)),ast.dump(next(n for n in now.body if getattr(n,'name',None)==name)),name)
        # The entire media/decode/combine/encode block stays byte-identical.
        marker="            observe.stage('LISTENING_TTS_MEDIA')"
        a=(root/'docs/tts-retry-before-listening_audio.py.txt').read_text().split(marker)[1].split('    except AudioFailure:')[0]
        b=without_tts_concurrent('backend/app/services/listening_audio.py',(root/'backend/app/services/listening_audio.py').read_bytes()).decode().replace('\r\n','\n').split(marker)[1].split('    except AudioFailure:')[0]
        self.assertEqual(a,b)
