from tts_reuse_test_support import ColdAudioCache
"""Real SDK wrappers, realistic locally encoded MP3; all providers mocked."""
import asyncio
import gzip
from fractions import Fraction
from io import BytesIO
import json
from pathlib import Path
import random
import struct
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
import av
import httpx
from openai._legacy_response import HttpxBinaryResponseContent
from app.services import listening_audio as audio
from app.services.listening_mp3 import inspect_mp3
from app.core import listening_tts_diagnostics as diag

SCRIPT='Sarah: We meet at the station before class.\nKevin: I can arrive at nine with my notebook.'


def fixture(rate=24000, seconds=.08137, *, xing=True, vbr=False):
    out=BytesIO()
    with av.open(out,'w',format='mp3',options={'write_xing':'1' if xing else '0'}) as c:
        stream=c.add_stream('libmp3lame',rate=rate); stream.layout='mono'
        if vbr:
            stream.codec_context.flags |= av.codec.context.Flags.qscale; stream.bit_rate=0
        else: stream.bit_rate=64000
        size=int(rate*seconds)
        frame=av.AudioFrame(format='s16',layout='mono',samples=size)
        rng=random.Random(17)
        values=[rng.randint(-16000,16000) if vbr and rate <= i <= rate*3 else 0 for i in range(size)]
        frame.planes[0].update(struct.pack('<'+'h'*size,*values))
        frame.sample_rate=rate; frame.pts=0; frame.time_base=Fraction(1,rate)
        for packet in stream.encode(frame): c.mux(packet)
        for packet in stream.encode(None): c.mux(packet)
    return out.getvalue()


def wrapper(body, content_type='audio/mpeg', length=None):
    headers={'content-type':content_type,'x-private-test':'DO_NOT_LOG_HEADER'}
    if length is not None: headers['content-length']=str(length)
    return HttpxBinaryResponseContent(httpx.Response(200,content=body,headers=headers))


