from final_stabilization_test_support import historical_inventory
"""Bounded private PCM reuse, deterministic fake providers and local codecs only."""
import asyncio
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock,patch
from app.services import listening_audio as audio
from app.core import listening_tts_diagnostics as diag
from test_listening_retry import SCRIPT,response,timeout
from test_listening_concurrency import index_of

ROOT=Path(__file__).resolve().parents[2]


class CacheTests(unittest.TestCase):
    def test_lru_entry_bound_and_recent_hit(self):
        cache=audio.SegmentCache(max_entries=2)
        cache.put(b'a',b'aa');cache.put(b'b',b'bb');self.assertEqual(cache.get(b'a'),b'aa')
        cache.put(b'c',b'cc')
        self.assertIsNone(cache.get(b'b'));self.assertEqual(len(cache._entries),2);self.assertEqual(cache._bytes,4)

    def test_aggregate_byte_bound_and_replacement_accounting(self):
        cache=audio.SegmentCache(max_bytes=6)
        cache.put(b'a',b'aaaa');cache.put(b'b',b'bb');cache.put(b'a',b'aa')
        self.assertEqual(cache._bytes,4)
        cache.put(b'c',b'cccc');self.assertEqual(cache._bytes,6);self.assertIsNone(cache.get(b'b'))
        cache.put(b'huge',b'x'*8);self.assertIsNone(cache.get(b'huge'));self.assertLessEqual(cache._bytes,6)

    def test_absolute_ttl_not_extended_by_reads_and_expired_bytes_removed(self):
        now=[0.0];cache=audio.SegmentCache(ttl=10,clock=lambda:now[0])
        cache.put(b'a',b'aa');now[0]=9;self.assertEqual(cache.get(b'a'),b'aa')
        now[0]=10;self.assertIsNone(cache.get(b'a'));self.assertEqual(cache._bytes,0)

    def test_expiry_sweeps_even_non_lru_entries_on_put(self):
        now=[0];cache=audio.SegmentCache(ttl=10,clock=lambda:now[0])
        cache.put(b'a',b'aa');now[0]=5;cache.put(b'b',b'bb');cache.get(b'a')
        now[0]=10;cache.put(b'c',b'cc');self.assertEqual(set(cache._entries),{b'b',b'c'});self.assertEqual(cache._bytes,4)

    def test_empty_odd_oversized_and_nonbytes_are_not_admitted(self):
        cache=audio.SegmentCache()
        for value in [b'',b'x',None,bytearray(b'xx'),b'x'*(audio.RATE*2*audio.MAX_SECONDS+2)]:cache.put(b'a',value)
        self.assertEqual(cache._bytes,0);self.assertEqual(len(cache._entries),0)

    def test_exact_full_contract_digest_and_canonical_dictionary_order(self):
        arguments={'model':'tts-1','speed':1.0,'response_format':'mp3','extra_body':{'instructions':'Private delivery.'}}
        key=audio.segment_key('Private turn.','nova',arguments)
        self.assertEqual(len(key),32)
        self.assertEqual(key,audio.segment_key('Private turn.','nova',dict(reversed(list(arguments.items())))))
        for text,voice,opts in [('Private turn!','nova',arguments),('Private turn.','onyx',arguments),
            *[('Private turn.','nova',arguments|{field:value}) for field,value in [('model','tts-1-hd'),('speed',1.1),('response_format','wav'),('extra_body',{'instructions':'Other instructions.'}),('new_option',True)]]]:
            self.assertNotEqual(key,audio.segment_key(text,voice,opts))
        with patch.object(audio,'RATE',16000):self.assertNotEqual(key,audio.segment_key('Private turn.','nova',arguments))


class ReuseTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cache=audio.SegmentCache();self.cache_patch=patch.object(audio,'SEGMENT_CACHE',self.cache);self.cache_patch.start();self.addCleanup(self.cache_patch.stop)
        self.calls=[];self.active=0;self.maximum=0;self.completed=[]

    def client(self,operation=None):
        async def create(**kwargs):
            index=index_of(kwargs);self.calls.append((index,kwargs));self.active+=1;self.maximum=max(self.maximum,self.active)
            try:
                if operation:return await operation(index)
                await asyncio.sleep(0);self.completed.append(index);return response(index)
            finally:self.active-=1
        return NS(audio=NS(speech=NS(create=AsyncMock(side_effect=create))),close=AsyncMock())

    async def run_audio(self,clients,script=SCRIPT,level='B1',decode=None,encode=None):
        with patch.object(audio.provider,'_get_client',side_effect=clients) as factory, \
             patch.object(audio,'decode_mp3',side_effect=decode or (lambda b:b)), \
             patch.object(audio,'encode_mp3',side_effect=encode or (lambda pcm:pcm)) as encoded, \
             patch.object(diag.logger,'warning') as warning,patch.object(diag.logger,'info') as info:
            try:result=await audio.generate_listening_audio(script,level,AsyncMock())
            except BaseException as error:result=error
        self.assertEqual(self.active,0)
        for call in factory.call_args_list:self.assertEqual(call.kwargs,{'max_retries':0,'timeout':60.0})
        return result,factory,encoded,warning,info

    def ordered(self):return b''.join((b'\0'*9600 if i else b'')+bytes([i+1])*4 for i in range(12))

    async def test_cold_success_caches_all_and_second_identical_is_zero_provider_calls(self):
        first,factory,*_=await self.run_audio([self.client()]);self.assertEqual(first,self.ordered())
        self.assertEqual(len(self.calls),12);self.assertEqual(len(self.cache._entries),12);self.assertEqual(self.maximum,2)
        second,factory,encoded,_,info=await self.run_audio([])
        self.assertEqual(second,first);self.assertEqual(len(self.calls),12);factory.assert_not_called();encoded.assert_called_once_with(first)
        self.assertTrue(any(c.args==('listening_tts_cache cache_hit_count=%d cache_miss_count=%d',12,0) for c in info.call_args_list))

    async def test_realistic_different_turn_timeouts_reuse_only_success_on_next_request(self):
        async def first(index):
            await asyncio.sleep(0)
            if index==1:raise timeout(True)
            return response(index)
        async def second(index):
            await asyncio.sleep(0)
            if index==7:raise timeout(True)
            return response(index)
        result,factory,encoded,_,_=await self.run_audio([self.client(first),self.client(second)])
        self.assertIsInstance(result,audio.AudioFailure);encoded.assert_not_called();self.assertEqual(factory.call_count,2)
        self.assertEqual(sum(i==1 for i,_ in self.calls),2);self.assertEqual(sum(i==7 for i,_ in self.calls),1)
        self.assertGreater(len(self.cache._entries),1)
        plan=audio.parse_turns(SCRIPT);arguments=audio.speech_arguments(audio.configuration(),'B1','DIALOGUE')
        missing={i for i,turn in enumerate(plan) if self.cache.get(audio.segment_key(turn.text,turn.voice,arguments)) is None}
        self.assertIn(7,missing);self.assertNotIn(1,missing)
        previous=len(self.calls);result,*_=await self.run_audio([self.client()])
        self.assertEqual(result,self.ordered());self.assertEqual({i for i,_ in self.calls[previous:]},missing)
        self.assertEqual(len(self.calls)-previous,len(missing));self.assertLessEqual(self.maximum,2)

    async def test_timeout_and_failed_retry_are_not_cached(self):
        async def failing(index):raise timeout()
        result,factory,encoded,*_=await self.run_audio([self.client(failing),self.client(failing)])
        self.assertIsInstance(result,audio.AudioFailure);self.assertEqual(len(self.cache._entries),0)
        self.assertEqual(len(self.calls),2);self.assertEqual(factory.call_count,2);encoded.assert_not_called()
        result,*_=await self.run_audio([self.client()]);self.assertEqual(result,self.ordered())

    async def test_invalid_media_empty_corrupt_partial_and_decode_failure_never_cached(self):
        from test_listening_tts_502 import fixture,wrapper
        for body,content_type,length in [(b'','audio/mpeg',None),(b'ID3broken','audio/mpeg',None),
            (fixture()[:-12],'audio/mpeg',None),(fixture(),'text/html',None),(fixture(),'audio/mpeg',999999)]:
            with self.subTest(content_type=content_type):
                self.cache=audio.SegmentCache();audio.SEGMENT_CACHE=self.cache
                async def bad(index):return wrapper(body,content_type,length)
                # Real decoder, unlike the ordering fixtures in other tests.
                real_decode=audio.decode_mp3
                result,_,encoded,*_=await self.run_audio([self.client(bad)],decode=real_decode)
                self.assertIsInstance(result,audio.AudioFailure);self.assertEqual(len(self.cache._entries),0);encoded.assert_not_called()

    async def test_changed_text_voice_model_speed_and_delivery_force_misses(self):
        await self.run_audio([self.client()]);previous=len(self.calls)
        changed=SCRIPT.replace('number 1.','number 1!')
        result,*_=await self.run_audio([self.client()],script=changed)
        self.assertIsInstance(result,bytes);self.assertEqual(len(self.calls)-previous,1)
        for field,value in [('LISTENING_DIALOGUE_VOICES','echo,fable'),('LISTENING_TTS_MODEL','gpt-4o-mini-tts-2025-12-15'),
                             ('LISTENING_TTS_SPEED',1.1)]:
            with patch.object(audio.provider.settings,field,value):
                previous=len(self.calls);result,*_=await self.run_audio([self.client()])
                self.assertIsInstance(result,bytes);self.assertEqual(len(self.calls)-previous,12)
        with patch.object(audio.provider.settings,'LISTENING_TTS_MODEL','gpt-4o-mini-tts'), \
             patch.object(audio.provider.settings,'LISTENING_TTS_EXPRESSIVE',True):
            await self.run_audio([self.client()]);previous=len(self.calls)
            with patch.object(audio.provider.settings,'LISTENING_TTS_DELIVERY_INSTRUCTIONS','Use gentle emphasis.'):
                result,*_=await self.run_audio([self.client()]);self.assertIsInstance(result,bytes);self.assertEqual(len(self.calls)-previous,12)
            previous=len(self.calls);result,*_=await self.run_audio([self.client()],level='A2')
            self.assertIsInstance(result,bytes);self.assertEqual(len(self.calls)-previous,12)

    async def test_duplicate_same_contract_later_turn_reuses_bytes(self):
        script='\n'.join(['Speaker 1: This is English test turn number 1.',
                          'Speaker 2: This is English test turn number 2.',
                          'Speaker 1: This is English test turn number 1.'])
        result,*_=await self.run_audio([self.client()],script=script)
        self.assertEqual(result,b'\1'*4+b'\0'*9600+b'\2'*4+b'\0'*9600+b'\1'*4)
        self.assertEqual(sum(i==0 for i,_ in self.calls),1)

    async def test_out_of_order_completion_keeps_original_audio_order(self):
        ready=asyncio.Event()
        async def shuffled(index):
            if index==0:await ready.wait()
            else:
                if index==5:ready.set()
                await asyncio.sleep(0)
            self.completed.append(index);return response(index)
        result,*_=await self.run_audio([self.client(shuffled)])
        self.assertEqual(result,self.ordered());self.assertNotEqual(self.completed,list(range(12)));self.assertEqual(self.maximum,2)

    async def test_cache_hits_do_not_lease_provider_slots(self):
        turns=audio.parse_turns(SCRIPT);args=audio.speech_arguments(audio.configuration(),'B1','DIALOGUE')
        for index,turn in enumerate(turns[:10]):self.cache.put(audio.segment_key(turn.text,turn.voice,args),bytes([index+1])*4)
        both=asyncio.Event()
        async def only_missing(index):
            if self.active==2:both.set()
            await both.wait();return response(index)
        result,*_=await asyncio.wait_for(self.run_audio([self.client(only_missing)]),timeout=3)
        self.assertEqual(result,self.ordered());self.assertEqual({i for i,_ in self.calls},{10,11});self.assertEqual(self.maximum,2)

    async def test_successful_segments_survive_final_encode_failure(self):
        def fail(_):raise audio.AudioFailure('ENCODE')
        result,*_=await self.run_audio([self.client()],encode=fail);self.assertIsInstance(result,audio.AudioFailure)
        self.assertEqual(len(self.cache._entries),12)
        result,factory,*_=await self.run_audio([]);self.assertEqual(result,self.ordered());factory.assert_not_called()

    async def test_ttl_expiration_requires_resynthesis(self):
        now=[0];self.cache.clock=lambda:now[0]
        await self.run_audio([self.client()]);now[0]=900
        result,*_=await self.run_audio([self.client()]);self.assertEqual(result,self.ordered());self.assertEqual(len(self.calls),24)

    async def test_narrator_successful_chunks_are_reused_without_provider_calls(self):
        script='The family arrives home after their morning school lessons. They prepare their evening dinner together in the kitchen.'
        client=NS(audio=NS(speech=NS(create=AsyncMock(return_value=response(0)))) ,close=AsyncMock())
        result,*_=await self.run_audio([client],script=script);self.assertIsInstance(result,bytes)
        second,factory,*_=await self.run_audio([],script=script);self.assertEqual(second,result);factory.assert_not_called()

    async def test_narrator_failure_retains_validated_earlier_chunk_for_retry(self):
        from test_listening_l4 import PARAGRAPHS as script
        chunks=audio.narration_chunks(script)
        self.assertGreaterEqual(len(chunks),2)
        make=lambda items:NS(audio=NS(speech=NS(create=AsyncMock(side_effect=items))),close=AsyncMock())
        first,second=make([response(0),timeout()]),make([timeout()])
        result,_,encoded,*_=await self.run_audio([first,second],script=script)
        self.assertIsInstance(result,audio.AudioFailure);encoded.assert_not_called();self.assertEqual(len(self.cache._entries),1)
        third=make([response(i) for i in range(1,len(chunks))])
        result,*_=await self.run_audio([third],script=script)
        expected=b''.join((b'\0'*(audio.RATE*chunk.pause_ms//1000*2) if i else b'')+bytes([i+1])*4 for i,chunk in enumerate(chunks))
        self.assertEqual(result,expected)
        self.assertEqual(third.audio.speech.create.await_count,len(chunks)-1)

    async def test_real_codec_warm_cache_preserves_complete_ordered_mp3(self):
        from test_listening_audio import fixture,SCRIPT as dialogue
        parts=[fixture(value=value) for value in [1000,2000,3000]]
        speech=AsyncMock(side_effect=[NS(headers={'content-type':'audio/mpeg'},read=lambda b=body:b) for body in parts])
        client=NS(audio=NS(speech=NS(create=speech)),close=AsyncMock())
        with patch.object(audio.provider,'_get_client',return_value=client):
            first=await audio.generate_listening_audio(dialogue,'B1',AsyncMock())
        with patch.object(audio.provider,'_get_client') as factory:
            second=await audio.generate_listening_audio(dialogue,'B1',AsyncMock())
        factory.assert_not_called();self.assertEqual(speech.await_count,3);self.assertEqual(first,second)
        self.assertAlmostEqual(len(audio.decode_mp3(second))/(audio.RATE*2),.7,delta=.03)

    async def test_cancellation_does_not_cache_cancelled_inflight_segments(self):
        started=asyncio.Event()
        async def pending(index):started.set();await asyncio.Event().wait()
        client=self.client(pending)
        with patch.object(audio.provider,'_get_client',return_value=client):
            task=asyncio.create_task(audio.generate_listening_audio(SCRIPT,'B1',AsyncMock()))
            await started.wait();task.cancel()
            with self.assertRaises(asyncio.CancelledError):await task
        self.assertEqual(len(self.cache._entries),0);client.close.assert_awaited_once();self.assertEqual(self.active,0)

    async def test_cache_diagnostics_contain_only_counts_and_no_raw_keys_text_or_bytes(self):
        _,_,_,warning,info=await self.run_audio([self.client()])
        logs='\n'.join(c.args[0]%c.args[1:] for c in info.call_args_list+warning.call_args_list)
        for private in [SCRIPT,*[t.text for t in audio.parse_turns(SCRIPT)],'nova','onyx','session_id','user_id','Authorization']:
            self.assertNotIn(private,logs)
        for key in self.cache._entries:self.assertNotIn(key.hex(),logs)
        self.assertIn('cache_hit_count=0 cache_miss_count=12',logs)

    async def test_broken_cache_diagnostic_sink_does_not_disable_reuse(self):
        await self.run_audio([self.client()])
        with patch.object(diag.logger,'info',side_effect=RuntimeError('PRIVATE_SINK')),patch.object(audio.provider,'_get_client') as factory, \
             patch.object(audio,'encode_mp3',side_effect=lambda pcm:pcm):
            result=await audio.generate_listening_audio(SCRIPT,'B1',AsyncMock())
        self.assertEqual(result,self.ordered());factory.assert_not_called()


class PreservationTests(unittest.TestCase):
    def test_raw_production_scope_and_integrity_parser_timeouts_unchanged(self):
        before=json.loads((ROOT/'docs/tts-reuse-baseline.json').read_text())
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},{'backend/app/services/listening_audio.py'})
        old=ast.parse((ROOT/'docs/tts-reuse-before-listening_audio.py.txt').read_text());new=ast.parse((ROOT/'backend/app/services/listening_audio.py').read_text())
        for name in ['AudioFailure','Turn','parse_turns','decode_mp3','encode_mp3','close_client','generate_listening_audio']:
            find=lambda tree:ast.dump(next(n for n in tree.body if getattr(n,'name',None)==name))
            self.assertEqual(find(old),find(new),name)
        source=(ROOT/'backend/app/services/listening_audio.py').read_text()
        self.assertEqual(source.count('transient_retry_remaining = 1'),2)
        self.assertIn('range(2)',source);self.assertNotIn('max_retries=1',source)
