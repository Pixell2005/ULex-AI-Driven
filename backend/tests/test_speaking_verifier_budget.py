"""Explicit Feedback Verifier budget; synthetic responses and SDK MockTransport."""
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from app.services import speaking_semantics as semantics
from app.core import speaking_evaluation_provider_diagnostics as metadata
import test_speaking_feedback_verifier as boundary_fixture
import test_speaking_s3 as fixtures


class FeedbackBudgetTests(unittest.TestCase):
    def boundary(self):
        b=boundary_fixture.BoundaryTests();b.setUp();self.addCleanup(b.doCleanups);return b

    def test_historical_600_reasoning_length_is_reproduced_without_automatic_retry(self):
        response=boundary_fixture.envelope('',finish='length')
        response.usage=NS(prompt_tokens=3550,completion_tokens=600,total_tokens=4150,
                          completion_tokens_details=NS(reasoning_tokens=600))
        b=self.boundary();before=copy.deepcopy(b.fixture.fixture.row)
        with patch.object(semantics,'FEEDBACK_VERIFIER_MAX_COMPLETION_TOKENS',600):
            result,call=b.run_case(response)
        self.assertEqual(result.status_code,502);self.assertEqual(call.await_count,2)
        self.assertEqual(b.fixture.fixture.row,before);b.persist.assert_not_called()
        row=metadata.project(b.fixture.traces[-1]['speaking_provider_calls'])[-1]
        self.assertEqual(row['configured_max_output_tokens'],600)
        self.assertEqual(row['finish_reason'],'length')
        self.assertEqual(row['envelope_subreason'],'FINISH_LENGTH')
        self.assertEqual(row['usage']['reasoning_tokens']['value'],600)

    def test_new_budget_valid_json_and_effective_diagnostics_preserve_evaluator(self):
        response=boundary_fixture.reply(fixtures.decision('feedback'))
        response.usage=NS(prompt_tokens=3550,completion_tokens=800,total_tokens=4350,
                          completion_tokens_details=NS(reasoning_tokens=600))
        b=self.boundary();result,call=b.run_case(response)
        self.assertEqual(result.status_code,200)
        self.assertEqual([c.kwargs['max_completion_tokens'] for c in call.await_args_list],[4000,1600])
        self.assertTrue(all(c.kwargs['model']=='gpt-5.5' for c in call.await_args_list))
        self.assertEqual(call.await_args_list[1].kwargs['response_format'],semantics.feedback_response_format())
        row=metadata.project(b.fixture.traces[-1]['speaking_provider_calls'])[-1]
        self.assertEqual(row['configured_max_output_tokens'],1600)
        self.assertEqual(row['usage']['reasoning_tokens']['value'],600)
        self.assertEqual(row['finish_reason'],'stop')
        b.persist.assert_called_once()
        saved=copy.deepcopy(b.fixture.fixture.row)
        self.assertEqual(b.fixture.run_evaluation().status_code,200)
        self.assertEqual(call.await_count,2);self.assertEqual(b.fixture.fixture.row,saved)

    def test_new_budget_length_refusal_and_invalid_json_still_stop_after_two_calls(self):
        for response in (boundary_fixture.envelope('{}',finish='length'),
                         boundary_fixture.envelope('{}',refusal='PRIVATE_REFUSAL'),
                         boundary_fixture.envelope('PRIVATE_INVALID_JSON')):
            b=self.boundary()
            try:
                result,call=b.run_case(response)
                self.assertEqual(result.status_code,502);self.assertEqual(call.await_count,2)
                self.assertEqual(call.await_args_list[1].kwargs['max_completion_tokens'],1600)
                b.persist.assert_not_called();self.assertIsNone(b.fixture.fixture.row['score'])
                self.assertNotIn('PRIVATE',json.dumps(b.fixture.traces))
            finally:b.doCleanups()

    def test_native_generation_and_task_verifier_budgets_are_unchanged(self):
        from speaking_native_test_support import Harness
        with Harness('C2') as h:
            self.assertEqual(h.generate().status_code,200)
            self.assertEqual([(role,p['max_output_tokens']) for role,p in h.calls],[('generation',4000),('task_verifier',3000)])
            self.assertTrue(all(p['model']=='gpt-5.5' for _,p in h.calls))


class SDKBudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_feedback_only_1600_and_legacy_task_600_reach_actual_sdk(self):
        import httpx
        from openai import AsyncOpenAI
        for kind,expected in (('feedback',1600),('task',600)):
            observed=[]
            def handle(request):
                body=json.loads(request.content);observed.append(body)
                return httpx.Response(200,json={'id':'synthetic','object':'chat.completion','created':0,'model':'gpt-5.5',
                    'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(fixtures.decision(kind))}}]})
            async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
                async with AsyncOpenAI(api_key='offline-placeholder',base_url='https://offline.invalid/v1',http_client=http,max_retries=0) as client:
                    self.assertTrue(await semantics.verify(client,kind,{'transcript':'Synthetic learner text.','trusted_source':None}))
            self.assertEqual(len(observed),1)
            self.assertEqual(observed[0]['max_completion_tokens'],expected)
            self.assertEqual(observed[0]['reasoning_effort'],'low')
            self.assertEqual(observed[0]['model'],'gpt-5.5')
            self.assertFalse(observed[0]['store'])
