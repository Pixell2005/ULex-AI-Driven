from outbound_test_support import without_outbound
"""Synthetic route-to-provider evidence; no network or private capture used."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from app.core import evaluation_diagnostics as diag
from app.services import speaking_source as source
from app.services.speaking_task import grading_source
from app.services.speaking_state import KEY
import test_speaking_s1 as authority
import test_speaking_s3 as fixtures
from speaking_test_support import established, RECEIPT

ROOT=Path(__file__).resolve().parents[2]

class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.fixture=authority.AuthorityTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.row=established(self.fixture.row,fixtures.TRANSCRIPT)
        self.snapshot=source.prepare(fixtures.TASK,fixtures.SOURCE,'B1')
        self.snapshot.update(version=2,task_mode='PERSONAL_DESCRIPTION',context_requirement='SELF_CONTAINED',public_context=None)
        self.original_read=self.fixture.read
        self.fixture.stack.enter_context(patch('app.routes.evaluate.supabase_get_one',side_effect=self.read))
        self.fixture.stack.enter_context(patch('app.routes.evaluate.load_speaking_source',side_effect=lambda *a:source.load(*a)))
        self.fixture.stack.enter_context(patch('app.services.speaking_source.supabase_select',side_effect=self.actions))
        # Undo the fixture's route evaluation mock to exercise the real wrapper.
        from app.services.openai_service import evaluate_speaking
        self.fixture.stack.enter_context(patch('app.routes.evaluate.evaluate_speaking',side_effect=evaluate_speaking))
        self.client,self.calls=fixtures.client([fixtures.feedback(),fixtures.decision('feedback')])
        self.fixture.stack.enter_context(patch('app.services.openai_service._get_client',return_value=self.client))
        self.traces=[]
        self.fixture.stack.enter_context(patch('app.core.evaluation_diagnostics._emit',side_effect=lambda x:self.traces.append(copy.deepcopy(x))))
        self.fixture.stack.enter_context(patch('app.core.evaluation_diagnostics.settings.GENERATION_DIAGNOSTICS',True))
        self.fixture.stack.enter_context(patch('app.core.evaluation_diagnostics.settings.APP_ENV','test'))

    def read(self,table,*args,**kwargs):
        if table=='exercise_questions':return {'question_text':self.snapshot['task']}
        return self.original_read(table,*args,**kwargs)

    def actions(self,*args):
        row=self.fixture.row
        return [{'owner_id':row['student_id'],'session_id':row['id'],'skill':'speaking','cefr_level':'B1',
            'safe_response':{'skill':'speaking','session_id':row['id'],'question':self.snapshot['task'],'level':'B1','instruction':source.encode(self.snapshot)}}]

    def run_evaluation(self,**kwargs):
        return self.fixture.evaluate(RECEIPT,**kwargs)

    def test_v2_self_contained_null_context_reaches_provider_and_persists(self):
        result=self.run_evaluation();self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.calls.await_count,2)
        payload=json.loads(self.calls.await_args_list[0].kwargs['messages'][1]['content'])
        self.assertEqual(payload['trusted_source'],grading_source(self.snapshot))
        self.assertIsNone(payload['trusted_source']['student_visible_context'])
        self.assertEqual(payload['transcript'],fixtures.TRANSCRIPT)
        self.assertNotIn('quote',payload['trusted_source']);self.assertNotIn('expected_response_context',payload['trusted_source'])
        self.assertTrue(self.traces[-1]['persistence_succeeded'])
        self.assertEqual(self.run_evaluation().status_code,200);self.assertEqual(self.calls.await_count,2)

    def test_v2_grounded_uses_exact_public_context(self):
        self.snapshot.update(task_mode='CONTEXT_EXPLANATION',context_requirement='CONTEXT_GROUNDED',public_context=fixtures.SOURCE)
        self.assertEqual(self.run_evaluation().status_code,200)
        payload=json.loads(self.calls.await_args_list[0].kwargs['messages'][1]['content'])
        self.assertEqual(payload['trusted_source']['student_visible_context'],fixtures.SOURCE)

    def test_v1_remains_compatible(self):
        for key in ['task_mode','context_requirement','public_context']:self.snapshot.pop(key)
        self.snapshot['version']=1
        self.assertEqual(self.run_evaluation().status_code,200);self.assertEqual(self.calls.await_count,2)

    def test_receipt_missing_invalid_and_corrupt_hash_reject_before_provider(self):
        for receipt in [None,'invalid']:
            self.assertEqual(self.fixture.evaluate(receipt).status_code,409)
        self.fixture.row['answers'][KEY]['text_sha256']='invalid'
        self.assertEqual(self.run_evaluation().status_code,409);self.calls.assert_not_called()

    def test_conflicting_browser_text_never_replaces_server(self):
        self.assertEqual(self.run_evaluation(answer='Forged fluent response.').status_code,409)
        self.calls.assert_not_called()
        self.assertEqual(self.run_evaluation(answer=fixtures.TRANSCRIPT).status_code,200)
        payload=json.loads(self.calls.await_args_list[0].kwargs['messages'][1]['content'])
        self.assertEqual(payload['transcript'],fixtures.TRANSCRIPT)

    def test_action_identity_mismatch_422_before_provider(self):
        rows=self.actions();rows[0]['safe_response']['question']='Different task.'
        with patch('app.services.speaking_source.supabase_select',return_value=rows):result=self.run_evaluation()
        self.assertEqual(result.status_code,422);self.calls.assert_not_called()
        self.assertEqual(self.traces[-1]['category'],'SOURCE_SNAPSHOT_INVALID')

    def test_bad_feedback_422_after_provider_is_distinct(self):
        self.client,self.calls=fixtures.client([{},{}])
        with patch('app.services.openai_service._get_client',return_value=self.client):result=self.run_evaluation()
        self.assertEqual(result.status_code,422);self.assertEqual(self.calls.await_count,2)
        self.assertEqual(self.traces[-1]['category'],'FEEDBACK_OVERALL_SCORE_INVALID')
        self.assertFalse(self.traces[-1]['persistence_reached'])

    def test_verifier_rejection_is_distinct_from_parse(self):
        self.client,self.calls=fixtures.client([fixtures.feedback(),fixtures.decision('feedback','no_invented_error','INVENTED_ERROR')]*2)
        with patch('app.services.openai_service._get_client',return_value=self.client):result=self.run_evaluation()
        self.assertEqual(result.status_code,422)
        self.assertEqual(self.traces[-1]['category'],'FEEDBACK_VERIFIER_REJECTED')

    def test_metadata_whitelist_and_broken_sink_never_changes_result(self):
        token=diag._current.set({'stages':[]})
        try:
            diag.observe(transcript='PRIVATE_SENTINEL',stage='PRIVATE_SENTINEL',category='PRIVATE_SENTINEL',provider_started=True,context_present='PRIVATE_SENTINEL')
            self.assertEqual(diag._current.get(),{'stages':[],'provider_started':True})
        finally:diag._current.reset(token)
        with patch('app.core.evaluation_diagnostics._emit',side_effect=RuntimeError('PRIVATE_SENTINEL')):
            self.assertEqual(self.run_evaluation().status_code,200)

    def test_disabled_diagnostics_preserve_provider_result(self):
        with patch('app.core.evaluation_diagnostics.settings.GENERATION_DIAGNOSTICS',False):
            self.assertEqual(self.run_evaluation().status_code,200)
        self.assertEqual(self.traces,[])

class PreservationTests(unittest.TestCase):
    def test_only_evaluation_production_scope_changes(self):
        allowed={'backend/app/routes/ai.py','backend/app/routes/evaluate.py','backend/app/routes/speaking_pending.py','backend/app/routes/transcribe.py','backend/app/services/speaking_state.py','frontend/src/lib/speaking-pending.ts','frontend/src/pages/student/Exercise.tsx','frontend/src/pages/student/GeneratePractice.tsx','backend/app/main.py','backend/app/services/learning_review.py','backend/app/services/speaking_semantics.py','backend/app/routes/evaluate.py','backend/app/services/speaking_feedback.py',
            'frontend/src/pages/student/Exercise.tsx','frontend/src/pages/student/GeneratePractice.tsx'}
        # Current task's source edits are authorized; other paths remain frozen.
        allowed.update({'backend/app/services/speaking_generation.py','backend/app/services/speaking_source.py',
            'frontend/src/components/layout/AppShell.tsx'})
        before=json.loads((ROOT/'docs/speaking-evaluation-422-baseline.json').read_text())
        for name,digest in before.items():
            if name not in allowed:self.assertEqual(hashlib.sha256(without_outbound(name,(ROOT/name).read_bytes())).hexdigest(),digest,name)
