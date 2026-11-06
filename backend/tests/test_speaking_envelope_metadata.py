"""Offline envelope cases and pending-session retry; synthetic responses only."""
import copy
import json
from datetime import datetime
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch

from app.core import evaluation_diagnostics as diag
from app.core import speaking_evaluation_provider_diagnostics as meta
from app.services import speaking_state
from test_speaking_feedback_verifier import envelope, reply
import test_speaking_feedback_verifier as verifier_fixture
import test_speaking_s3 as fixtures


class EnvelopeMetadataTests(unittest.TestCase):
    def boundary(self):
        boundary=verifier_fixture.BoundaryTests();boundary.setUp()
        self.addCleanup(boundary.doCleanups)
        return boundary

    def test_all_envelope_and_content_boundaries_remain_fail_closed(self):
        cases=[(NS(),'CHOICES_MISSING','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (None,'RESPONSE_SHAPE_INVALID','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            ({'choices':[]},'RESPONSE_SHAPE_INVALID','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (NS(choices=None),'CHOICES_TYPE_INVALID','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (NS(choices=[]),'CHOICES_EMPTY','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (NS(choices=[None]),'CHOICE_INVALID','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (NS(choices=[NS()]),'MESSAGE_MISSING','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (NS(choices=[NS(message=None)]),'MESSAGE_INVALID','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (NS(choices=[NS(message=NS(),finish_reason='stop')]),'CONTENT_MISSING','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (envelope('{}',refusal='PRIVATE_REFUSAL'),'REFUSAL','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (envelope('{}',finish='length'),'FINISH_LENGTH','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (envelope('{}',finish='content_filter'),'FINISH_CONTENT_FILTER','FEEDBACK_VERIFIER_ENVELOPE_INVALID'),
            (envelope(None),'CONTENT_NULL','FEEDBACK_VERIFIER_JSON_INVALID'),
            (envelope([]),'CONTENT_TYPE_INVALID','FEEDBACK_VERIFIER_JSON_INVALID'),
            (envelope(''),'CONTENT_EMPTY','FEEDBACK_VERIFIER_JSON_INVALID'),
            (envelope('   '),'CONTENT_WHITESPACE','FEEDBACK_VERIFIER_JSON_INVALID')]
        for response,subreason,category in cases:
            with self.subTest(subreason=subreason):
                b=self.boundary()
                try:
                    result,call=b.run_case(response)
                    self.assertEqual(result.status_code,502)
                    self.assertEqual(call.await_count,2)
                    self.assertIsNone(b.fixture.fixture.row['score'])
                    trace=b.fixture.traces[-1]
                    self.assertEqual(trace['category'],category)
                    calls=meta.project(trace['speaking_provider_calls'])
                    self.assertEqual(len(calls),2)
                    self.assertEqual(calls[-1]['envelope_subreason'],subreason)
                    self.assertNotIn('PRIVATE',json.dumps(trace))
                    self.assertFalse(trace['persistence_reached'])
                finally:b.doCleanups()

    def test_finish_reason_and_usage_are_safe_typed_metadata(self):
        for finish,expected in (('stop','stop'),('length','length'),('content_filter','content_filter'),
                                ('tool_calls','tool_calls'),('PRIVATE','OTHER'),(None,None),([],None)):
            with self.subTest(finish_type=type(finish).__name__):
                response=envelope('{}',finish=finish)
                response.usage=NS(prompt_tokens=100,completion_tokens=60,total_tokens=160,
                                  completion_tokens_details=NS(reasoning_tokens=20))
                row=meta.observation(response)
                self.assertEqual(row['finish_reason'],expected)
                self.assertEqual(row['usage']['input_tokens'],{'state':'VALID','value':100})
                self.assertEqual(row['usage']['reasoning_tokens'],{'state':'VALID','value':20})
                self.assertNotIn('PRIVATE',json.dumps(row))
        for value,state in ((meta.MISSING,'ABSENT'),(None,'NULL'),(0,'ZERO'),(True,'INVALID'),(-1,'INVALID'),('PRIVATE','INVALID')):
            self.assertEqual(meta.number(value)['state'],state)

    def test_transport_failure_is_distinct_from_returned_invalid_envelope(self):
        b=self.boundary();result,call=b.run_case(RuntimeError('PRIVATE_TRANSPORT'))
        self.assertEqual(result.status_code,502)
        row=meta.project(b.fixture.traces[-1]['speaking_provider_calls'])[-1]
        self.assertTrue(row['transport_failed']);self.assertFalse(row['returned'])
        self.assertEqual(row['envelope_subreason'],'NOT_RETURNED')
        self.assertEqual(call.await_count,2)
        self.assertNotIn('PRIVATE',json.dumps(row))

    def test_trace_correlates_request_session_timestamps_and_call_budgets(self):
        b=self.boundary();result,call=b.run_case(reply(fixtures.decision('feedback')))
        self.assertEqual(result.status_code,200)
        trace=b.fixture.traces[-1]
        self.assertEqual(trace['session_id'],str(b.fixture.fixture.row['id']))
        self.assertTrue(trace['request_id'])
        self.assertLessEqual(datetime.fromisoformat(trace['timestamp_utc']),datetime.fromisoformat(trace['completed_at_utc']))
        calls=meta.project(trace['speaking_provider_calls'])
        self.assertEqual([r['role'] for r in calls],['evaluation','feedback_verifier'])
        self.assertEqual([r['configured_max_output_tokens'] for r in calls],[4000,1600])
        self.assertTrue(all(r['returned'] for r in calls))
        self.assertTrue(all(r['envelope_subreason']=='NO_REJECTION_OBSERVED' for r in calls))
        self.assertEqual(call.await_count,2)

    def test_pending_retry_keeps_authoritative_transcript_and_completed_recovery_is_free(self):
        b=self.boundary();row=b.fixture.fixture.row
        before_text=row['writing_text'];before_stt=copy.deepcopy(row['answers'][speaking_state.KEY])
        with patch('app.routes.transcribe.transcribe_audio',new_callable=AsyncMock,side_effect=AssertionError('NO_STT')) as stt:
            failed,first=b.run_case(envelope('{}',finish='length'))
            self.assertEqual(failed.status_code,502);self.assertIsNone(row['score'])
            self.assertEqual(row['writing_text'],before_text)
            self.assertEqual(row['answers'][speaking_state.KEY],before_stt)
            success,second=b.run_case(reply(fixtures.decision('feedback')))
            self.assertEqual(success.status_code,200)
            self.assertEqual(first.await_count,2);self.assertEqual(second.await_count,2)
            completed=copy.deepcopy(row)
            duplicate=b.fixture.run_evaluation()
            self.assertEqual(duplicate.status_code,200)
            self.assertEqual(second.await_count,2)
            self.assertEqual(row,completed)
            self.assertEqual(row['writing_text'],before_text)
            self.assertEqual(row['answers'][speaking_state.KEY],before_stt)
            stt.assert_not_awaited()

    def test_observation_failure_or_disabled_diagnostics_does_not_change_acceptance(self):
        b=self.boundary()
        with patch.object(meta,'observation',side_effect=RuntimeError('PRIVATE_OBSERVER')):
            result,call=b.run_case(reply(fixtures.decision('feedback')))
        self.assertEqual(result.status_code,200);self.assertEqual(call.await_count,2)
        b.doCleanups()
        b=self.boundary();result,call=b.run_case(envelope('{}',finish='length'),enabled=False)
        self.assertEqual(result.status_code,502);self.assertEqual(call.await_count,2)
        self.assertEqual(b.fixture.traces,[])

    def test_final_sink_projects_private_injection_and_bounds_metadata(self):
        raw=[{'role':'feedback_verifier','ordinal':1,'attempt':1,'configured_max_output_tokens':600,
            'envelope_subreason':'PRIVATE','finish_reason':'PRIVATE','finish_reason_state':'PRIVATE',
            'started_at_utc':'PRIVATE','body':'PRIVATE','returned':True,
            'usage':{'input_tokens':{'state':'VALID','value':'PRIVATE'}}}]*8
        from app.core import evaluation_diagnostics as diag
        messages=[]
        with patch.object(diag,'_logger',NS(info=messages.append)):
            diag._emit({'speaking_provider_calls':raw})
        safe=json.loads(messages[0])['speaking_provider_calls']
        self.assertEqual(len(safe),4)
        self.assertNotIn('PRIVATE',messages[0])
        self.assertLess(len(messages[0]),5000)

    def test_invalid_correlation_value_is_not_logged(self):
        seen=[]
        @diag.traced
        async def fake(body):return True
        import asyncio
        from app.core.config import settings
        with patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'APP_ENV','test'),patch.object(diag,'_emit',side_effect=seen.append):
            asyncio.run(fake(NS(session_id='PRIVATE_SESSION')))
        self.assertNotIn('session_id',seen[0]);self.assertNotIn('PRIVATE',json.dumps(seen))


class SDKMetadataTests(unittest.IsolatedAsyncioTestCase):
    async def test_installed_sdk_usage_is_observed_without_retaining_content(self):
        import httpx
        from openai import AsyncOpenAI
        from app.services import speaking_semantics as semantics
        def handle(request):
            return httpx.Response(200,json={'id':'synthetic','object':'chat.completion','created':0,'model':'gpt-5.5',
                'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(fixtures.decision('feedback'))}}],
                'usage':{'prompt_tokens':120,'completion_tokens':80,'total_tokens':200,'completion_tokens_details':{'reasoning_tokens':25}}})
        trace={'request_id':'11111111-1111-4111-8111-111111111111','attempt':1}
        token=diag._current.set(trace)
        try:
            async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
                async with AsyncOpenAI(api_key='offline-placeholder',base_url='https://offline.invalid/v1',http_client=http,max_retries=0) as client:
                    data=await semantics.request(client,[],tokens=600,call_kind='FEEDBACK_VERIFIER')
            self.assertEqual(data,fixtures.decision('feedback'))
            row=meta.project(trace['speaking_provider_calls'])[0]
            self.assertEqual(row['finish_reason'],'stop')
            self.assertEqual(row['usage']['total_tokens'],{'state':'VALID','value':200})
            self.assertEqual(row['usage']['reasoning_tokens'],{'state':'VALID','value':25})
            self.assertNotIn('proposed_feedback',json.dumps(trace));self.assertNotIn('transcript',json.dumps(trace))
        finally:diag._current.reset(token)
