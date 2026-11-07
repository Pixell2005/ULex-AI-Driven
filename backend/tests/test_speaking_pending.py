from outbound_test_support import without_outbound
"""Offline pending recovery: ownership, exact snapshots and zero provider cost."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from contextlib import ExitStack
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.routes import speaking_pending as pending
from app.services import speaking_source as source
from app.services.openai_service import EvaluationResult
from test_phase16_security import USER, OTHER, SESSION, ACTIVE, IDENTITY
from speaking_test_support import established, RECEIPT
from evaluation_singleflight_test_support import EvaluationRpcFixture
import test_speaking_s3 as fixtures

MATERIAL='77777777-7777-4777-8777-777777777777'
ROOT=Path(__file__).resolve().parents[2]

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.addCleanup(app.dependency_overrides.clear)
        self.client=TestClient(app);self.addCleanup(self.client.close)
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.row=established({'id':SESSION,'student_id':USER,'material_id':MATERIAL,'skill':'speaking','score':None,
            'cefr_level_at_session':'B1','created_at':'2026-10-14T00:00:00Z'},fixtures.TRANSCRIPT)
        self.rows=[self.row]
        self.snapshot=source.prepare(fixtures.TASK,fixtures.SOURCE,'B1')
        self.snapshot.update(version=2,task_mode='PERSONAL_DESCRIPTION',context_requirement='SELF_CONTAINED',public_context=None)
        self.question={'question_text':self.snapshot['task']}
        self.profile=dict(ACTIVE)
        self.stack.enter_context(patch('app.core.authorization.supabase_get_one',side_effect=lambda *a,**k:self.profile))
        self.stack.enter_context(patch('app.routes.speaking_pending.supabase_get_one',side_effect=self.read))
        self.select=self.stack.enter_context(patch('app.routes.speaking_pending.supabase_select',side_effect=self.select_rows))
        self.access=self.stack.enter_context(patch('app.routes.speaking_pending.require_material_access'))
        self.provider=self.stack.enter_context(patch('app.services.openai_service._get_client'))

    def read(self,table,filters,*a,**kw):
        if table=='materials':return {'id':MATERIAL,'class_id':OTHER,'title':'Synthetic Material'}
        if table=='exercise_questions':return self.question
        return copy.deepcopy(self.row)

    def actions(self):
        return [{'session_id':self.row['id'],'owner_id':USER,'material_id':MATERIAL,'skill':'speaking','cefr_level':'B1',
            'safe_response':{'success':True,'session_id':self.row['id'],'material_id':MATERIAL,'skill':'speaking',
                'question':self.snapshot['task'],'instruction':source.encode(self.snapshot),'level':'B1'}}]

    def select_rows(self,table,params):
        return copy.deepcopy(self.rows) if table=='practice_sessions' else self.actions()

    def get(self):return self.client.get('/api/ai/speaking/pending/'+MATERIAL)

    def resume(self, receipt=RECEIPT):
        return self.client.post('/api/ai/evaluate/speaking-resume/'+SESSION, json={'transcription_receipt': receipt})

    def test_transcribed_pending_recovered_without_provider_or_writes(self):
        with patch('app.routes.evaluate.supabase_update_one') as write:
            for _ in range(3):
                response=self.get();self.assertEqual(response.status_code,200,response.text)
                payload=response.json()['pending'];self.assertEqual(payload['session_id'],SESSION)
                self.assertEqual(payload['transcript'],fixtures.TRANSCRIPT)
                self.assertIsNone(payload['speaking_context'])
            self.provider.assert_not_called();write.assert_not_called()
        query=self.select.call_args_list[0].args[1]
        self.assertEqual(query['student_id'],'eq.'+USER);self.assertEqual(query['material_id'],'eq.'+MATERIAL)
        self.assertEqual(query['skill'],'eq.speaking');self.assertEqual(query['score'],'is.null')
        self.assertEqual(query['limit'],'20')

    def test_recovery_payload_never_exposes_private_authority(self):
        data=self.get().json()['pending']
        self.assertEqual(set(data),{'session_id','material_id','skill','level','question','instruction','speaking_context','transcript','evaluation_state'})
        for secret in [RECEIPT,self.snapshot['quote'],self.snapshot['expected_response_context'],USER]:
            self.assertNotIn(secret,json.dumps(data))

    def test_context_grounded_exact_context(self):
        self.snapshot.update(task_mode='CONTEXT_EXPLANATION',context_requirement='CONTEXT_GROUNDED',public_context=fixtures.SOURCE)
        self.assertEqual(self.get().json()['pending']['speaking_context'],{'text':fixtures.SOURCE})

    def test_version_one_supported_without_private_context(self):
        for key in ['task_mode','context_requirement','public_context']:self.snapshot.pop(key)
        self.snapshot['version']=1
        self.assertIsNone(self.get().json()['pending']['speaking_context'])

    def test_completed_including_zero_not_pending(self):
        for score in [0,75]:
            self.row['score']=score;self.assertIsNone(self.get().json()['pending'])

    def test_wrong_owner_material_skill_not_recovered(self):
        for field,value in [('student_id',OTHER),('material_id',OTHER),('skill','reading')]:
            with self.subTest(field=field):
                prior=self.row[field];self.row[field]=value
                self.assertIsNone(self.get().json()['pending']);self.row[field]=prior
        self.provider.assert_not_called()

    def test_missing_transcript_receipt_corrupt_state_not_recovered(self):
        for field,value in [('writing_text',None),('answers',None),('writing_text','corrupted text')]:
            prior=self.row[field];self.row[field]=value
            self.assertIsNone(self.get().json()['pending']);self.row[field]=prior

    def test_missing_question_action_and_invalid_snapshot_not_recovered(self):
        self.question=None;self.assertIsNone(self.get().json()['pending'])
        self.question={'question_text':self.snapshot['task']}
        for actions in [[],self.actions()*2,[{**self.actions()[0],'safe_response':{}}]]:
            with patch('app.routes.speaking_pending.supabase_select',side_effect=lambda t,p:copy.deepcopy(self.rows) if t=='practice_sessions' else actions):
                self.assertIsNone(self.get().json()['pending'])

    def test_action_material_task_cefr_mismatch_not_recovered(self):
        for key,value in [('material_id',OTHER),('cefr_level','C2'),('owner_id',OTHER),('session_id',OTHER)]:
            actions=self.actions();actions[0][key]=value
            with patch('app.routes.speaking_pending.supabase_select',side_effect=lambda t,p:copy.deepcopy(self.rows) if t=='practice_sessions' else actions):
                self.assertIsNone(self.get().json()['pending'])
        actions=self.actions();actions[0]['safe_response']['question']='A different saved question.'
        with patch('app.routes.speaking_pending.supabase_select',side_effect=lambda t,p:copy.deepcopy(self.rows) if t=='practice_sessions' else actions):
            self.assertIsNone(self.get().json()['pending'])

    def test_invalid_server_cefr_not_recovered(self):
        for level in [None,'bad']:
            self.row['cefr_level_at_session']=level;self.assertIsNone(self.get().json()['pending'])

    def test_latest_valid_transcribed_candidate_selected(self):
        older={**self.row,'created_at':'2026-10-13T00:00:00Z'}
        newer={**self.row,'id':OTHER,'created_at':'2026-10-15T00:00:00Z','writing_text':None}
        self.rows=[older,newer,self.row]
        self.assertEqual(self.get().json()['pending']['session_id'],SESSION)
        newer=established({**newer,'writing_text':None},fixtures.TRANSCRIPT)
        self.row=newer;self.rows=[older,newer]
        self.assertEqual(self.get().json()['pending']['session_id'],OTHER)

    def test_inactive_teacher_admin_anonymous_denied(self):
        for role,status in [('student','Inactive'),('teacher','Active'),('admin','Active')]:
            self.profile.update(role=role,status=status)
            self.assertEqual(self.get().status_code,403)
        self.provider.assert_not_called();self.select.assert_not_called()
        app.dependency_overrides.clear();self.assertEqual(self.get().status_code,401)

    def test_backend_failure_never_becomes_none(self):
        with patch('app.routes.speaking_pending.supabase_select',side_effect=RuntimeError('PRIVATE_SENTINEL')):
            response=self.get();self.assertEqual(response.status_code,502);self.assertNotIn('PRIVATE_SENTINEL',response.text)

    def test_full_invalid_window_fails_closed_instead_of_replacing_older_work(self):
        self.rows=[{**self.row,'writing_text':None} for _ in range(pending.LIMIT)]
        self.assertEqual(self.get().status_code,409);self.provider.assert_not_called()

    def test_material_authorization_denied_before_lookup(self):
        from fastapi import HTTPException
        self.access.side_effect=HTTPException(403,'Access denied: you are not enrolled in the class for this material.')
        self.assertEqual(self.get().status_code,403);self.select.assert_not_called();self.provider.assert_not_called()

    def test_explicit_resumed_evaluation_binds_confirmed_receipt_to_existing_route(self):
        evaluation=EvaluationResult(70,'Safe feedback',[],[],{c:70 for c in fixtures.CRITERIA},None)
        def read(table,*args,**kwargs):return self.question if table=='exercise_questions' else copy.deepcopy(self.row)
        def commit(**kwargs):self.assertEqual(kwargs['filters'][pending.stt.FILTER],RECEIPT);self.row.update(kwargs['data']);return self.row
        with patch('app.routes.evaluate.supabase_get_one',side_effect=read),patch('app.routes.evaluate.load_speaking_source',return_value=None),patch('app.routes.evaluate.evaluate_speaking',new_callable=AsyncMock,return_value=evaluation) as evaluate,patch('app.routes.evaluate.supabase_update_one',side_effect=commit),patch('app.services.evaluation_singleflight.rpc',side_effect=EvaluationRpcFixture()):
            response=self.resume()
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(evaluate.await_args.kwargs['transcript'],fixtures.TRANSCRIPT)
            self.assertEqual(self.resume().status_code,200)
            self.assertEqual(evaluate.await_count,1)

    def test_resumed_post_cross_owner_and_invalid_stt_rejected(self):
        self.row['student_id']=OTHER
        self.assertEqual(self.resume().status_code,404)
        self.row['student_id']=USER;self.row['answers']=None
        self.assertEqual(self.resume().status_code,409)
        self.provider.assert_not_called()

    def test_resumed_post_requires_receipt_and_forbids_arbitrary_transcript(self):
        path='/api/ai/evaluate/speaking-resume/'+SESSION
        with patch('app.routes.evaluate._evaluate_session', new_callable=AsyncMock) as dispatch:
            for body in (None, {}, {'transcription_receipt':'invalid'},
                         {'transcription_receipt':RECEIPT, 'transcript':'PRIVATE_FIXTURE'}):
                response=self.client.post(path,json=body)
                self.assertEqual(response.status_code,422)
                self.assertNotIn('PRIVATE_FIXTURE',response.text)
            dispatch.assert_not_awaited()
        self.provider.assert_not_called()

    def test_stale_resume_rejects_before_recovery_or_claim_even_with_identical_text(self):
        self.assertEqual(self.get().status_code,200)
        self.select.reset_mock()
        with (
            patch('app.routes.evaluate._evaluate_session',new_callable=AsyncMock) as dispatch,
            patch('app.services.evaluation_singleflight.rpc') as rpc,
            patch('app.routes.evaluate.supabase_update_one') as write,
        ):
            for replacement in (fixtures.TRANSCRIPT, 'A different synthetic transcript.'):
                with self.subTest(same_text=replacement==fixtures.TRANSCRIPT):
                    self.row['writing_text']=replacement
                    self.row['answers'][pending.stt.KEY].update(
                        receipt=MATERIAL,version=2,text_sha256=pending.stt.digest(replacement))
                    response=self.resume()
                    self.assertEqual(response.status_code,409)
                    self.assertNotIn(replacement,response.text)
                    self.assertNotIn(RECEIPT,response.text)
            dispatch.assert_not_awaited()
            rpc.assert_not_called()
            write.assert_not_called()
        self.select.assert_not_called()
        self.provider.assert_not_called()

    def test_resume_denies_inactive_student_teacher_and_admin_before_details(self):
        with patch.object(pending, 'supabase_get_one') as read:
            for role,status in (('student','Inactive'),('teacher','Active'),('admin','Active')):
                self.profile.update(role=role,status=status)
                self.assertEqual(self.resume().status_code,403)
            read.assert_not_called()
        self.provider.assert_not_called()

    def test_busy_retry_after_is_exposed_only_to_configured_cors_origins(self):
        from app.core.config import settings
        from app.services.evaluation_singleflight import busy

        path='/api/ai/evaluate/speaking-resume/'+SESSION
        origin=settings.CORS_ORIGINS[0]
        with patch('app.routes.evaluate._evaluate_session',new_callable=AsyncMock,side_effect=busy()):
            allowed=self.client.post(path,json={'transcription_receipt':RECEIPT},headers={'Origin':origin})
            denied=self.client.post(path,json={'transcription_receipt':RECEIPT},headers={'Origin':'https://untrusted.invalid'})
        self.assertEqual(allowed.status_code,409)
        self.assertEqual(allowed.headers['Retry-After'],'5')
        self.assertEqual(allowed.headers['Access-Control-Allow-Origin'],origin)
        self.assertIn('retry-after',allowed.headers['Access-Control-Expose-Headers'].lower())
        self.assertNotIn('Access-Control-Allow-Origin',denied.headers)
        self.provider.assert_not_called()

class PreservationTests(unittest.TestCase):
    def test_only_recovery_routes_and_speaking_ui_changed(self):
        # Rebase obsolete task-scope snapshots onto the approved checkpoint.
        # Full production inventory, exact deltas and mutation controls remain.
        from validator_hardening_preservation_support import assert_checkpoint_preserved
        assert_checkpoint_preserved(self)
