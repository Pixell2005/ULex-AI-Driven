"""Local codecs and installed SDK MockTransport only; no real provider calls."""
import asyncio
import hashlib
import json
from io import BytesIO
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
from app.core.config import settings
from app.services import speaking_media as media
from app.services import speaking_stt as stt
from speaking_media_test_support import wav,encoded


class MediaTests(unittest.TestCase):
    def test_valid_wav_and_actual_decoded_duration(self):
        mime,name,seconds=media.validate_media(wav(),'audio/wav')
        self.assertEqual((mime,name),('audio/wav','recording.wav'));self.assertEqual(seconds,2.25)
    def test_valid_mp4_aac_and_webm_opus(self):
        for fmt,codec,mime in [('mp4','aac','audio/mp4'),('webm','libopus','audio/webm;codecs=opus')]:
            result=media.validate_media(encoded(fmt,codec),mime)
            self.assertAlmostEqual(result[2],2.25,delta=.1)
    def test_valid_mp3_gapless_sample_integrity(self):
        from app.services.listening_audio import encode_mp3,RATE
        result=media.validate_media(encode_mp3(b'\x10\x00'*int(2.25*RATE)),'audio/mpeg')
        self.assertEqual(result[1],'recording.mp3');self.assertAlmostEqual(result[2],2.25,delta=.02)
    def test_random_bytes_and_spoofed_mime_rejected(self):
        for body,mime in [(b'not an audio file','audio/webm'),(wav(),'audio/mp4'),(wav(),'application/octet-stream')]:
            with self.assertRaises(ValueError):media.validate_media(body,mime)
    def test_corrupt_truncated_containers_rejected(self):
        for body,mime in [(wav()[:-20],'audio/wav'),(encoded('mp4','aac')[:-20],'audio/mp4'),(encoded('webm','libopus')[:-2],'audio/webm')]:
            with self.assertRaises(ValueError):media.validate_media(body,mime)
    def test_empty_zero_sample_and_below_minimum_rejected(self):
        for body in [b'',wav(0),wav(.5)]:
            with self.assertRaises(ValueError):media.validate_media(body,'audio/wav')
    def test_duration_boundaries_and_codec_tolerance(self):
        for seconds in [1.9,2,120,120.1]:
            self.assertAlmostEqual(media.validate_media(wav(seconds),'audio/wav')[2],seconds)
        for seconds in [1.5,121]:
            with self.assertRaises(ValueError):media.validate_media(wav(seconds),'audio/wav')
    def test_invalid_sample_rate(self):
        with self.assertRaises(ValueError):media.validate_media(wav(rate=4000),'audio/wav')
    def test_no_audio_stream_video_only(self):
        import av
        output=BytesIO()
        with av.open(output,mode='w',format='mp4') as container:
            stream=container.add_stream('mpeg4',rate=10);stream.width=16;stream.height=16;stream.pix_fmt='yuv420p'
            frame=av.VideoFrame(16,16,'rgb24')
            for plane in frame.planes:plane.update(bytes(plane.buffer_size))
            for packet in stream.encode(frame):container.mux(packet)
            for packet in stream.encode(None):container.mux(packet)
        with self.assertRaises(ValueError):media.validate_media(output.getvalue(),'audio/mp4')
    def test_canonical_mime_alias(self):
        self.assertEqual(media.validate_media(wav(),'audio/x-wav')[:2],('audio/wav','recording.wav'))


