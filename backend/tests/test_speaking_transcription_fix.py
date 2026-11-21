"""Local synthetic codecs, mocked STT/DB only; no microphone or private audio."""
import ast
import asyncio
import copy
from fractions import Fraction
from io import BytesIO
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock,patch
from app.core import transcription_diagnostics as diag
from app.services import speaking_media as media,speaking_stt as stt
from speaking_media_test_support import wav,encoded
from speaking_transcription_test_support import webm,clusters,element,ROOT,FILES,without_observations


def traced(call):
    trace={'stages':[]};token=diag._current.set(trace)
    try:return call(),trace
    finally:diag._current.reset(token)


def container(frames=None,**changes):
    if frames is None:frames=[NS(is_corrupt=False,sample_rate=8000,layout=NS(channels=[1]),samples=18000,pts=0,time_base=Fraction(1,8000))]
    stream=NS(codec_context=NS(name=changes.get('codec','pcm_s16le')),duration=changes.get('declared'),time_base=Fraction(1,8000))
    packet=NS(is_corrupt=changes.get('packet_corrupt',False),decode=lambda:frames)
    class Container:
        format=NS(name=changes.get('format','wav'))
        streams=NS(audio=[stream]*changes.get('streams',1),video=[1] if changes.get('video') else [])
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def demux(self,stream):return [packet]*changes.get('packets',1)
    return Container()


class WalkerTests(unittest.TestCase):
    def test_one_and_many_known_unknown_and_mixed_clusters_decode_unchanged(self):
        import av
        for seconds,cluster_ms in [(3,10000),(10,1000)]:
            base=webm(seconds,cluster_ms=cluster_ms)
            for mode in ['none','all','mixed']:
                body,count,tags=clusters(base,mode)
                self.assertEqual(count,1 if cluster_ms==10000 else 11)
                self.assertNotIn(0x114D9B74,tags);self.assertNotIn(0x1C53BB6B,tags)
                media._webm_bounds(body)
                with av.open(BytesIO(body)) as decoded:
                    self.assertEqual(len(decoded.streams.audio),1);self.assertFalse(decoded.streams.video)
                    stream=decoded.streams.audio[0];self.assertEqual(stream.codec_context.name,'opus');self.assertIsNone(stream.duration)
                    duration=sum(Fraction(frame.samples,frame.sample_rate) for frame in decoded.decode(stream))
                    self.assertEqual(float(duration),seconds)
                self.assertEqual(media.validate_media(body,'audio/webm;codecs=opus')[2],seconds)
    def test_real_defect_old_walker_fails_new_walker_passes_same_bytes(self):
        old={};exec(compile(subprocess.check_output(['git','show','9e4d020:backend/app/services/speaking_media.py'],cwd=ROOT),'<checkpoint>','exec'),old)
        body,_,_=clusters(webm(10))
        with self.assertRaises(ValueError):old['_webm_bounds'](body)
        media._webm_bounds(body);self.assertEqual(media.validate_media(body,'audio/webm')[2],10)
    def test_segment_level_metadata_closes_unknown_cluster(self):
        body=element(0x18538067,element(0x1F43B675,element(0xE7,b'\x00'),unknown=True)+element(0x1549A966)+element(0x1F43B675),unknown=True)
        media._webm_bounds(body)
    def test_finite_cluster_cannot_contain_sibling_cluster(self):
        body=element(0x18538067,element(0x1F43B675,element(0x1F43B675)))
        with self.assertRaises(ValueError):media._webm_bounds(body)
    def test_nested_segment_cluster_blockgroup_and_excess_depth_rejected(self):
        for bad in [element(0x18538067,element(0x18538067)),element(0x1F43B675),element(0x18538067,element(0xA0))]:
            with self.assertRaises(ValueError):media._webm_bounds(bad)
        payload=b''
        for _ in range(8):payload=element(0xA0,payload)
        with self.assertRaises(ValueError):media._webm_bounds(element(0x18538067,element(0x1F43B675,payload)))
    def test_truncation_bad_vint_disallowed_unknown_and_element_cap(self):
        for body in [b'\x00',b'\x1f\x43',element(0x18538067)+b'\x81',element(0x18538067,element(0xA3,b'x',unknown=True)),
            element(0x18538067,element(0x1F43B675,b'\xa3\x85x')),
            element(0x18538067,element(0xEC)*30001)]:
            with self.assertRaises(ValueError):media._webm_bounds(body)
    def test_block_payload_cluster_signature_not_scanned(self):
        media._webm_bounds(element(0x18538067,element(0x1F43B675,element(0xA3,b'\x1f\x43\xb6\x75\xff'*10),unknown=True),unknown=True))


