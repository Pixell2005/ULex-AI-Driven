from outbound_test_support import without_outbound
"""Offline feedback verifier failure boundaries; no real requests/captures."""
import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
from app.services import speaking_semantics as semantics
from app.core import evaluation_diagnostics as diag
import test_speaking_s3 as fixtures
import test_speaking_evaluation_422 as route

ROOT=Path(__file__).resolve().parents[2]
def envelope(content,**kwargs):return NS(choices=[NS(message=NS(content=content,refusal=kwargs.get('refusal')),finish_reason=kwargs.get('finish','stop'))])
def reply(value):return envelope(json.dumps(value))

class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.fixture=route.EvaluationTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.persist=self.fixture.fixture.stack.enter_context(patch('app.routes.evaluate.supabase_update_one',side_effect=self.fixture.fixture.commit))

    def run_case(self,result,*,enabled=True,broken_sink=False):
        call=AsyncMock(side_effect=[reply(fixtures.feedback()),result])
        client=NS(chat=NS(completions=NS(create=call)))
        with patch('app.services.openai_service._get_client',return_value=client),patch('app.core.evaluation_diagnostics.settings.GENERATION_DIAGNOSTICS',enabled):
            if broken_sink:
                with patch('app.core.evaluation_diagnostics._emit',side_effect=RuntimeError('PRIVATE_SINK')):response=self.fixture.run_evaluation()
            else:response=self.fixture.run_evaluation()
        return response,call

    def assert_failure(self,result,category,expected):
        response,call=self.run_case(result)
        self.assertEqual(response.status_code,502,response.text);self.assertEqual(call.await_count,2)
        self.persist.assert_not_called();self.assertIsNone(self.fixture.fixture.row['score'])
        trace=self.fixture.traces[-1];self.assertEqual(trace['category'],category)
        attempt=trace['attempts'][0]
        self.assertEqual(attempt['category'],category)
        for key in diag.VERIFIER_FLAGS:self.assertEqual(attempt[key],expected.get(key,False),key)
        self.assertNotIn('PRIVATE',json.dumps(trace));self.assertNotIn('PRIVATE',response.text)

    def test_transport_failure_before_return(self):
        self.assert_failure(RuntimeError('PRIVATE_TRANSPORT'),'FEEDBACK_VERIFIER_TRANSPORT_FAILURE',{'verifier_started':True})

    def test_invalid_envelopes_after_return(self):
        cases=[NS(),NS(choices=[]),envelope('{}',refusal='PRIVATE_REFUSAL'),envelope('{}',finish='length'),envelope('{}',finish='content_filter')]
        for value in cases:
            self.fixture.traces.clear()
            self.assert_failure(value,'FEEDBACK_VERIFIER_ENVELOPE_INVALID',{'verifier_started':True,'verifier_returned':True})

    def test_invalid_json_after_valid_envelope(self):
        for value in ['PRIVATE_NON_JSON','{"x":1,"x":2}','{"x":NaN}',None,'```json\n{}\n```']:
            self.assert_failure(envelope(value),'FEEDBACK_VERIFIER_JSON_INVALID',{'verifier_started':True,'verifier_returned':True,'verifier_envelope_valid':True})

    def test_wrong_schema_after_json_parse(self):
        valid=fixtures.decision('feedback')
        variants=[{},[],{**valid,'candidate_index':0.0},{**valid,'candidate_index':False},
            {**valid,'corrections_real':1},{**valid,'reason_code':['ACCEPTED']},{**valid,'PRIVATE_EXTRA':'PRIVATE_BODY'}]
        for value in variants:
            self.assert_failure(reply(value),'FEEDBACK_VERIFIER_SCHEMA_INVALID',{'verifier_started':True,'verifier_returned':True,'verifier_envelope_valid':True,'verifier_json_valid':True,'verifier_verdict_reached':True})

    def test_inconsistent_verdict_not_semantic_rejection(self):
        valid=fixtures.decision('feedback')
        for value in [{**valid,'reason_code':'UNCERTAIN'},{**valid,'corrections_real':False}]:
            self.assert_failure(reply(value),'FEEDBACK_VERIFIER_VERDICT_INVALID',{'verifier_started':True,'verifier_returned':True,'verifier_envelope_valid':True,'verifier_json_valid':True,'verifier_verdict_reached':True})

    def test_unexpected_local_verdict_error_is_internal_502(self):
        with patch('app.services.speaking_semantics.verdict',side_effect=ValueError('PRIVATE_INTERNAL')):
            self.assert_failure(reply(fixtures.decision('feedback')),'FEEDBACK_VERIFIER_INTERNAL_FAILURE',{'verifier_started':True,'verifier_returned':True,'verifier_envelope_valid':True,'verifier_json_valid':True,'verifier_verdict_reached':True})

    def test_local_request_setup_failure_is_not_transport(self):
        token=diag._current.set({'stages':[]})
        try:
            import asyncio
            call=AsyncMock();client=NS(chat=NS(completions=NS(create=call)))
            with self.assertRaises(semantics.FeedbackVerifierUnavailable) as caught:
                asyncio.run(semantics.verify(client,'feedback',{'unsupported':object()}))
            self.assertEqual(caught.exception.category,'FEEDBACK_VERIFIER_INTERNAL_FAILURE');call.assert_not_called()
            self.assertNotIn('verifier_started',diag._current.get())
        finally:diag._current.reset(token)

    def test_json_parser_internal_failure_remains_fail_closed(self):
        real=semantics.strict_json
        def parse(value):
            if value=='PRIVATE_RECURSION':raise RecursionError('PRIVATE_INTERNAL')
            return real(value)
        with patch('app.services.speaking_semantics.strict_json',side_effect=parse):
            self.assert_failure(envelope('PRIVATE_RECURSION'),'FEEDBACK_VERIFIER_INTERNAL_FAILURE',{'verifier_started':True,'verifier_returned':True,'verifier_envelope_valid':True})

    def test_valid_accepted_null_context_persists_and_duplicate_recovers(self):
        response,call=self.run_case(reply(fixtures.decision('feedback')))
        self.assertEqual(response.status_code,200);self.assertEqual(self.persist.call_count,1)
        attempt=self.fixture.traces[-1]['attempts'][0]
        for key in diag.VERIFIER_FLAGS:self.assertTrue(attempt[key],key)
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertIsNone(payload['trusted_source']['student_visible_context'])
        self.assertNotIn('quote',payload['trusted_source']);self.assertNotIn('expected_response_context',payload['trusted_source'])
        self.assertEqual(payload['transcript'],fixtures.TRANSCRIPT)
        self.assertEqual(call.await_args_list[1].kwargs['response_format'],semantics.feedback_response_format())
        self.assertEqual(call.await_args_list[1].kwargs['max_completion_tokens'],1600)
        self.assertEqual(self.fixture.run_evaluation().status_code,200);self.assertEqual(self.persist.call_count,1)

    def test_grounded_context_is_exact_saved_public_text(self):
        self.fixture.snapshot.update(task_mode='CONTEXT_EXPLANATION',context_requirement='CONTEXT_GROUNDED',public_context=fixtures.SOURCE)
        response,call=self.run_case(reply(fixtures.decision('feedback')));self.assertEqual(response.status_code,200)
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertEqual(payload['trusted_source']['student_visible_context'],fixtures.SOURCE)

    def test_valid_rejection_is_422_not_unavailable_and_never_persisted(self):
        rejected=fixtures.decision('feedback','no_invented_error','INVENTED_ERROR')
        client,call=fixtures.client([fixtures.feedback(),rejected]*2)
        with patch('app.services.openai_service._get_client',return_value=client):response=self.fixture.run_evaluation()
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,4);self.persist.assert_not_called()
        for attempt in self.fixture.traces[-1]['attempts']:
            self.assertTrue(attempt['verifier_verdict_valid']);self.assertFalse(attempt['semantic_accepted'])

    def test_disabled_diagnostics_same_failure(self):
        response,call=self.run_case(reply({}),enabled=False)
        self.assertEqual(response.status_code,502);self.assertEqual(call.await_count,2);self.persist.assert_not_called();self.assertEqual(self.fixture.traces,[])

    def test_sink_failure_same_acceptance(self):
        response,call=self.run_case(reply(fixtures.decision('feedback')),broken_sink=True)
        self.assertEqual(response.status_code,200);self.assertEqual(call.await_count,2);self.assertEqual(self.persist.call_count,1)

    def test_latest_real_shape_score_invalid_then_verifier_failure(self):
        client,call=fixtures.client([{},fixtures.feedback(),{}])
        with patch('app.services.openai_service._get_client',return_value=client):response=self.fixture.run_evaluation()
        self.assertEqual(response.status_code,502);self.assertEqual(call.await_count,3);self.persist.assert_not_called()
        first,second=self.fixture.traces[-1]['attempts']
        self.assertEqual(first['category'],'FEEDBACK_OVERALL_SCORE_INVALID');self.assertFalse(first['verifier_started'])
        self.assertTrue(second['feedback_parsed']);self.assertEqual(second['category'],'FEEDBACK_VERIFIER_SCHEMA_INVALID')

    def test_diagnostics_reject_unknown_values_and_reason_text(self):
        token=diag._current.set({'stages':[]})
        try:
            diag.observe(attempt=1,verifier_started=True,verifier_returned='PRIVATE',reason='PRIVATE',category='PRIVATE',provider_body='PRIVATE')
            self.assertNotIn('PRIVATE',json.dumps(diag._current.get()))
        finally:diag._current.reset(token)

