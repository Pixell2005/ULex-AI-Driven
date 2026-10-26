from outbound_test_support import without_outbound
"""Invented learner language; strict parsing, bounded repair and route CAS."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from app.core import evaluation_diagnostics as diag
from app.services import speaking_feedback as feedback
from speaking_test_support import established
import test_speaking_s3 as fixtures
import test_speaking_evaluation_422 as route_fixtures

ROOT=Path(__file__).resolve().parents[2]
LEARNER='I waters my plants every morning. They grow near my window.'
MODEL='I water my plants every morning. They grow near my window.'

def good(*,issue=False):
    data=fixtures.feedback(scores=(80,65,75,80))
    data.update(feedback='You describe a clear daily routine. Check subject and verb agreement.',
        strengths=['You give a daily action and a place.'],improvements=['Use the base verb after I.'],improved_version=MODEL)
    for row in data['criteria_reviews']:
        row.update(what_was_good='Your ideas are understandable.',explanation='Keep developing relevant details.',practice_tip='Add one related detail next time.')
    if issue:
        data['criteria_reviews'][1].update(issue='The verb does not agree with I.',
            evidence_from_student_answer='I waters my plants every morning.',correction='I water my plants every morning.',
            explanation='Use the base form water after I in the present simple.',
            improved_example='I water my plants every morning.',practice_tip='Practice present-simple sentences with I and a base verb.')
    return data

def bad():
    data=good(issue=True)
    # Adequate Content has no issue: this general example belongs at the top
    # level, while the genuine Grammar issue remains independently grounded.
    data['criteria_reviews'][0].update(correction=MODEL,improved_example=MODEL)
    return data

class ParserTests(unittest.TestCase):
    def test_null_issue_correction_or_criterion_example_is_still_rejected(self):
        for field in ['correction','improved_example','both']:
            data=good();row=data['criteria_reviews'][1]
            if field in ['correction','both']:row['correction']=MODEL
            if field in ['improved_example','both']:row['improved_example']=MODEL
            with self.assertRaisesRegex(ValueError,'Do not invent corrections for a criterion without an issue'):
                feedback.parse(data,LEARNER)
            token=diag._current.set({'stages':[]})
            try:
                try:feedback.parse(data,LEARNER)
                except ValueError as error:diag.failure(error,'FEEDBACK_PARSE')
                self.assertEqual(diag._current.get()['category'],'FEEDBACK_CORRECTION_WITHOUT_ISSUE')
            finally:diag._current.reset(token)

    def test_no_issue_requires_nulls_not_empty_false_or_list(self):
        valid=good();self.assertIsNotNone(feedback.parse(valid,MODEL))
        for value in ['',False,[],{}]:
            data=good();data['criteria_reviews'][0]['issue']=value
            with self.assertRaises(ValueError):feedback.parse(data,LEARNER)
        # A positive exact quotation is allowed without manufacturing an error.
        valid['criteria_reviews'][0]['evidence_from_student_answer']='They grow near my window.'
        self.assertIsNotNone(feedback.parse(valid,MODEL))

    def test_mixed_real_grammar_issue_and_positive_criteria_are_valid(self):
        review=feedback.parse(good(issue=True),LEARNER)
        self.assertIsNotNone(review['criteria_reviews'][1]['issue'])
        for index in [0,2,3]:
            self.assertIsNone(review['criteria_reviews'][index]['issue'])
            self.assertIsNone(review['criteria_reviews'][index]['correction'])
            self.assertIsNone(review['criteria_reviews'][index]['improved_example'])
        self.assertEqual(review['improved_version'],MODEL)

    def test_ungrounded_issue_or_invented_fragment_still_rejected(self):
        for key,value in [('evidence_from_student_answer','An invented quotation.'),('correction',None),('improved_example',None)]:
            data=good(issue=True);data['criteria_reviews'][1][key]=value
            with self.assertRaises(ValueError):feedback.parse(data,LEARNER)

    def test_acoustic_claims_still_rejected(self):
        for value in ['Your pronunciation is excellent.','Your pitch is appropriate.','Your speaking rate is steady.']:
            data=good(issue=True);data['feedback']=value
            with self.assertRaises(ValueError):feedback.parse(data,LEARNER)

class RouteTests(unittest.TestCase):
    def setUp(self):
        self.fixture=route_fixtures.EvaluationTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.fixture.row=established(self.fixture.fixture.row,LEARNER)
        self.fixture.snapshot.update(task='Describe how you care for your plants.',instruction='Give two related details.')
        self.persist=self.fixture.fixture.stack.enter_context(patch('app.routes.evaluate.supabase_update_one',side_effect=self.fixture.fixture.commit))

    def run_case(self,outputs,*,enabled=True,broken_sink=False):
        client,calls=fixtures.client(outputs)
        with patch('app.services.openai_service._get_client',return_value=client),patch('app.core.evaluation_diagnostics.settings.GENERATION_DIAGNOSTICS',enabled):
            if broken_sink:
                with patch('app.core.evaluation_diagnostics._emit',side_effect=RuntimeError('PRIVATE_SINK_SENTINEL')):
                    result=self.fixture.run_evaluation()
            else:result=self.fixture.run_evaluation()
        return result,calls

    def test_first_contradiction_second_valid_reaches_verifier_and_persists_once(self):
        result,calls=self.run_case([bad(),good(issue=True),fixtures.decision('feedback')])
        self.assertEqual(result.status_code,200,result.text);self.assertEqual(result.json()['score'],75)
        self.assertEqual(calls.await_count,3);self.assertEqual(self.persist.call_count,1)
        trace=self.fixture.traces[-1]
        self.assertEqual(trace['attempts'][0]['category'],'FEEDBACK_CORRECTION_WITHOUT_ISSUE')
        self.assertFalse(trace['attempts'][0]['feedback_parsed'])
        self.assertTrue(trace['attempts'][1]['feedback_parsed']);self.assertTrue(trace['attempts'][1]['semantic_accepted'])
        self.assertTrue(trace['persistence_succeeded'])
        self.assertEqual(self.fixture.run_evaluation().status_code,200);self.assertEqual(self.persist.call_count,1)

    def test_both_contradictions_422_two_calls_no_verifier_or_persistence(self):
        result,calls=self.run_case([bad(),bad()])
        self.assertEqual(result.status_code,422);self.assertEqual(calls.await_count,2);self.persist.assert_not_called()
        self.assertIsNone(self.fixture.fixture.row['score'])
        trace=self.fixture.traces[-1]
        self.assertEqual([a['category'] for a in trace['attempts']],['FEEDBACK_CORRECTION_WITHOUT_ISSUE']*2)
        self.assertNotIn('FEEDBACK_VERIFY',trace['stages']);self.assertFalse(trace['persistence_reached'])

    def test_fixed_repair_contains_no_rejected_body_or_exception(self):
        malformed=bad();malformed['criteria_reviews'][0]['what_was_good']='REJECTED_PROVIDER_SENTINEL'
        result,calls=self.run_case([malformed,good(issue=True),fixtures.decision('feedback')])
        self.assertEqual(result.status_code,200)
        repair=calls.await_args_list[1].kwargs['messages'][-1]['content']
        self.assertIn('CORRECTION_REQUIRES_ISSUE',repair)
        self.assertIn('BOTH correction=null and improved_example=null',repair)
        self.assertNotIn('REJECTED_PROVIDER_SENTINEL',repair);self.assertNotIn(LEARNER,repair)
        self.assertNotIn('Do not invent corrections for a criterion without an issue.',repair)

    def test_valid_first_attempt_with_null_context_uses_unchanged_learner_input(self):
        result,calls=self.run_case([good(issue=True),fixtures.decision('feedback')])
        self.assertEqual(result.status_code,200);self.assertEqual(calls.await_count,2)
        payload=json.loads(calls.await_args_list[0].kwargs['messages'][1]['content'])
        self.assertEqual(payload['transcript'],LEARNER);self.assertNotEqual(payload['transcript'],MODEL)
        self.assertIsNone(payload['trusted_source']['student_visible_context'])
        self.assertEqual(self.fixture.fixture.row['writing_text'],LEARNER)
        self.assertEqual(calls.await_args_list[0].kwargs['response_format'],__import__('app.services.speaking_semantics',fromlist=['evaluation_response_format']).evaluation_response_format())

    def test_provider_contract_requires_nulls_and_distinguishes_model_example(self):
        result,calls=self.run_case([good(issue=True),fixtures.decision('feedback')]);self.assertEqual(result.status_code,200)
        system=calls.await_args_list[0].kwargs['messages'][0]['content']
        self.assertIn('correction MUST be null AND improved_example MUST be null',system)
        self.assertIn('separate CEFR-appropriate MODEL EXAMPLE',system)
        self.assertIn('Do not invent an issue',system)

    def test_semantic_rejection_still_prevents_persistence_with_no_third_attempt(self):
        verdict=fixtures.decision('feedback','no_invented_error','INVENTED_ERROR')
        result,calls=self.run_case([good(issue=True),verdict]*2)
        self.assertEqual(result.status_code,422);self.assertEqual(calls.await_count,4)
        self.persist.assert_not_called();self.assertIsNone(self.fixture.fixture.row['score'])
        self.assertEqual(len(self.fixture.traces[-1]['attempts']),2)

    def test_browser_cannot_replace_authoritative_transcript(self):
        result=self.fixture.run_evaluation(answer=MODEL)
        self.assertEqual(result.status_code,409);self.fixture.calls.assert_not_called();self.persist.assert_not_called()

    def test_repair_is_independent_of_disabled_diagnostics(self):
        result,calls=self.run_case([bad(),good(issue=True),fixtures.decision('feedback')],enabled=False)
        self.assertEqual(result.status_code,200);self.assertEqual(calls.await_count,3)
        self.assertIn('CORRECTION_REQUIRES_ISSUE',calls.await_args_list[1].kwargs['messages'][-1]['content'])
        self.assertEqual(self.fixture.traces,[])

    def test_failed_sink_cannot_change_repair_or_result(self):
        result,calls=self.run_case([bad(),good(issue=True),fixtures.decision('feedback')],broken_sink=True)
        self.assertEqual(result.status_code,200);self.assertEqual(calls.await_count,3)

    def test_attempt_metadata_is_bounded_and_contains_no_private_text(self):
        result,_=self.run_case([bad(),good(issue=True),fixtures.decision('feedback')]);self.assertEqual(result.status_code,200)
        trace=self.fixture.traces[-1]
        for text in [LEARNER,MODEL,self.fixture.snapshot['task'],self.fixture.snapshot['quote']]:
            self.assertNotIn(text,json.dumps(trace))
        token=diag._current.set({'stages':[]})
        try:
            for value in [False,'PRIVATE',99,1,2,1,2]:diag.observe(attempt=value,issue='PRIVATE',correction='PRIVATE')
            self.assertEqual(len(diag._current.get()['attempts']),2);self.assertNotIn('PRIVATE',json.dumps(diag._current.get()))
        finally:diag._current.reset(token)

class PreservationTests(unittest.TestCase):
    def test_only_feedback_contract_and_evaluation_metadata_changed(self):
        allowed={'backend/app/routes/ai.py','backend/app/routes/evaluate.py','backend/app/routes/speaking_pending.py','backend/app/routes/transcribe.py','backend/app/services/speaking_state.py','frontend/src/lib/speaking-pending.ts','frontend/src/pages/student/Exercise.tsx','frontend/src/pages/student/GeneratePractice.tsx','backend/app/main.py','backend/app/services/learning_review.py','backend/app/services/speaking_semantics.py','backend/app/services/speaking_feedback.py','backend/app/core/evaluation_diagnostics.py'}
        # Current task's source edits are authorized; other paths remain frozen.
        allowed.update({'backend/app/services/speaking_generation.py','backend/app/services/speaking_source.py',
            'frontend/src/components/layout/AppShell.tsx'})
        before=json.loads((ROOT/'docs/speaking-feedback-contract-baseline.json').read_text())
        for name,digest in before.items():
            if name not in allowed:self.assertEqual(hashlib.sha256(without_outbound(name,(ROOT/name).read_bytes())).hexdigest(),digest,name)