class TimestampTests(unittest.TestCase):
    def validate(self,gap,offset=0,no_pts=False):
        frames=[NS(is_corrupt=False,sample_rate=8000,layout=NS(channels=[1]),samples=9000,
            pts=None if no_pts else int(offset*8000),time_base=Fraction(1,8000)),
            NS(is_corrupt=False,sample_rate=8000,layout=NS(channels=[1]),samples=9000,
            pts=None if no_pts else int((offset+1.125+gap)*8000),time_base=Fraction(1,8000))]
        trace={'stages':[]};token=diag._current.set(trace)
        try:
            with patch('av.open',return_value=container(frames)):
                try:media.validate_media(wav(),'audio/wav');outcome='accepted'
                except media.MediaValidationError as error:outcome=error.category
            return outcome,trace
        finally:diag._current.reset(token)
    def test_threshold_direction_no_pts_and_first_offset_preserved(self):
        for gap in [0,.0005,.249875,.25,-.25]:self.assertEqual(self.validate(gap)[0],'accepted')
        for gap,direction in [(.250125,'FORWARD_GAP'),(.35,'FORWARD_GAP'),(-.250125,'BACKWARD_RESET'),(-1,'BACKWARD_RESET')]:
            outcome,trace=self.validate(gap);self.assertEqual(outcome,'MEDIA_TIMESTAMP_DISCONTINUITY')
            self.assertEqual(trace['discontinuity_direction'],direction);self.assertEqual(trace['discontinuity_count_bucket'],'ONE')
            self.assertNotIn('timestamp',json.dumps(trace));self.assertNotIn('0.35',json.dumps(trace))
        self.assertEqual(self.validate(10,no_pts=True)[0],'accepted');self.assertEqual(self.validate(0,offset=-3)[0],'accepted')
    def test_actual_opus_residual_and_actual_forward_gap(self):
        result,trace=traced(lambda:media.validate_media(webm(),'audio/webm'))
        self.assertEqual(result[2],3);self.assertEqual(trace['discontinuity_bucket'],'LE_10_MS')
        with self.assertRaises(media.MediaValidationError) as error:media.validate_media(webm(gap=.35),'audio/webm')
        self.assertEqual(error.exception.category,'MEDIA_TIMESTAMP_DISCONTINUITY')