class PreservationTests(unittest.TestCase):
    def test_only_verifier_boundary_files_changed(self):
        allowed={'backend/app/routes/ai.py','backend/app/routes/evaluate.py','backend/app/routes/speaking_pending.py','backend/app/routes/transcribe.py','backend/app/services/speaking_state.py','frontend/src/lib/speaking-pending.ts','frontend/src/pages/student/Exercise.tsx','frontend/src/pages/student/GeneratePractice.tsx','backend/app/main.py','backend/app/services/learning_review.py','backend/app/services/speaking_feedback.py','backend/app/services/speaking_semantics.py','backend/app/core/evaluation_diagnostics.py'}
        # Current task's source edits are authorized; other paths remain frozen.
        allowed.update({'backend/app/services/speaking_generation.py','backend/app/services/speaking_source.py',
            'frontend/src/components/layout/AppShell.tsx'})
        before=json.loads((ROOT/'docs/speaking-feedback-verifier-baseline.json').read_text())
        for name,digest in before.items():
            if name not in allowed:self.assertEqual(hashlib.sha256(without_outbound(name,(ROOT/name).read_bytes())).hexdigest(),digest,name)

class SDKCompatibilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_installed_sdk_serializes_feedback_format_without_network(self):
        import httpx
        from openai import AsyncOpenAI
        from app.core.config import settings
        observed=[]
        def handle(request):
            body=json.loads(request.content)
            observed.append({key:body[key] for key in ['model','response_format','max_completion_tokens','reasoning_effort','store']})
            return httpx.Response(200,json={'id':'offline-completion','object':'chat.completion','created':1,
                'model':settings.OPENAI_MODEL,'choices':[{'index':0,'finish_reason':'stop',
                    'message':{'role':'assistant','content':json.dumps(fixtures.decision('feedback'))}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
            async with AsyncOpenAI(api_key='offline-placeholder',base_url='https://offline.invalid/v1',
                http_client=http,max_retries=0,timeout=60.0) as client:
                self.assertTrue(await semantics.verify(client,'feedback',{'transcript':'Invented learner text.','trusted_source':None}))
        self.assertEqual(observed,[{'model':'gpt-5.5','response_format':semantics.feedback_response_format(),'max_completion_tokens':1600,'reasoning_effort':'low','store':False}])
