from generation_test_support import attach_review
from collections import OrderedDict
from generation_test_support import semantic_transport
"""Critical invariants, no network/paid calls/live writes."""
import asyncio
import copy
import unittest
from contextlib import ExitStack
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.services.openai_service import generate_exercise, EvaluationResult
from app.services.exercise_design import parse_exercise
from test_phase16_security import IDENTITY, USER, OTHER, ACTIVE, SESSION, MATERIAL
from test_phase16f1_generation import output, completion, SOURCE
from test_phase16f2_review import ROWS
from generation_test_support import safe_rpc


class CompletionTests(unittest.TestCase):
    def setUp(self):
        legacy=patch('app.services.writing_task.load',return_value=None);legacy.start();self.addCleanup(legacy.stop)
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.client=TestClient(app)
        self.stack=ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('app.core.authorization.supabase_get_one',return_value=ACTIVE))
        self.row={'id':SESSION,'student_id':USER,'skill':'reading','question_count':5,'score':None}
        # A session fixture must not impersonate a canonical generation action.
        def read(table=None,filters=None,columns=None,**kwargs):
            return copy.deepcopy(self.row) if table=='practice_sessions' else None
        self.read=self.stack.enter_context(patch('app.routes.evaluate.supabase_get_one',side_effect=read))
        self.stack.enter_context(patch('app.routes.evaluate.supabase_select',return_value=ROWS))
        self.write=self.stack.enter_context(patch('app.routes.evaluate.supabase_update_one',side_effect=self.commit))
    def tearDown(self):
        app.dependency_overrides.clear(); self.client.close()
    def commit(self,**kwargs):
        self.assertIsNone(kwargs['filters']['score'])
        if self.row['score'] is not None:return None
        self.row.update(kwargs['data']);return dict(self.row)
    def post(self,answers=None,answer=None):
        from speaking_test_support import RECEIPT
        return self.client.post('/api/ai/evaluate',json={'session_id':SESSION,**({'transcription_receipt':RECEIPT} if self.row.get('skill')=='speaking' else {}),**({'answers':answers} if answers is not None else {}),**({'answer':answer} if answer is not None else {})})
    def test_zero_and_hundred_are_immutable_with_same_and_changed_replay(self):
        for selected,score in [(1,0),(0,100)]:
            self.row={'id':SESSION,'student_id':USER,'skill':'reading','question_count':5,'score':None};self.write.reset_mock()
            answers={str(i):selected for i in range(5)}
            first=self.post(answers);self.assertEqual(first.status_code,200);self.assertEqual(first.json()['score'],score)
            retry=self.post(answers);self.assertEqual(retry.json(),first.json());self.assertEqual(self.write.call_count,1)
            changed=self.post({str(i):1-selected for i in range(5)});self.assertEqual(changed.status_code,409);self.assertEqual(self.row['score'],score)
    def test_commit_acknowledgement_loss_recovers_same_without_rewrite(self):
        def lost(**kwargs):self.commit(**kwargs);raise RuntimeError('synthetic lost ack')
        self.write.side_effect=lost;answers={str(i):1 for i in range(5)}
        first=self.post(answers);self.assertEqual(first.status_code,200);self.assertEqual(first.json()['score'],0)
        self.assertEqual(self.post(answers).status_code,200);self.assertEqual(self.write.call_count,1)
    def test_competing_submission_winner_cannot_be_replaced(self):
        winning={str(i):1 for i in range(5)}
        def race(**kwargs):self.row.update(score=0,answers=winning,feedback='Authoritative winner');return None
        self.write.side_effect=race
        self.assertEqual(self.post({str(i):0 for i in range(5)}).status_code,409);self.assertEqual(self.row['score'],0)
        self.assertEqual(self.post(winning).json()['feedback'],'Authoritative winner')
    def test_productive_same_retry_no_ai_changed_rejected(self):
        for skill in ('writing','speaking'):
            self.row={'id':SESSION,'student_id':USER,'skill':skill,'score':None}
            if skill == 'speaking':
                from speaking_test_support import established
                self.row=established(self.row,'My garden is green.')
            # Productive prompt read is separate from session read.
            self.read.side_effect=lambda *a,**k: {'question_text':'Describe the garden'} if a and a[0]=='exercise_questions' else dict(self.row)
            self.write.side_effect=self.commit;self.write.reset_mock()
            answer=('My garden is green. I check the plants and water them when needed because I want them to grow well.'
                    if skill=='writing' else 'My garden is green.')
            with patch('app.routes.evaluate.evaluate_'+skill,new_callable=AsyncMock,return_value=EvaluationResult(0,'Saved',[],[],{},None)) as ai, patch('app.routes.evaluate.load_speaking_source',return_value=None):
                first=self.post(answer='  '+answer+'  ');self.assertEqual(first.status_code,200,first.text)
                self.assertEqual(self.post(answer=answer).json(),first.json())
                self.assertEqual(self.post(answer='Different submitted text').status_code,409)
                self.assertEqual(ai.await_count,1);self.assertEqual(self.write.call_count,1)