class CategoryTests(unittest.TestCase):
    def test_remaining_media_gate_categories_and_public_error_are_safe(self):
        base=NS(is_corrupt=False,sample_rate=8000,layout=NS(channels=[1]),samples=18000,pts=None,time_base=Fraction(1,8000))
        def frame(**values):return NS(**{**base.__dict__,**values})
        for category,fake in [
            ('MEDIA_FORMAT_MISMATCH',container(format='PRIVATE_FORMAT')),
            ('MEDIA_STREAM_COUNT_INVALID',container(streams=2)),('MEDIA_VIDEO_PRESENT',container(video=True)),
            ('MEDIA_CODEC_UNSUPPORTED',container(codec='PRIVATE_CODEC')),('MEDIA_PACKET_CORRUPT',container(packet_corrupt=True)),
            ('MEDIA_FRAME_INVALID',container([frame(is_corrupt=True)])),
            ('MEDIA_SAMPLE_RATE_INVALID',container([frame(sample_rate=4000)])),
            ('MEDIA_CHANNEL_COUNT_INVALID',container([frame(layout=NS(channels=[1,2,3]))])),
            ('MEDIA_DECLARED_DURATION_MISMATCH',container(declared=24000)),
            ('MEDIA_PACKET_LIMIT_EXCEEDED',container([frame(samples=1)],packets=20001))]:
            trace={'stages':[]};token=diag._current.set(trace)
            try:
                with patch('av.open',return_value=fake),self.assertRaises(media.MediaValidationError) as error:
                    media.validate_media(wav(),'audio/wav')
                self.assertEqual(error.exception.category,category);self.assertEqual(trace['media_category'],category)
                self.assertEqual(str(error.exception),'Recording media is invalid or incomplete. Please record again.')
                self.assertNotIn('PRIVATE',json.dumps(trace))
            finally:diag._current.reset(token)
        for body,mime,category in [(b'','audio/wav','MEDIA_EMPTY'),(b'x','audio/PRIVATE','MEDIA_MIME_UNSUPPORTED'),
            (b'x','audio/wav','MEDIA_CONTAINER_HEADER_INVALID'),(wav()[:-1],'audio/wav','MEDIA_CONTAINER_STRUCTURE_INVALID')]:
            with self.assertRaises(media.MediaValidationError) as error:media.validate_media(body,mime)
            self.assertEqual(error.exception.category,category)