class IntegrityTests(unittest.TestCase):
    def test_encoder_delay_padding_and_resampling_across_rates(self):
        for rate in [8000,16000,24000,44100,48000]:
            for xing in [False,True]:
                with self.subTest(rate=rate,xing=xing):
                    body=fixture(rate,xing=xing)
                    info=inspect_mp3(body)
                    pcm=audio.decode_mp3(body)
                    expected=round((info.coded_samples-info.gapless_samples)*audio.RATE/rate)
                    self.assertLessEqual(abs(len(pcm)//2-expected),1)
                    if xing: self.assertAlmostEqual(len(pcm)/48000,int(rate*.08137)/rate,delta=.0001)

    def test_normal_padding_can_exceed_150ms_without_being_truncation(self):
        pcm=audio.decode_mp3(fixture(8000,seconds=.08,xing=False))
        self.assertGreater(len(pcm)/48000-.08,.15)

    def test_valid_vbr_container_time_estimate_is_not_integrity(self):
        body=fixture(seconds=5,xing=False,vbr=True)
        with av.open(BytesIO(body),format='mp3') as c:
            declared=c.duration/av.time_base
            actual=sum(f.samples/f.sample_rate for f in c.decode(audio=0))
        self.assertGreater(abs(declared-actual),.15)
        pcm=audio.decode_mp3(body)
        self.assertAlmostEqual(len(pcm)/48000,actual,delta=.0001)

    def test_half_file_and_whole_frame_tail_removal_rejected(self):
        body=fixture(seconds=1)
        for partial in [body[:len(body)//2], body[:-192]]:
            with self.assertRaises(audio.AudioFailure): audio.decode_mp3(partial)

    def test_leading_trailing_junk_and_fake_id3_rejected(self):
        body=fixture()
        for invalid in [b'HTML'+body, body+b'not-a-frame', b'ID3\x04\0\0\0\0\0\0fake']:
            with self.assertRaises(audio.AudioFailure): audio.decode_mp3(invalid)

    def test_final_mp3_preserves_exact_input_samples_even_for_short_audio(self):
        for count in [72,1952,2401,4800]:
            pcm=b'\0'*(count*2)
            self.assertEqual(len(audio.decode_mp3(audio.encode_mp3(pcm))),len(pcm))

    def test_final_validation_rejects_even_one_missing_sample(self):
        pcm=b'\0'*4800
        with patch('app.services.listening_audio.decode_mp3',return_value=pcm[:-2]):
            with self.assertRaises(audio.AudioFailure) as failed: audio.encode_mp3(pcm)
        self.assertEqual(failed.exception.category,'FINAL_VALIDATE')


class ServiceTests(ColdAudioCache,unittest.IsolatedAsyncioTestCase):
    async def run_audio(self, responses):
        audio.SEGMENT_CACHE=audio.SegmentCache()
        speech=AsyncMock(side_effect=responses)
        with patch('app.services.listening_audio.provider._get_client',return_value=NS(audio=NS(speech=NS(create=speech)))), \
             patch.object(diag.logger,'warning') as warning, patch.object(diag.logger,'info') as info:
            try: result=await audio.generate_listening_audio(SCRIPT,'B1',AsyncMock())
            except Exception as error: result=error
        return result,speech,warning,info

    async def test_real_sdk_binary_wrapper_succeeds_without_direct_headers(self):
        body=fixture()
        response=wrapper(body)
        self.assertFalse(hasattr(response,'headers'))
        result,speech,warning,_=await self.run_audio([response,wrapper(body)])
        self.assertIsInstance(result,bytes)
        audio.decode_mp3(result)
        self.assertEqual(speech.await_count,2); warning.assert_not_called()
        self.assertEqual([c.kwargs['voice'] for c in speech.await_args_list],['nova','onyx'])
        self.assertIsNone(diag.current.get())

    async def test_real_sdk_wrong_media_type_fails_at_media(self):
        result,speech,warning,_=await self.run_audio([wrapper(fixture(),'text/html'),wrapper(fixture())])
        self.assertIsInstance(result,RuntimeError); self.assertEqual(speech.await_count,1)
        self.assertEqual(warning.call_args.args[2:4],('LISTENING_TTS_MEDIA','MEDIA'))

    async def test_content_length_mismatch_fails_before_decode(self):
        body=fixture()
        result,speech,warning,_=await self.run_audio([wrapper(body,length=len(body)+4),wrapper(body)])
        self.assertIsInstance(result,RuntimeError); self.assertEqual(speech.await_count,1)
        self.assertEqual(warning.call_args.args[2:4],('LISTENING_TTS_MEDIA','MEDIA'))

    async def test_http_compressed_response_uses_decoded_media_not_wire_length(self):
        body=fixture(); wire=gzip.compress(body)
        response=HttpxBinaryResponseContent(httpx.Response(200,content=wire,headers={
            'content-type':'audio/mpeg','content-encoding':'gzip','content-length':str(len(wire))}))
        self.assertEqual(response.read(),body)
        self.assertNotEqual(len(wire),len(body))
        result,speech,warning,_=await self.run_audio([response,response])
        self.assertIsInstance(result,bytes); self.assertEqual(speech.await_count,2); warning.assert_not_called()

    async def test_partial_second_turn_has_stage_and_never_returns_partial_success(self):
        body=fixture()
        result,speech,warning,_=await self.run_audio([wrapper(body),wrapper(body[:-12])])
        self.assertIsInstance(result,RuntimeError); self.assertEqual(speech.await_count,2)
        self.assertEqual(warning.call_args.args[2:6],('LISTENING_TTS_SEGMENT_DECODE','FRAME_INTEGRITY',1,2))

    async def test_provider_failure_logs_no_exception_body_headers_or_script(self):
        result,_,warning,_=await self.run_audio([RuntimeError('PRIVATE_PROVIDER_BODY_DO_NOT_LOG')])
        self.assertIsInstance(result,RuntimeError)
        self.assertEqual(str(result),'Listening audio could not be generated.')
        text=str(warning.call_args)
        self.assertNotIn('PRIVATE_PROVIDER_BODY',text); self.assertNotIn('DO_NOT_LOG_HEADER',text); self.assertNotIn(SCRIPT,text)
        self.assertEqual(warning.call_args.args[2:4],('LISTENING_TTS_PROVIDER','PROVIDER'))

    async def test_diagnostics_failure_does_not_break_valid_audio(self):
        body=fixture()
        with patch.object(diag.logger,'info',side_effect=RuntimeError('log sink unavailable')), patch('app.services.listening_audio.provider._get_client',return_value=NS(audio=NS(speech=NS(create=AsyncMock(side_effect=[wrapper(body),wrapper(body)]))))):
            result=await audio.generate_listening_audio(SCRIPT,'B1',AsyncMock())
        self.assertIsInstance(result,bytes); self.assertIsNone(diag.current.get())

    async def test_parse_errors_stay_source_errors_and_no_provider(self):
        with patch('app.services.listening_audio.provider._get_client') as client, patch.object(diag.logger,'warning') as warning:
            with self.assertRaises(ValueError): await audio.generate_listening_audio('Sarah:\nKevin: Hello.','B1',AsyncMock())
        client.assert_not_called(); self.assertEqual(warning.call_args.args[2:4],('LISTENING_TTS_PARSE','SOURCE'))


class PreservationTests(unittest.TestCase):
    def test_l1_l2_complete_context_reading_frontend_migrations_unchanged(self):
        import hashlib
        root=Path(__file__).resolve().parents[2]
        before=json.loads((root/'docs/listening-tts502-baseline.json').read_text(encoding='utf-8-sig'))
        for name,digest in before['files'].items():
            if name not in {'backend/app/services/listening_audio.py','backend/app/routes/tts.py','backend/app/services/listening_source.py','backend/app/core/config.py','backend/app/core/listening_tts_diagnostics.py','backend/.env.example'}:
                from speaking_test_support import before_speaking_s1
                self.assertEqual(hashlib.sha256(before_speaking_s1(name,(root/name).read_bytes())).hexdigest().upper(),digest,name)

    def test_diagnostics_discard_unknown_stage_category_and_unbounded_counts(self):
        token=diag.begin()
        try:
            diag.stage({'private':'secret'},turn_index=999,turn_count=-1)
            with patch.object(diag.logger,'warning') as warning: diag.result('PRIVATE_SECRET')
            self.assertEqual(warning.call_args.args[2:6],('LISTENING_TTS_PARSE','INTERNAL',24,0))
        finally: diag.current.reset(token)


if __name__ == '__main__': unittest.main()