class GenerationTests(unittest.TestCase):
    def test_generation_has_explicit_sdk_call_budget(self):
        create=AsyncMock(return_value=completion(output()))
        create=semantic_transport(create)
        with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))) as factory:
            asyncio.run(generate_exercise(SOURCE,'B1','reading'))
        factory.assert_called_once_with(max_retries=0,timeout=45.0)

    def run_generation(self,candidates,skill='reading',recent=None,source=SOURCE,level='B1'):
        create=AsyncMock(side_effect=[completion(x) for x in candidates])
        create=semantic_transport(create)
        if skill == 'listening':
            from generation_test_support import listening_transport
            create = listening_transport(create)
        with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))),patch('app.services.speaking_generation.verify',new_callable=AsyncMock,return_value=True):
            result=asyncio.run(generate_exercise(source,level,skill,recent or [],[]))
        return result,create
    def test_four_skills_heavy_history_old_reproducer_now_returns_valid(self):
        for skill in ('reading','listening','writing','speaking'):
            candidate=output(skill) if skill in ('reading','listening') else {'instruction':'Respond','question':'Explain the visit to the garden','source_quote':SOURCE}
            if skill=='speaking':candidate['expected_response_context']='A visit to the garden and its details.';candidate.pop('source_quote');candidate['evidence_id']='E1';candidate.update(task_mode='CONTEXT_EXPLANATION',context_requirement='CONTEXT_GROUNDED',context_evidence_ids=['E1'])
            texts=[q['question'] for q in candidate['questions']] if 'questions' in candidate else [candidate['question']]
            for practices in (0,5,20,50):
                result,call=self.run_generation([candidate]*3,skill,(texts*practices)[:40])
                self.assertEqual(len(result.questions),5 if skill in ('reading','listening') else 0)
                self.assertEqual(call.await_count,(2 if skill in ('reading','listening') else 1) if not practices else (2 if skill=='speaking' else 3))
    def test_partial_valid_pool_retained_and_only_missing_type_topped_up(self):
        partial=output();partial['questions'][4]['correct_index']=9
        topup=output();topup['questions']=[{**topup['questions'][4],'question_index':0}]
        result,call=self.run_generation([partial,topup]);self.assertEqual(len(result.questions),5);self.assertEqual(call.await_count,3)
        self.assertIn('top_up_only',call.call_args_list[1].kwargs['messages'][-1]['content'])
        self.assertIn('inference',call.call_args_list[1].kwargs['messages'][-1]['content'])
    def test_ten_candidate_pool_prefers_fresh_angles_and_removes_bad_members(self):
        pool=output();pool['questions']+=copy.deepcopy(pool['questions'])
        variants=['Which item accompanies Maya on her trip?', 'What overall event is described in this passage?', 'Which expression means the opposite of noisy?', 'How does rainfall benefit the plants?', 'What can be concluded about her preferred visiting time?']
        for i,q in enumerate(pool['questions'][5:]):q['question_index']=5+i;q['question']=variants[i]
        result,call=self.run_generation([pool]*3,recent=[q['question'] for q in output()['questions']])
        self.assertEqual(len(result.questions),5);self.assertLessEqual(call.await_count,3)
        self.assertTrue(any(q.question in variants for q in result.questions))
    def test_insufficient_hard_valid_content_never_salvaged_for_history(self):
        bad=output();bad['questions'][0]['evidence']['source_quote']='Invented fact'
        with self.assertRaises(ValueError):self.run_generation([bad]*3,recent=['Old prompt']*40)
    def test_recent_repetition_is_avoided_when_valid_alternative_arrives(self):
        old={'instruction':'Respond','question':'Describe a visit to the garden','source_quote':SOURCE}
        new={**old,'question':'Explain why rain helps plants grow'}
        result,call=self.run_generation([old,new],'writing',[old['question']]);self.assertEqual(result.question,new['question']);self.assertEqual(call.await_count,2)

    def test_short_and_moderate_sources_all_levels_remain_valid_with_history(self):
        for material in (SOURCE,SOURCE+' Additional context: gardens need regular care. '*25):
            for level in ('A2','B1','B2'):
                candidate=output(level=level)
                result,call=self.run_generation([candidate]*3,recent=[q['question'] for q in candidate['questions']]*8,source=material,level=level)
                self.assertEqual(len(result.questions),5);self.assertEqual(call.await_count,3)

    def test_hard_duplicate_questions_still_forbidden_with_heavy_history(self):
        duplicate=output();duplicate['questions'][4]['question']=duplicate['questions'][0]['question']
        with self.assertRaises(ValueError):self.run_generation([duplicate]*3,recent=['Any historical question']*40)


class GenerationRouteTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user]=lambda:IDENTITY;self.client=TestClient(app)
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('app.routes.ai.require_material_access'))
        self.stack.enter_context(patch('app.routes.ai.supabase_get_one',side_effect=lambda *a,**k: {'id':MATERIAL,'file_url':'private.pdf'} if (a and a[0]=='materials') or k.get('table')=='materials' else {**ACTIVE,'cefr_level':'B1'}))
        self.stack.enter_context(patch('app.routes.ai.load_recent_context',return_value=([],[])))
        self.stack.enter_context(patch('app.routes.ai.load_recent_passages',return_value=[]))
        self.stack.enter_context(patch('app.services.reading_variety._snapshots',new_callable=OrderedDict))
        self.pdf=self.stack.enter_context(patch('app.routes.ai.extract_from_private_storage',return_value=NS(text=SOURCE)))
        self.ai=self.stack.enter_context(patch('app.routes.ai.generate_exercise',new_callable=AsyncMock,return_value=attach_review(parse_exercise(output(),'reading','B1',SOURCE,'standard'))))
        self.rpc=self.stack.enter_context(patch('app.routes.ai.generation_rpc',side_effect=safe_rpc))
        self.body={'action_id':SESSION,'material_id':MATERIAL,'level':'C2','skill':'reading'}
    def tearDown(self):app.dependency_overrides.clear();self.client.close()
    def test_recover_before_pdf_ai_and_no_key_in_response(self):
        first=self.client.post('/api/ai/exercise',json=self.body);self.assertEqual(first.status_code,200)
        self.rpc.side_effect=None;self.rpc.return_value=first.json();self.ai.reset_mock();self.pdf.reset_mock()
        second=self.client.post('/api/ai/exercise',json=self.body);self.assertEqual(second.json(),first.json());self.ai.assert_not_called();self.pdf.assert_not_called()
        self.assertNotIn('correct_index',second.text);self.assertEqual(second.json()['level'],'B1')
    def test_ambiguous_commit_then_recover_without_another_generation(self):
        saved=None
        def transport(name,params):
            nonlocal saved
            if name=='recover_generated_practice':return saved
            saved=safe_rpc(name,params);raise RuntimeError('ack lost after transaction commit')
        self.rpc.side_effect=transport
        self.assertEqual(self.client.post('/api/ai/exercise',json=self.body).status_code,502)
        second=self.client.post('/api/ai/exercise',json=self.body);self.assertEqual(second.status_code,200);self.assertEqual(self.ai.await_count,1)
    def test_missing_action_fails_before_ai_and_rpc(self):
        del self.body['action_id'];self.assertEqual(self.client.post('/api/ai/exercise',json=self.body).status_code,422);self.rpc.assert_not_called();self.ai.assert_not_called()
    def test_action_collision_error_is_not_recovered_from_client_state(self):
        from fastapi import HTTPException
        self.rpc.side_effect=HTTPException(403,'Action unavailable')
        self.assertEqual(self.client.post('/api/ai/exercise',json=self.body).status_code,403);self.ai.assert_not_called()