class RouteTests(unittest.TestCase):
    def request(self,body=None,provider_response=None,provider_error=None,enabled=True,sink=False,emit_fail=False,read_cap=None,row=None,params=None,write_failed=False):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from app.core.config import settings
        from test_phase16_security import IDENTITY,ACTIVE,SESSION,USER
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        trace=[];create=AsyncMock(side_effect=provider_error,return_value=provider_response or NS(text='I study English every day.',languages=[{'code':'en'}]))
        fake=NS(audio=NS(transcriptions=NS(create=create)))
        row=row or {'id':SESSION,'student_id':USER,'skill':'speaking','score':None,'answers':None,'writing_text':None}
        data={'session_id':SESSION,'request_id':SESSION,**(params or {})}
        def emit(value):
            trace.append(copy.deepcopy(value))
            if emit_fail:raise RuntimeError('PRIVATE_LOG_EXCEPTION')
        try:
            with (TestClient(app) as browser,patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',enabled),
                patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.transcribe.supabase_get_one',return_value=row),
                patch('app.routes.transcribe.supabase_update_one',return_value=None if write_failed else {'id':SESSION}) as update,
                patch('app.services.openai_service._get_client',return_value=fake) as client,patch.object(diag,'_emit',side_effect=emit),
                patch.object(diag,'_observe',side_effect=RuntimeError('PRIVATE_OBSERVER')) if sink else patch.object(diag,'_observe',wraps=diag._observe),
                patch.object(media,'MAX_BYTES',read_cap or media.MAX_BYTES)):
                public=browser.post('/api/ai/transcribe',data=data,files={'audio':('PRIVATE_FILENAME',body if body is not None else wav(),'audio/webm;codecs=opus' if body else 'audio/wav')})
            return public,trace,create,client,update
        finally:app.dependency_overrides.clear()
    def test_fixed_unknown_cluster_file_reaches_one_mocked_stt_original_bytes_and_persists(self):
        body,_,_=clusters(webm(10));public,trace,create,client,update=self.request(body)
        self.assertEqual(public.status_code,200,public.text);self.assertEqual(create.await_count,1)
        self.assertEqual(create.await_args.kwargs['file'],('recording.webm',body,'audio/webm'))
        self.assertTrue(trace[0]['media_valid']);self.assertTrue(trace[0]['provider_returned']);self.assertTrue(trace[0]['persistence_succeeded'])
        self.assertNotIn('PRIVATE',json.dumps(trace));self.assertNotIn('media_category',public.text)
    def test_pre_stt_structure_decode_codec_timestamp_short_long_do_not_construct_client(self):
        for category,body,extra in [('MEDIA_CONTAINER_STRUCTURE_INVALID',webm()[:-2],{}),
            ('MEDIA_DECODE_FAILED',element(0x1A45DFA3)+element(0x18538067),{}),
            ('MEDIA_TIMESTAMP_DISCONTINUITY',webm(gap=.35),{}),
            ('MEDIA_TOO_SHORT',webm(.5),{}),('MEDIA_TOO_LONG',webm(121),{})]:
            public,trace,create,client,update=self.request(body)
            self.assertEqual(public.status_code,400);self.assertEqual(trace[0]['media_category'],category)
            client.assert_not_called();create.assert_not_called();update.assert_not_called();self.assertFalse(trace[0]['provider_started'])
        with patch('av.open',return_value=container(codec='PRIVATE_CODEC')):
            public,trace,create,client,update=self.request()
        self.assertEqual(public.status_code,400);self.assertEqual(trace[0]['media_category'],'MEDIA_CODEC_UNSUPPORTED');client.assert_not_called()
    def test_post_stt_transcript_families_are_distinct(self):
        for response,category,status in [(NS(text=''), 'TRANSCRIPT_EMPTY',400),(NS(text='(No speech detected)'), 'TRANSCRIPT_NO_SPEECH',400),
            (NS(text='x'*10001),'TRANSCRIPT_TOO_LONG',400),(NS(text='Private words.',languages=[{'code':'fr'}]),'TRANSCRIPT_LANGUAGE_INVALID',400),
            (NS(text=None),'TRANSCRIPT_RESPONSE_INVALID',502)]:
            public,trace,create,client,update=self.request(provider_response=response)
            self.assertEqual(public.status_code,status);self.assertEqual(trace[0]['transcript_category'],category)
            self.assertTrue(trace[0]['provider_started']);self.assertTrue(trace[0]['provider_returned']);self.assertEqual(create.await_count,1);update.assert_not_called()
    def test_provider_failure_502_upload_413_and_ownership_conflicts_unchanged(self):
        public,trace,create,_,update=self.request(provider_error=RuntimeError('PRIVATE_PROVIDER_BODY'))
        self.assertEqual(public.status_code,502);self.assertEqual(create.await_count,1);self.assertFalse(trace[0]['provider_returned']);update.assert_not_called()
        public,trace,create,client,update=self.request(read_cap=10)
        self.assertEqual(public.status_code,413);self.assertEqual(trace[0]['media_category'],'MEDIA_TOO_LARGE');client.assert_not_called()
        from test_phase16_security import SESSION,OTHER,USER
        for row,status in [({'id':SESSION,'student_id':OTHER,'skill':'speaking','score':None},403),
            ({'id':SESSION,'student_id':USER,'skill':'speaking','score':1},409),({'id':SESSION,'student_id':USER,'skill':'reading','score':None},400)]:
            public,trace,create,client,update=self.request(row=row);self.assertEqual(public.status_code,status);client.assert_not_called();update.assert_not_called()
    def test_invalid_uuid_cas_and_uncertain_write(self):
        from test_phase16_security import SESSION
        for params,status in [({'request_id':'PRIVATE_TOKEN_NOT_UUID'},400),({'expected_receipt':SESSION},409)]:
            public,trace,create,client,update=self.request(params=params);self.assertEqual(public.status_code,status);client.assert_not_called()
            self.assertNotIn('PRIVATE',json.dumps(trace))
        public,trace,create,client,update=self.request(write_failed=True)
        self.assertEqual(public.status_code,502);self.assertTrue(trace[0]['persistence_reached']);self.assertFalse(trace[0]['persistence_succeeded']);self.assertEqual(create.await_count,1)
    def test_idempotent_recovery_and_audio_hash_conflict_are_unchanged(self):
        import hashlib
        from test_phase16_security import SESSION,USER
        from speaking_test_support import established
        from app.services import speaking_state
        row=established({'id':SESSION,'student_id':USER,'skill':'speaking','score':None},'Saved synthetic transcript.')
        row['answers'][speaking_state.KEY].update(request_id=SESSION,audio_sha256=hashlib.sha256(wav()).hexdigest())
        public,trace,create,client,write=self.request(row=row)
        self.assertEqual(public.status_code,200);self.assertEqual(trace[0]['result'],'RECOVERED');self.assertFalse(trace[0]['persistence_reached']);client.assert_not_called();write.assert_not_called()
        row['answers'][speaking_state.KEY]['audio_sha256']='a'*64
        public,trace,create,client,write=self.request(row=row)
        self.assertEqual(public.status_code,409);client.assert_not_called();write.assert_not_called()
    def test_disabled_sink_failure_emit_failure_preserve_result_calls_cas_payload(self):
        for options in [{},{'body':webm(gap=.35)},{'provider_response':NS(text='')},{'provider_error':RuntimeError('PRIVATE_FAIL')}]:
            public,_,create,_,write=self.request(**options)
            for broken in [{'enabled':False},{'sink':True},{'emit_fail':True}]:
                other,traces,other_call,_,other_write=self.request(**options,**broken)
                self.assertEqual(other.status_code,public.status_code)
                first_public=public.json();second_public=other.json()
                if public.status_code==200:first_public['receipt']=second_public['receipt']='FRESH_RECEIPT'
                self.assertEqual(first_public,second_public)
                self.assertEqual(other_call.await_args_list,create.await_args_list);self.assertEqual(other_write.call_count,write.call_count)
                if write.call_count:
                    first=write.call_args.kwargs;second=other_write.call_args.kwargs
                    self.assertEqual(first['filters'],second['filters']);self.assertEqual(first['data']['writing_text'],second['data']['writing_text'])
                if not broken.get('enabled',True):self.assertEqual(traces,[])
    def test_privacy_schema_guards_and_real_jsonl_sink(self):
        import tempfile
        trace={'stages':[]};token=diag._current.set(trace)
        try:
            diag.observe(stage='MEDIA_VALIDATE',codec='PRIVATE_CODEC',mime='PRIVATE_MIME',filename='PRIVATE_FILE',
                audio=b'PRIVATE_BYTES',audio_sha256='PRIVATE_HASH',transcript='PRIVATE_TEXT',exception='PRIVATE_EXCEPTION',
                task='PRIVATE_TASK',prompt='PRIVATE_PROMPT',authorization='Bearer PRIVATE_TOKEN',url='https://PRIVATE.invalid',
                packet_count=999999,frame_count=999999,channel_count=999999)
            self.assertEqual(trace['packet_count'],20000);self.assertEqual(trace['channel_count'],8);self.assertNotIn('PRIVATE',json.dumps(trace))
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'transcription.jsonl'
                fake=NS(info=lambda data:path.write_text(data,encoding='utf-8'))
                with patch.object(diag,'_logger',fake):diag._emit(trace)
                self.assertNotIn('PRIVATE',path.read_text())
        finally:diag._current.reset(token)


