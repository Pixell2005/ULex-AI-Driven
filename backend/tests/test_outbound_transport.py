from final_stabilization_test_support import historical_inventory
from writing_diag_test_support import historical_writing_file
"""Actual HTTPX clients/streams on mock transports; no network or providers."""
import asyncio
import copy
import hashlib
from generate_back_test_support import without_generate_back
from tts_provider_test_support import without_tts_provider
from speaking_quote_test_support import without_speaking_quote
import json
import logging
from pathlib import Path
from contextlib import ExitStack
import tempfile
import unittest
from unittest.mock import patch
import uuid
import httpx
from app.core import generation_diagnostics as generation
from app.core import outbound_transport_diagnostics as diag
from app.core.config import settings
from app.services import supabase_service as service
from outbound_test_support import without_outbound,ROOT

ActualClient=httpx.Client
REAL_EMIT=diag._emit
PRIVATE='PRIVATE_SENTINEL'
ALLOWED={'request_id','skill','stage','operation_category','client_scope','attempt','outcome','exception_class','elapsed_bucket','http_status_class'}

class Body(httpx.SyncByteStream):
    def __init__(self,data,fail=None):self.data=data;self.fail=fail;self.closed=False
    def __iter__(self):
        yield self.data
        if self.fail:raise self.fail
    def close(self):self.closed=True

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close);self.events=[];self.clients=[];self.responses=[];self.bodies=[]
        self.stack.enter_context(patch.object(settings,'APP_ENV','test'))
        self.stack.enter_context(patch.object(settings,'GENERATION_DIAGNOSTICS',True))
        self.stack.enter_context(patch.object(settings,'SUPABASE_URL','https://private-sentinel.invalid'))
        self.stack.enter_context(patch.object(settings,'SUPABASE_SERVICE_ROLE_KEY',PRIVATE))
        self.sink=self.stack.enter_context(patch.object(diag,'_emit',side_effect=lambda item:self.events.append(copy.deepcopy(item))))
        self.trace=generation.Trace();self.trace.note({'skill':'reading'})
        self.token=generation._current.set(self.trace);self.addCleanup(generation._current.reset,self.token)
    def call(self,kind='metadata',error=None,status=200,stream_error=None):
        stage='MATERIAL_LOAD' if kind=='metadata' else 'PDF_EXTRACTION'
        generation.stage(stage)
        def handle(request):
            if error:raise error
            content=(b'[{"private":"PRIVATE_SENTINEL"}]' if kind=='metadata' else b'%PDF PRIVATE_SENTINEL')
            body=Body(content,stream_error);self.bodies.append(body)
            response=httpx.Response(status,stream=body);self.responses.append(response);return response
        def factory(**kwargs):
            client=ActualClient(timeout=kwargs['timeout'],transport=httpx.MockTransport(handle));self.clients.append(client);return client
        with patch.object(service.httpx,'Client',side_effect=factory):
            return service.supabase_get_one('materials',{'private_id':PRIVATE},PRIVATE) if kind=='metadata' else service.supabase_download_object(PRIVATE,PRIVATE+'.pdf')
    def safe(self):
        for event in self.events:
            self.assertLessEqual(set(event),ALLOWED);self.assertEqual(event['attempt'],1)
            self.assertEqual(event['client_scope'],'PER_CALL_CONTEXT_MANAGER')
            for token in [PRIVATE,'private-sentinel.invalid','https://','private_id','.pdf','apikey','Bearer','materials']:
                self.assertNotIn(token,json.dumps(event))
    def test_metadata_success_safe_event_and_cleanup(self):
        self.assertEqual(self.call(),{'private':PRIVATE});self.assertEqual(len(self.events),1)
        event=self.events[0];self.assertEqual(event['operation_category'],'SUPABASE_METADATA');self.assertEqual(event['outcome'],'HTTP_SUCCESS')
        self.assertEqual(event['http_status_class'],'2XX');self.assertIsNone(event['exception_class']);self.safe()
        self.assertTrue(self.clients[0].is_closed);self.assertTrue(self.responses[0].is_closed);self.assertTrue(self.bodies[0].closed)
    def test_metadata_connect_timeout_exact_error_preserved_and_client_closed(self):
        error=httpx.ConnectTimeout(PRIVATE)
        with self.assertRaises(httpx.ConnectTimeout) as caught:self.call(error=error)
        self.assertIs(caught.exception,error);self.assertEqual(self.events[0]['operation_category'],'SUPABASE_METADATA')
        self.assertEqual(self.events[0]['exception_class'],'ConnectTimeout');self.assertNotIn('http_status_class',self.events[0]);self.safe()
        self.assertTrue(self.clients[0].is_closed)
    def test_storage_connect_timeout_exact_error_and_category(self):
        error=httpx.ConnectTimeout(PRIVATE)
        with self.assertRaises(httpx.ConnectTimeout) as caught:self.call('storage',error)
        self.assertIs(caught.exception,error);self.assertEqual(self.events[0]['operation_category'],'SUPABASE_STORAGE_DOWNLOAD')
        self.assertEqual(self.events[0]['stage'],'PDF_EXTRACTION');self.assertEqual(self.events[0]['exception_class'],'ConnectTimeout');self.safe()
    def test_storage_success_reads_complete_body_and_closes_stream(self):
        self.assertEqual(self.call('storage'),b'%PDF PRIVATE_SENTINEL');self.assertTrue(self.responses[0].is_closed);self.assertTrue(self.bodies[0].closed)
        self.assertEqual(self.events[0]['outcome'],'HTTP_SUCCESS');self.safe()
    def test_read_failure_closes_partial_stream_and_client(self):
        with self.assertRaises(httpx.ReadTimeout):self.call('storage',stream_error=httpx.ReadTimeout(PRIVATE))
        self.assertEqual(self.events[0]['exception_class'],'ReadTimeout');self.assertTrue(self.bodies[0].closed);self.assertTrue(self.clients[0].is_closed)
    def test_non_200_keeps_existing_runtimeerror_and_http_class(self):
        with self.assertRaises(RuntimeError):self.call(status=503)
        self.assertEqual(self.events[0]['http_status_class'],'5XX');self.assertEqual(self.events[0]['outcome'],'HTTP_ERROR');self.safe()
    def test_timeout_then_success_uses_new_client_and_isolated_request_context(self):
        with self.assertRaises(httpx.ConnectTimeout):self.call(error=httpx.ConnectTimeout(PRIVATE))
        first=self.trace.data['request_id'];self.trace.data['request_id']=str(uuid.uuid4());self.call()
        self.assertEqual([e['outcome'] for e in self.events],['EXCEPTION','HTTP_SUCCESS'])
        self.assertEqual(self.events[0]['request_id'],first);self.assertNotEqual(self.events[1]['request_id'],first)
        self.assertIsNot(self.clients[0],self.clients[1]);self.assertTrue(all(client.is_closed for client in self.clients));self.safe()
    def test_production_disabled_even_with_trace_and_opt_in(self):
        with patch.object(settings,'APP_ENV','production'):self.call()
        self.sink.assert_not_called()
    def test_flag_disabled_no_sink_or_clock(self):
        with patch.object(settings,'GENERATION_DIAGNOSTICS',False),patch.object(diag,'perf_counter',side_effect=AssertionError('No diagnostic clock')):self.call()
        self.sink.assert_not_called()
    def test_sink_failure_preserves_success_and_original_timeout(self):
        self.sink.side_effect=OSError(PRIVATE)
        self.assertEqual(self.call(),{'private':PRIVATE})
        error=httpx.ConnectTimeout(PRIVATE)
        with self.assertRaises(httpx.ConnectTimeout) as caught:self.call('storage',error)
        self.assertIs(caught.exception,error);self.assertTrue(all(c.is_closed for c in self.clients))
    def test_context_failure_is_nonfatal(self):
        with patch.object(diag,'_context',side_effect=ValueError(PRIVATE)):self.call()
        self.sink.assert_not_called()
    def test_elapsed_buckets_only(self):
        for seconds,expected in [(0,'LT_250MS'),(.249,'LT_250MS'),(.25,'250MS_1S'),(.999,'250MS_1S'),(1,'1S_5S'),(5,'5S_10S'),(10,'10S_PLUS'),(99,'10S_PLUS')]:
            self.assertEqual(diag._elapsed(seconds),expected)
        with patch.object(diag,'perf_counter',side_effect=[10.,16.]):self.call()
        self.assertEqual(self.events[0]['elapsed_bucket'],'5S_10S');self.assertNotIn('timestamp',self.events[0])
    def test_unknown_exception_name_never_serialized(self):
        class PRIVATE_SENTINEL(Exception):pass
        with self.assertRaises(PRIVATE_SENTINEL):self.call(error=PRIVATE_SENTINEL(PRIVATE))
        self.assertEqual(self.events[0]['exception_class'],'OTHER_EXCEPTION');self.safe()
    def test_cancelled_error_re_raised_and_cleanup_preserved(self):
        error=asyncio.CancelledError(PRIVATE)
        with self.assertRaises(asyncio.CancelledError) as caught:self.call('storage',error)
        self.assertIs(caught.exception,error);self.assertEqual(self.events[0]['outcome'],'CANCELLED');self.assertTrue(self.clients[0].is_closed);self.safe()
    def test_only_target_skill_and_stage_and_valid_server_id_are_traced(self):
        for update in [{'skill':'speaking'},{'skill':'writing'},{'request_id':PRIVATE}]:
            original=dict(self.trace.data);self.trace.data.update(update);self.call();self.trace.data=original
        generation.stage('AUTHORIZATION')
        with diag.span('SUPABASE_METADATA') as event:event.response(200)
        self.assertEqual(self.events,[])
    def test_file_records_are_flat_bounded_safe_json(self):
        with tempfile.TemporaryDirectory() as folder:
            logger=logging.getLogger('ulex.outbound_transport.safe')
            saved_handlers=list(logger.handlers);logger.handlers=[]
            try:
                with patch.object(diag,'OUTPUT',Path(folder)/'trace.jsonl'),patch.object(diag,'_logger',None):
                    self.sink.side_effect=REAL_EMIT
                    self.call()
                    for handler in logger.handlers:handler.flush()
                    logged=json.loads((Path(folder)/'trace.jsonl').read_text())
                    self.assertEqual(set(logged),ALLOWED);self.assertNotIn(PRIVATE,json.dumps(logged))
                    self.assertEqual(logger.handlers[0].backupCount,3);self.assertEqual(logger.handlers[0].maxBytes,65536)
            finally:
                for handler in logger.handlers:handler.close()
                logger.handlers=saved_handlers

    def route_timeout(self,storage=False,enabled=True):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY,ACTIVE,MATERIAL
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        def factory(**kwargs):
            def fail(request):raise httpx.ConnectTimeout(PRIVATE)
            client=ActualClient(timeout=kwargs['timeout'],transport=httpx.MockTransport(fail));self.clients.append(client);return client
        try:
            with TestClient(app,raise_server_exceptions=False) as client,patch.object(settings,'GENERATION_DIAGNOSTICS',enabled),patch.object(generation,'_emit'),patch('app.routes.ai.require_material_access'),patch('app.routes.ai.generation_rpc',return_value=None),patch('app.routes.ai.load_recent_context',return_value=([],[])):
                with patch.object(service.httpx,'Client',side_effect=factory):
                    if storage:
                        with patch('app.routes.ai.supabase_get_one',side_effect=[{'id':MATERIAL,'file_url':'synthetic.pdf'},{**ACTIVE,'cefr_level':'B1'}]):
                            response=client.post('/api/ai/exercise',json={'action_id':str(uuid.uuid4()),'material_id':MATERIAL,'skill':'listening','level':'B1'})
                    else:
                        response=client.post('/api/ai/exercise',json={'action_id':str(uuid.uuid4()),'material_id':MATERIAL,'skill':'reading','level':'B1'})
            return response
        finally:app.dependency_overrides.clear()
    def test_actual_metadata_route_correlates_request_id_and_keeps_500_with_or_without_diagnostics(self):
        response=self.route_timeout()
        self.assertEqual(response.status_code,500);self.assertEqual(len(self.events),1)
        self.assertEqual(self.events[0]['request_id'],response.headers['x-ulex-request-id'])
        self.assertEqual(self.events[0]['operation_category'],'SUPABASE_METADATA');self.assertEqual(self.events[0]['exception_class'],'ConnectTimeout')
        public=response.json();self.events.clear()
        disabled=self.route_timeout(enabled=False)
        self.assertEqual(disabled.status_code,500);self.assertEqual(disabled.json(),public);self.assertEqual(self.events,[])
    def test_actual_storage_route_correlates_listening_pdf_failure_without_status_conversion(self):
        response=self.route_timeout(storage=True)
        self.assertEqual(response.status_code,500);self.assertEqual(len(self.events),1)
        self.assertEqual(self.events[0]['request_id'],response.headers['x-ulex-request-id'])
        self.assertEqual(self.events[0]['skill'],'listening');self.assertEqual(self.events[0]['operation_category'],'SUPABASE_STORAGE_DOWNLOAD');self.safe()

class PreservationTests(unittest.TestCase):
    def test_only_two_scoped_production_paths_and_actual_behavior_ast_unchanged(self):
        before=json.loads((ROOT/'docs/outbound-transport-baseline.json').read_text())
        allowed=set(json.loads((ROOT/'docs/outbound-transport-allowlist.json').read_text()))
        current={p.relative_to(ROOT).as_posix():hashlib.sha256(without_speaking_quote(p.relative_to(ROOT).as_posix(),without_tts_provider(p.relative_to(ROOT).as_posix(),without_generate_back(p.relative_to(ROOT).as_posix(),p.read_bytes())))).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts and historical_writing_file(p)}
        current=historical_inventory(current,before)
        changed={name for name,digest in before.items() if current.get(name)!=digest}|set(current).difference(before)
        self.assertFalse(changed-allowed,sorted(changed-allowed))
        original=without_outbound('backend/app/services/supabase_service.py',(ROOT/'backend/app/services/supabase_service.py').read_bytes())
        self.assertEqual(hashlib.sha256(original).hexdigest(),before['backend/app/services/supabase_service.py'])