class STTTests(unittest.IsolatedAsyncioTestCase):
    async def test_bounded_read_stops_at_cap_without_relying_on_headers(self):
        class Upload:
            remaining=10000;read_bytes=0;calls=[]
            async def read(self,size):
                self.calls.append(size);count=min(size,self.remaining)
                self.remaining-=count;self.read_bytes+=count;return b'x'*count
        upload=Upload()
        from fastapi import HTTPException
        with patch.object(media,'MAX_BYTES',4096):
            with self.assertRaises(HTTPException) as error:await media.bounded_read(upload)
        self.assertEqual(error.exception.status_code,413);self.assertEqual(upload.read_bytes,4097)
        self.assertGreater(upload.remaining,0)
    async def test_invalid_media_never_constructs_provider_client(self):
        with patch('app.services.openai_service._get_client') as client:
            for body,mime in [(b'random','audio/webm'),(wav(.5),'audio/wav'),(wav()[:-1],'audio/wav')]:
                with self.assertRaises(ValueError):await stt.transcribe(body,'forged.webm',mime)
        client.assert_not_called()
    async def test_real_sdk_multipart_modern_and_legacy_request(self):
        import httpx
        from openai import AsyncOpenAI
        body=wav();requests=[]
        def transport(request):
            requests.append(request.content)
            self.assertEqual(request.url.path,'/v1/audio/transcriptions')
            return httpx.Response(200,json={'text':'I study English in the evening.','languages':[{'code':'en'}],'usage':{'hidden':'not public'}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as http:
            client=AsyncOpenAI(api_key='synthetic-offline-only',http_client=http,max_retries=0)
            with patch('app.services.openai_service._get_client',return_value=client) as setup:
                for selected in ['gpt-transcribe','whisper-1']:
                    with patch.object(settings,'SPEAKING_STT_MODEL',selected),patch('app.services.speaking_models.close_client',new_callable=AsyncMock):
                        self.assertEqual(await stt.transcribe(body,'private-name.fake','audio/wav'),'I study English in the evening.')
                    setup.assert_called_with(max_retries=0,timeout=60.0)
        modern,legacy=requests
        self.assertIn(b'name="model"\r\n\r\ngpt-transcribe',modern)
        self.assertIn(b'name="languages[]"\r\n\r\nen',modern)
        self.assertNotIn(b'name="language"',modern)
        self.assertIn(b'name="language"\r\n\r\nen',legacy);self.assertNotIn(b'name="languages[]"',legacy)
        for request in requests:
            self.assertIn(body,request);self.assertIn(b'filename="recording.wav"',request)
            self.assertNotIn(b'private-name',request)
        self.assertEqual(len(requests),2)  # One per explicit action/model, no retry.
    async def test_safe_provider_failure_no_retry(self):
        create=AsyncMock(side_effect=RuntimeError('provider secret body'))
        with patch('app.services.openai_service._get_client',return_value=NS(audio=NS(transcriptions=NS(create=create)))):
            with self.assertRaises(RuntimeError) as error:await stt.transcribe(wav(),'r.wav','audio/wav')
        self.assertNotIn('secret',str(error.exception));self.assertEqual(create.await_count,1)
    async def test_provider_setup_error_is_safe_unavailability(self):
        with patch('app.services.openai_service._get_client',side_effect=ValueError('private config details')):
            with self.assertRaises(RuntimeError) as error:await stt.transcribe(wav(),'r.wav','audio/wav')
        self.assertNotIn('private',str(error.exception))
    def test_default_model_and_fail_closed_unknown_model(self):
        from app.core.config import Settings
        self.assertEqual(Settings(_env_file=None).SPEAKING_STT_MODEL,'gpt-transcribe')
        with patch.object(settings,'SPEAKING_STT_MODEL','unverified-model'):
            with self.assertRaises(RuntimeError):stt.model()
    def test_language_metadata_english_mixed_and_uncertain(self):
        for languages in [[],None,[{'code':'en'}],[{'code':'eng'}],[{'code':'en'},{'code':'id'}],[{'code':'und'}]]:
            text='Daniel studies in Tondano with his housemates.'
            self.assertEqual(stt.validate_transcript({'text':text,'languages':languages}),text)
    def test_reliable_non_english_and_clear_local_foreign_rejected(self):
        for data in [{'text':'Bonjour monsieur.','languages':[{'code':'fr'}]}, {'text':'Saya belajar dengan mereka untuk ujian.'}]:
            with self.assertRaisesRegex(ValueError,'English'):stt.validate_transcript(data)
    def test_empty_long_malformed_transcript_rejected(self):
        for value in [None,'','  ','(No speech detected)','x'*10001]:
            with self.assertRaises((ValueError,RuntimeError)):stt.validate_transcript({'text':value})
    def test_exact_words_names_and_borrowed_words_retained(self):
        text='I study Bahasa terminology with Daniel at UNKLAB.\nWe discuss the examples.'
        self.assertEqual(stt.validate_transcript({'text':text}),text)

class RouteTests(unittest.TestCase):
    def test_invalid_retranscription_does_not_call_provider_or_replace_saved_state(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY,ACTIVE,SESSION,USER
        from speaking_test_support import established,RECEIPT
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.addCleanup(app.dependency_overrides.clear)
        row=established({'id':SESSION,'student_id':USER,'skill':'speaking','score':None},'Old server transcript.')
        with TestClient(app) as client,patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.transcribe.supabase_get_one',return_value=row),patch('app.routes.transcribe.supabase_update_one') as update,patch('app.services.openai_service._get_client') as provider:
            result=client.post('/api/ai/transcribe',data={'session_id':SESSION,'request_id':SESSION,'expected_receipt':RECEIPT},files={'audio':('r.webm',b'not-media','audio/webm')})
        self.assertEqual(result.status_code,400);provider.assert_not_called();update.assert_not_called()
        self.assertEqual(row['writing_text'],'Old server transcript.')
    def test_validated_original_bytes_hash_receipt_and_private_projection(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY,ACTIVE,SESSION,USER
        from app.services import speaking_state
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.addCleanup(app.dependency_overrides.clear)
        create=AsyncMock(return_value=NS(text='I study English every evening.',languages=[{'code':'en'}],usage={'private':True}))
        body=wav();row={'id':SESSION,'student_id':USER,'skill':'speaking','score':None,'answers':None,'writing_text':None}
        with TestClient(app) as client,patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.transcribe.supabase_get_one',return_value=row),patch('app.routes.transcribe.supabase_update_one',return_value={'id':SESSION}) as update,patch('app.services.openai_service._get_client',return_value=NS(audio=NS(transcriptions=NS(create=create)))):
            response=client.post('/api/ai/transcribe',data={'session_id':SESSION,'request_id':SESSION},files={'audio':('r.wav',body,'audio/wav')})
        self.assertEqual(response.status_code,200,response.text)
        saved=update.call_args.kwargs['data']['answers'][speaking_state.KEY]
        self.assertEqual(saved['audio_sha256'],hashlib.sha256(body).hexdigest());self.assertEqual(saved['provider'],'gpt-transcribe')
        self.assertEqual(create.await_args.kwargs['file'][1],body)
        self.assertNotIn('usage',response.text);self.assertNotIn('sha256',response.text)

class PreservationTests(unittest.TestCase):
    def test_s2_freezes_other_skills_s1_scoring_and_migrations(self):
        import hashlib
        from speaking_s2_test_support import ROOT,S2_FILES,original
        baseline=json.loads((ROOT/'docs/speaking-s2-baseline.json').read_text(encoding='utf-8-sig'))
        for name,digest in baseline['files'].items():
            if name not in S2_FILES and '/tests/' not in name:
                from speaking_s3_test_support import before_s3
                self.assertEqual(hashlib.sha256(before_s3(name,(ROOT/name).read_bytes())).hexdigest().upper(),digest,name)
        import ast
        name='backend/app/services/openai_service.py'
        def functions(text):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(text).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        from speaking_s3_test_support import before_s3
        old=functions(original(name).decode('utf-8'));new=functions(before_s3(name,(ROOT/name).read_bytes()).decode('utf-8'))
        for function in old:
            if function!='transcribe_audio':self.assertEqual(old[function],new[function],function)
        from generalization_remediation_test_support import before_remediation
        name='frontend/src/pages/student/Exercise.tsx';old=original(name).decode('utf-8').replace('\r\n','\n');new=before_remediation(name,(ROOT/name).read_bytes()).decode().replace('\r\n','\n')
        # Only the leaf confirmation surrounds return values; preserve all existing skill JSX.
        new=new.replace('return renderExercise((', 'return (').replace('\n    ));','\n    );').replace('\n  ));','\n  );')
        self.assertEqual(old[old.index('  // ── READING'):],new[new.index('  // ── READING'):])
        self.assertEqual(old[old.index('  // ── LISTENING'):old.index('  // ── SPEAKING')],new[new.index('  // ── LISTENING'):new.index('  // ── SPEAKING')])

    def test_s1_receipt_cas_and_role_logic_unchanged_except_bounded_read_and_model(self):
        import ast
        from speaking_s2_test_support import ROOT,original
        name='backend/app/services/speaking_state.py'
        old=original(name).decode('utf-8');new=__import__('speaking_native_preservation_support').before_native(name,(ROOT/name).read_bytes()).decode('utf-8')
        from speaking_lifecycle_test_support import without_lifecycle
        new=without_lifecycle(name,new)
        new=new.replace("item.get('provider') in {'whisper-1','gpt-transcribe'}","item.get('provider') == 'whisper-1'")
        self.assertEqual(ast.dump(ast.parse(old),include_attributes=False),ast.dump(ast.parse(new),include_attributes=False))
        name='backend/app/routes/transcribe.py';old=original(name).decode('utf-8');new=__import__('speaking_native_preservation_support').before_native(name,(ROOT/name).read_bytes()).decode('utf-8')
        new=without_lifecycle(name,new)
        new=new.replace('body = await bounded_read(audio)','body = await audio.read()').replace("'provider': stt_model()","'provider': 'whisper-1'")
        old=old.replace("            if len(body) > WHISPER_MAX_BYTES: raise HTTPException(413, 'Speaking audio is too large.')\r\n",'').replace("            if len(body) > WHISPER_MAX_BYTES: raise HTTPException(413, 'Speaking audio is too large.')\n",'')
        from speaking_transcription_test_support import without_observations
        def funcs(text):return [ast.dump(without_observations(n),include_attributes=False) for n in ast.parse(text).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        self.assertEqual(funcs(old),funcs(new))

if __name__=='__main__':unittest.main()