class PreservationTests(unittest.TestCase):
    def test_four_file_production_scope_and_s1_function_ast(self):
        from speaking_visible_test_support import TASK_DIAGNOSTIC_FILES
        allowed={*FILES,'backend/app/core/transcription_diagnostics.py',*TASK_DIAGNOSTIC_FILES}
        from writing_targeted_test_support import historical_tracked_paths
        paths=historical_tracked_paths(ROOT)
        for name in paths:
            if name in allowed:continue
            old=subprocess.check_output(['git','show','9e4d020:'+name],cwd=ROOT)
            actual=(ROOT/name).read_bytes()
            from speaking_visible_test_support import before_visible
            actual=before_visible(name,actual)
            if old.startswith(b'version https://git-lfs.github.com/spec/v1'):
                import hashlib
                self.assertIn(hashlib.sha256(actual).hexdigest().encode(),old)
            else:self.assertEqual(old.replace(b'\r\n',b'\n'),actual.replace(b'\r\n',b'\n'),name)
        name='backend/app/routes/transcribe.py'
        def funcs(raw):return {n.name:ast.dump(without_observations(n),include_attributes=False) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        from speaking_lifecycle_test_support import without_lifecycle
        self.assertEqual(funcs(subprocess.check_output(['git','show','9e4d020:'+name],cwd=ROOT)),funcs(without_lifecycle(name,(ROOT/name).read_text())))


if __name__=='__main__':unittest.main()
