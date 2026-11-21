from collections import OrderedDict
from generation_test_support import semantic_transport
"""Metadata/privacy/behavior parity; all provider and database calls mocked."""
import asyncio
import copy
import json
import unittest
import uuid
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.core.config import settings
from app.core import generation_diagnostics as diag
from app.services.openai_service import generate_exercise
from app.services.source_windows import select_source, source_windows
from app.services.pdf_service import PDFExtractionResult
from test_phase16f1_generation import SOURCE, QUESTIONS, output, completion
from test_phase16_security import IDENTITY, MATERIAL, SESSION
from generation_test_support import safe_rpc


class DiagnosticTests(unittest.TestCase):
    def service(self, responses, recent=None):
        trace = diag.Trace()
        token = diag._current.set(trace)
        create = AsyncMock(side_effect=responses)
        create=semantic_transport(create)
        try:
            with patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=create)))):
                try:
                    result = asyncio.run(generate_exercise(SOURCE,'B1','reading',recent or [],[]))
                    failure = None
                except ValueError as exc:
                    result, failure = None, exc
        finally:
            diag._current.reset(token)
        return trace.data, create, result, failure

    def route(self, *, body=None, text=SOURCE, response=None, recent=None, emit_failure=False, environment='test', enabled=True):
        traces=[]
        original=dict(app.dependency_overrides)
        app.dependency_overrides[get_current_user]=lambda: IDENTITY
        payload={'action_id':SESSION,'material_id':MATERIAL,'skill':'reading','level':'B1'} if body is None else body
        def read(table,*args,**kwargs):
            return {'id':MATERIAL,'file_url':'private-fixture.pdf'} if table=='materials' else {'status':'Active','role':'student','cefr_level':'B1'}
        create=AsyncMock(return_value=response or completion(output()))
        create=semantic_transport(create)
        def emit(data):
            traces.append(copy.deepcopy(data))
            if emit_failure: raise OSError('PRIVATE_IO_SENTINEL')
        try:
            with patch.object(settings,'APP_ENV',environment), patch.object(settings,'GENERATION_DIAGNOSTICS',enabled), patch.object(diag,'_emit',side_effect=emit), patch('app.routes.ai.supabase_get_one',side_effect=read), patch('app.routes.ai.require_material_access'), patch('app.routes.ai.generation_rpc',side_effect=safe_rpc) as rpc, patch('app.routes.ai.load_recent_passages',return_value=[]),patch('app.services.reading_variety._snapshots',new_callable=OrderedDict),patch('app.routes.ai.load_recent_context',return_value=(recent or [],[])), patch('app.routes.ai.extract_from_private_storage',return_value=PDFExtractionResult(1,text)), patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                result=TestClient(app).post('/api/ai/exercise',json=payload,headers={'Authorization':'Bearer PRIVATE_JWT_SENTINEL','Cookie':'PRIVATE_COOKIE_SENTINEL'})
            return result,traces,create,rpc
        finally:
            app.dependency_overrides.clear(); app.dependency_overrides.update(original)

    def test_missing_action_validation_before_provider(self):
        response,traces,create,_=self.route(body={'material_id':MATERIAL,'skill':'reading','level':'B1'})
        self.assertEqual(response.status_code,422)
        self.assertEqual(response.json(),{'detail':'Please check the information and try again.'})
        self.assertEqual(traces[0]['final_stage'],'REQUEST_VALIDATION')
        self.assertEqual(traces[0]['application_error_code'],'request_validation')
        self.assertEqual(traces[0]['provider_call_count'],0); create.assert_not_awaited()
        self.assertNotIn('action_id',traces[0])
        self.assertEqual(response.headers['X-ULex-Request-ID'],traces[0]['request_id'])

    def test_empty_source_no_provider(self):
        response,traces,create,_=self.route(text='  ')
        self.assertEqual(response.status_code,422)
        self.assertEqual(traces[0]['final_stage'],'EMPTY_SOURCE')
        self.assertEqual(traces[0]['application_error_code'],'material_insufficient')
        self.assertTrue(traces[0]['recovery_checked'])
        self.assertFalse(traces[0]['persistence_reached']); create.assert_not_awaited()

    def test_malformed_envelope_bounded(self):
        trace,create,_,failure=self.service([NS()]*3)
        self.assertIsInstance(failure,ValueError); self.assertEqual(create.await_count,2)
        self.assertEqual(trace['provider_call_count'],2)
        self.assertEqual(trace['final_stage'],'PROVIDER_ENVELOPE')
        for attempt in trace['attempts']:
            self.assertTrue(attempt['provider_returned'])
            self.assertEqual(attempt['provider_status_class'],'malformed_response')
            self.assertEqual(attempt['attempt_failures'],{'MALFORMED_PROVIDER_ENVELOPE':1})

    def test_ten_grounding_failures_exact_accounting(self):
        data=output()
        for row in data['questions']:row['options'][0]='PRIVATE_UNSUPPORTED_ANSWER'
        trace,create,_,failure=self.service([completion(data)])
        self.assertIsInstance(failure,ValueError);self.assertEqual(create.await_count,2)
        self.assertEqual(trace['attempts'][0]['candidate_count_parsed'],5)
        self.assertEqual(trace['semantic_verifier']['contradicted_count'],5)
        self.assertEqual(trace['semantic_verifier']['reason_code_counts'],{'INSUFFICIENT_SUPPORT':5})
        self.assertNotIn('PRIVATE_',json.dumps(trace))

    def test_partial_pool_then_topup(self):
        first=output(); first['questions']=first['questions'][:2]
        second=output(); second['questions']=second['questions'][2:]
        for i,row in enumerate(second['questions']):row['question_index']=i
        trace,create,result,failure=self.service([completion(first),completion(second)])
        self.assertIsNone(failure); self.assertEqual(len(result.questions),5)
        self.assertEqual(create.await_count,3)
        self.assertEqual([a['candidate_count_parsed'] for a in trace['attempts']],[2,3])
        self.assertEqual([a['candidate_count_retained'] for a in trace['attempts']],[2,5])
        self.assertIn('top_up_only',create.call_args_list[1].kwargs['messages'][-1]['content'])

    def test_history_only_fallback_separate_from_invalidity(self):
        trace,create,result,failure=self.service([completion(output())]*3,QUESTIONS)
        self.assertIsNone(failure); self.assertEqual(len(result.questions),5)
        self.assertEqual(create.await_count,3)
        self.assertTrue(trace['hard_valid_fallback_existed']);self.assertTrue(trace['fallback_used'])
        self.assertEqual([a['history_similar_questions'] for a in trace['attempts']],[0,5])
        self.assertTrue(all(not a['rejections'] for a in trace['attempts']))

    def test_success_and_persistence(self):
        response,traces,create,rpc=self.route()
        self.assertEqual(response.status_code,200); self.assertEqual(create.await_count,2)
        trace=traces[0]
        self.assertEqual(trace['final_stage'],'SUCCESS')
        self.assertTrue(trace['persistence_reached']);self.assertTrue(trace['persistence_succeeded'])
        self.assertFalse(trace['durable_action_found'])
        self.assertEqual(trace['window_start'],0);self.assertEqual(trace['window_end'],len(SOURCE))
        self.assertEqual(rpc.call_count,2)
        self.assertNotIn('correct_index',response.text)

    def test_private_content_not_in_output(self):
        response,traces,_,_=self.route()
        serialized=json.dumps(traces)
        for private in (SOURCE,*QUESTIONS,'correct_index','source_quote','PRIVATE_JWT_SENTINEL','PRIVATE_COOKIE_SENTINEL','private-fixture.pdf','@'):
            self.assertNotIn(private,serialized)
        # The approved metadata key "retained_blueprint_types_after_attempt"
        # contains the letters "blue"; reject the private word, not that key.
        self.assertNotRegex(serialized,r'(?i)\bblue\b')
        trace=diag.Trace();trace.note({'action_id':'PRIVATE_JWT_SENTINEL','skill':{'email':'PRIVATE_EMAIL'},'cefr':['PRIVATE_SECRET'],'pdf_text':'PRIVATE_PDF','email':'student@example.invalid','provider_body':'PRIVATE_PROVIDER'})
        self.assertNotIn('PRIVATE_',json.dumps(trace.data)); self.assertNotIn('example.invalid',json.dumps(trace.data))

    def test_provider_error_body_never_logged(self):
        import httpx
        from openai import RateLimitError
        error=RateLimitError('PRIVATE_PROVIDER_BODY',response=httpx.Response(429,request=httpx.Request('POST','https://private.invalid')),body={'secret':'PRIVATE_KEY'})
        trace=diag.Trace();token=diag._current.set(trace)
        try:
            create=AsyncMock(side_effect=error)
            create=semantic_transport(create)
            with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                with self.assertRaises(RuntimeError):asyncio.run(generate_exercise(SOURCE,'B1','reading'))
        finally:diag._current.reset(token)
        self.assertEqual(trace.data['provider_call_count'],1)
        self.assertEqual(trace.data['attempts'][0]['provider_status_class'],'rate_limited')
        self.assertNotIn('PRIVATE_',json.dumps(trace.data));self.assertNotIn('private.invalid',json.dumps(trace.data))

    def test_disabled_and_production_behavior_parity(self):
        enabled,traces,_,_=self.route()
        for environment,flag in [('test',False),('production',True)]:
            disabled,empty,_,_=self.route(environment=environment,enabled=flag)
            self.assertEqual(enabled.status_code,disabled.status_code)
            self.assertEqual(enabled.json(),disabled.json());self.assertEqual(empty,[])
            self.assertNotIn('X-ULex-Request-ID',disabled.headers)

    def test_file_failure_does_not_change_result(self):
        response,_,_,_=self.route(emit_failure=True)
        self.assertEqual(response.status_code,200)
        self.assertNotIn('PRIVATE_IO_SENTINEL',response.text)

    def test_source_offset_repeated_regions_unchanged(self):
        text='A repeated sentence. ' * 3000
        windows=source_windows(text)
        for action in range(len(windows)):
            trace=diag.Trace();token=diag._current.set(trace)
            try:chosen=select_source(text,'owner','material','reading',str(uuid.UUID(int=action)))
            finally:diag._current.reset(token)
            self.assertEqual(chosen,text[trace.data['window_start']:trace.data['window_end']])
            self.assertIn(chosen,windows)
            self.assertEqual(len(chosen),trace.data['window_length'])

    def test_prompt_and_transport_parameters_unchanged(self):
        calls=[]
        for traced in (False,True):
            token=diag._current.set(diag.Trace() if traced else None)
            create=AsyncMock(return_value=completion(output()))
            create=semantic_transport(create)
            try:
                with patch('app.services.openai_service.uuid.uuid4',return_value=uuid.UUID(int=1)),patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                    asyncio.run(generate_exercise(SOURCE,'B1','reading'))
                calls.append(create.call_args.kwargs)
            finally:diag._current.reset(token)
        self.assertEqual(calls[0],calls[1])

if __name__=='__main__':unittest.main()
