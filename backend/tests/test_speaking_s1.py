"""Offline Speaking authority, receipt races, claims and score tests."""
import asyncio
from contextlib import ExitStack
import copy
import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.services import speaking_state as speaking
from app.services.openai_service import evaluate_speaking, evaluate_writing
from app.services.learning_review import parse_corrective_feedback, CRITERIA, REVIEW_KEY
from test_phase16_security import USER, OTHER, SESSION, IDENTITY, ACTIVE, MATERIAL
from test_phase16f2_review import feedback, ANSWER
from speaking_test_support import established, RECEIPT, REQUEST
from evaluation_singleflight_test_support import EvaluationRpcFixture


class AuthorityTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.clear); self.addCleanup(self.client.close)
        self.stack = ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('app.routes.evaluate.load_speaking_source',return_value=None))
        self.profile = dict(ACTIVE)
        self.stack.enter_context(patch('app.core.authorization.supabase_get_one', side_effect=lambda *a, **k: self.profile))
        self.row = {'id': SESSION, 'student_id': USER, 'material_id': MATERIAL, 'skill': 'speaking', 'score': None,
                    'cefr_level_at_session': 'B1', 'writing_text': None, 'answers': None}
        self.stack.enter_context(patch('app.routes.transcribe.supabase_get_one', side_effect=self.read))
        self.stack.enter_context(patch('app.routes.evaluate.supabase_get_one', side_effect=self.read))
        self.stt = self.stack.enter_context(patch('app.routes.transcribe.transcribe_audio', new_callable=AsyncMock, return_value=ANSWER))
        self.stack.enter_context(patch('app.routes.transcribe.supabase_update_one', side_effect=self.commit))
        self.stack.enter_context(patch('app.routes.evaluate.supabase_update_one', side_effect=self.commit))
        self.stack.enter_context(patch('app.services.evaluation_singleflight.rpc', side_effect=EvaluationRpcFixture()))
        from app.services.openai_service import EvaluationResult
        self.eval = self.stack.enter_context(patch('app.routes.evaluate.evaluate_speaking', new_callable=AsyncMock,
            return_value=EvaluationResult(70, 'Safe feedback', [], [], {c:70 for c in CRITERIA}, parse_corrective_feedback(feedback(),ANSWER,True))))

    def read(self, table, filters, *a, **k):
        if table in ('materials','practice_generation_actions'): return None
        if table == 'exercise_questions': return {'question_text': 'Describe your studies.'}
        return copy.deepcopy(self.row) if filters.get('id') == SESSION else None

    def commit(self, *, filters, data, **kwargs):
        prior = speaking.state(self.row)
        if self.row['score'] is not None or filters.get(speaking.FILTER) != (prior['receipt'] if prior else None): return None
        self.assertEqual(filters['student_id'],USER)
        self.row.update(copy.deepcopy(data))
        return copy.deepcopy(self.row)

    def transcribe(self, request=REQUEST, receipt=None, body=b'invented-audio', session=SESSION):
        data={'session_id':session,'request_id':request}
        if receipt: data['expected_receipt']=receipt
        return self.client.post('/api/ai/transcribe',data=data,files={'audio':('r.webm',body,'audio/webm')})

    def evaluate(self, receipt=None, **extra):
        return self.client.post('/api/ai/evaluate',json={'session_id':SESSION,
            **({'transcription_receipt':receipt} if receipt else {}),**extra})

    def test_owned_transcription_persists_pending_then_receipt_evaluation(self):
        result=self.transcribe(); self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.row['writing_text'],ANSWER); self.assertIsNone(self.row['score'])
        receipt=result.json()['receipt']; self.assertEqual(result.json()['version'],1)
        result=self.evaluate(receipt); self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.eval.await_args.kwargs['transcript'],ANSWER)
        self.assertEqual(self.row['score'],70)
        self.assertIn(speaking.KEY,self.row['answers']); self.assertIn(REVIEW_KEY,self.row['answers'])

    def test_typed_text_without_stt_denied(self):
        self.assertEqual(self.evaluate(answer='An expert invented answer.').status_code,409)
        self.eval.assert_not_called()

    def test_conflicting_browser_text_never_evaluated(self):
        receipt=self.transcribe().json()['receipt']
        self.assertEqual(self.evaluate(receipt,answer='Forged perfect language.').status_code,409)
        self.eval.assert_not_called()
        self.assertEqual(self.evaluate(receipt,answer=ANSWER).status_code,200)

    def test_client_metadata_cannot_replace_receipt_transcript_or_duration(self):
        receipt=self.transcribe().json()['receipt']
        result=self.evaluate(receipt,answers={speaking.KEY:{'receipt':'forged'},'transcript':'forged','recording_duration_seconds':999},duration_seconds=999)
        self.assertEqual(result.status_code,200)
        self.assertEqual(speaking.state(self.row)['receipt'],receipt)
        self.assertNotIn('transcript',self.row['answers']); self.assertNotIn('duration_seconds',self.row)

    def test_cross_session_receipt_not_reusable(self):
        receipt=self.transcribe().json()['receipt']
        pending_b={'id':OTHER,'student_id':USER,'skill':'speaking','score':None,'answers':None,'writing_text':None}
        with patch('app.routes.evaluate.supabase_get_one',return_value=pending_b):
            result=self.client.post('/api/ai/evaluate',json={'session_id':OTHER,'transcription_receipt':receipt,'answer':ANSWER})
        self.assertEqual(result.status_code,409)
        self.row=established(self.row,ANSWER)
        self.assertEqual(self.evaluate(receipt).status_code,409)
        self.eval.assert_not_called()

    def test_cross_owner_transcribe_recover_and_evaluate_denied(self):
        self.row['student_id']=OTHER
        self.assertEqual(self.transcribe().status_code,403)
        self.assertEqual(self.client.get(f'/api/ai/transcribe/session/{SESSION}').status_code,403)
        self.assertEqual(self.evaluate(RECEIPT).status_code,403)
        self.stt.assert_not_called(); self.eval.assert_not_called()

    def test_teacher_admin_and_inactive_denied_before_provider(self):
        for role,status in [('teacher','Active'),('admin','Active'),('student','Inactive')]:
            self.profile.update(role=role,status=status)
            self.assertEqual(self.transcribe().status_code,403)
            self.assertEqual(self.evaluate(RECEIPT).status_code,403)
        self.stt.assert_not_called(); self.eval.assert_not_called()

    def test_wrong_skill_cannot_transcribe_or_recover(self):
        for skill in ['reading','listening','writing']:
            self.row['skill']=skill
            self.assertEqual(self.transcribe().status_code,400)
            self.assertEqual(self.client.get(f'/api/ai/transcribe/session/{SESSION}').status_code,400)
            with patch('app.routes.evaluate.supabase_select',return_value=[]):
                self.assertIn(self.evaluate(RECEIPT).status_code,[400,404])
        self.stt.assert_not_called()
        self.eval.assert_not_called()

    def test_corrupt_metadata_does_not_become_authoritative(self):
        self.row=established(self.row,ANSWER)
        self.row['writing_text']='Client text does not match server hash.'
        self.assertEqual(self.evaluate(RECEIPT).status_code,409)
        self.assertEqual(self.transcribe(receipt=RECEIPT).status_code,409)
        self.eval.assert_not_called(); self.stt.assert_not_called()

    def test_missing_invalid_and_absent_sessions(self):
        self.assertEqual(self.client.post('/api/ai/transcribe',files={'audio':('r.webm',b'x','audio/webm')}).status_code,422)
        self.assertEqual(self.transcribe(session='invalid').status_code,400)
        self.assertEqual(self.transcribe(session=OTHER).status_code,404)
        self.stt.assert_not_called()

    def test_recovery_does_not_need_browser_transcript(self):
        receipt=self.transcribe().json()['receipt']
        recovered=self.client.get(f'/api/ai/transcribe/session/{SESSION}')
        self.assertEqual(recovered.json()['transcript'],ANSWER)
        self.assertEqual(recovered.json()['receipt'],receipt)
        self.assertEqual(self.evaluate(receipt).status_code,200)

    def test_retranscription_only_through_authorized_endpoint_and_new_receipt(self):
        first=self.transcribe().json()
        self.stt.return_value='I study at home every evening.'
        new=self.transcribe(request=RECEIPT,receipt=first['receipt'])
        self.assertEqual(new.status_code,200,new.text)
        self.assertEqual(new.json()['version'],2)
        self.assertNotEqual(new.json()['receipt'],first['receipt'])
        self.assertEqual(self.evaluate(first['receipt']).status_code,409)

    def test_stale_request_rejected_without_stt(self):
        self.transcribe(); self.stt.reset_mock()
        self.assertEqual(self.transcribe(request=RECEIPT).status_code,409)
        self.stt.assert_not_called()

    def test_same_request_same_audio_recovers_without_new_stt(self):
        first=self.transcribe().json(); self.stt.reset_mock()
        self.assertEqual(self.transcribe().json(),first); self.stt.assert_not_called()
        self.assertEqual(self.transcribe(body=b'different-audio').status_code,409)

    def test_lost_transcription_ack_recovers_committed_receipt(self):
        def lost(**kwargs): self.commit(**kwargs); raise RuntimeError('invented-private-error')
        with patch('app.routes.transcribe.supabase_update_one',side_effect=lost): result=self.transcribe()
        self.assertEqual(result.status_code,200,result.text)
        self.assertNotIn('invented-private-error',result.text)

    def test_failed_transcription_persistence_not_success(self):
        with patch('app.routes.transcribe.supabase_update_one',return_value=None): result=self.transcribe()
        self.assertEqual(result.status_code,502)
        self.assertIsNone(self.row['writing_text'])

    def test_stale_stt_response_cannot_overwrite_newer_receipt(self):
        def competing(**kwargs):
            self.row=established(self.row,'Newer authoritative transcript.'); return None
        with patch('app.routes.transcribe.supabase_update_one',side_effect=competing): result=self.transcribe()
        self.assertEqual(result.status_code,409)
        self.assertEqual(self.row['writing_text'],'Newer authoritative transcript.')

    def test_completed_transcript_immutable_and_identical_eval_recovers(self):
        receipt=self.transcribe().json()['receipt']
        self.assertEqual(self.evaluate(receipt).status_code,200)
        self.eval.reset_mock(); self.stt.reset_mock()
        self.assertEqual(self.transcribe(request=RECEIPT,receipt=receipt).status_code,409)
        self.assertEqual(self.evaluate(receipt).status_code,200)
        self.assertEqual(self.evaluate(RECEIPT).status_code,409)
        self.assertEqual(self.evaluate(receipt,answer='conflicting text').status_code,409)
        self.eval.assert_not_called(); self.stt.assert_not_called()

    def test_stale_evaluation_cannot_complete_newer_transcription(self):
        receipt=self.transcribe().json()['receipt']
        def competing(**kwargs):
            self.row=established(self.row,'New transcript wins.'); return None
        with patch('app.routes.evaluate.supabase_update_one',side_effect=competing): result=self.evaluate(receipt)
        self.assertEqual(result.status_code,409)
        self.assertIsNone(self.row['score'])

    def test_lost_evaluation_ack_recovers_without_new_ai(self):
        receipt=self.transcribe().json()['receipt']
        def lost(**kwargs): self.commit(**kwargs); raise RuntimeError('private-error')
        with patch('app.routes.evaluate.supabase_update_one',side_effect=lost): result=self.evaluate(receipt)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.evaluate(receipt).status_code,200)
        self.assertEqual(self.eval.await_count,1)

    def test_bad_or_empty_stt_not_persisted(self):
        for value in ['', '(No speech detected)', 'x'*10001]:
            self.stt.return_value=value
            self.assertEqual(self.transcribe().status_code,422)
            self.assertIsNone(self.row['writing_text'])


class QualityTests(unittest.IsolatedAsyncioTestCase):
    def test_claims_rejected_and_textual_feedback_allowed(self):
        forbidden=['pronunciation','accent quality','intonation','speaking rate','pace',
                   'acoustic fluency','natural pauses','word stress','articulation','prosody',
                   'Your voice quality is good.','Your vocal confidence is good.',
                   'You sound confident.','Your delivery is smooth.']
        for claim in forbidden:
            data=feedback(); data['feedback']=claim
            with self.subTest(claim=claim),self.assertRaises(ValueError): parse_corrective_feedback(data,ANSWER,True)
        for claim in ['Your grammar is clear.','Your vocabulary is relevant.',
                      'Your organization and coherence of ideas are strong.',
                      'Your word choice and sentence structure fit the prompt.',
                      'Your content is relevant and complete.']:
            data=feedback(); data['feedback']=claim
            self.assertIsNotNone(parse_corrective_feedback(data,ANSWER,True))

    async def scores(self,scores,total=20,speaking_mode=True):
        data=feedback(); data['score']=total
        data['score_breakdown']=dict(zip(CRITERIA,scores))
        for row in data['criteria_reviews']: row['score']=data['score_breakdown'][row['criterion']]
        create=AsyncMock(return_value=NS(choices=[NS(message=NS(content=json.dumps(data)))]))
        with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))), patch('app.services.speaking_feedback.verify',new_callable=AsyncMock,return_value=True):
            result=await (evaluate_speaking if speaking_mode else evaluate_writing)('Prompt',ANSWER,'B1')
        return result,create

    async def test_equal_weights_ignore_provider_total(self):
        for total in [20,100]:
            result,create=await self.scores([80,70,60,90],total)
            self.assertEqual(result.score,75); self.assertEqual(create.await_count,1)

    async def test_score_boundaries_half_up_and_writing_unchanged(self):
        for scores,want in [([0]*4,0),([100]*4,100),([0,0,0,1],0),([0,0,0,2],1),([0,0,0,3],1)]:
            result,_=await self.scores(scores); self.assertEqual(result.score,want)
        result,_=await self.scores([80,70,60,90],20,False); self.assertEqual(result.score,20)

    async def test_invalid_criterion_no_increased_budget(self):
        for scores in [[80,70,60,101],[80,70,60,-1],[80,70,60,True],[80,70,60,1.5]]:
            with self.assertRaises(ValueError): await self.scores(scores)

    async def test_bounded_lock_serializes_and_releases_on_exception(self):
        order=[]
        async def run(i):
            async with speaking.session_lock(SESSION):
                order.append(('start',i)); await asyncio.sleep(.001); order.append(('end',i))
        await asyncio.gather(run(1),run(2))
        self.assertEqual(order,[('start',1),('end',1),('start',2),('end',2)])
        self.assertFalse(speaking._locks)

    async def test_acoustic_feedback_repaired_with_only_one_retry(self):
        bad=feedback(); bad['feedback']='You sound confident.'
        create=AsyncMock(side_effect=[NS(choices=[NS(message=NS(content=json.dumps(data)))]) for data in [bad,feedback()]])
        with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))), patch('app.services.speaking_feedback.verify',new_callable=AsyncMock,return_value=True):
            result=await evaluate_speaking('Prompt',ANSWER,'B1')
        self.assertEqual(create.await_count,2); self.assertEqual(result.score,70)

    async def test_duplicate_evaluation_is_busy_then_recovers_without_second_ai(self):
        from fastapi import HTTPException
        from app.routes.evaluate import _evaluate_session, EvaluateRequest
        from app.services.openai_service import EvaluationResult
        row=established({'id':SESSION,'student_id':USER,'material_id':MATERIAL,'skill':'speaking',
                         'score':None,'cefr_level_at_session':'B1'},ANSWER)
        started, release = asyncio.Event(), asyncio.Event()
        async def ai(**kwargs):
            started.set()
            await release.wait()
            return EvaluationResult(70,'Safe feedback',[],[],{c:70 for c in CRITERIA},parse_corrective_feedback(feedback(),ANSWER,True))
        create=AsyncMock(side_effect=ai)
        def read(table,*args,**kwargs): return {'question_text':'Prompt'} if table=='exercise_questions' else copy.deepcopy(row)
        def commit(**kwargs): row.update(kwargs['data']); return copy.deepcopy(row)
        def submit():
            return _evaluate_session(EvaluateRequest(session_id=SESSION,transcription_receipt=RECEIPT),IDENTITY)
        with (
            patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),
            patch('app.routes.evaluate.supabase_get_one',side_effect=read),
            patch('app.routes.evaluate.supabase_update_one',side_effect=commit) as write,
            patch('app.routes.evaluate.evaluate_speaking',create),
            patch('app.routes.evaluate.load_speaking_source',return_value=None),
            patch('app.services.evaluation_singleflight.rpc',side_effect=EvaluationRpcFixture()),
        ):
            first=asyncio.create_task(submit())
            try:
                await asyncio.wait_for(started.wait(),2)
                with self.assertRaises(HTTPException) as busy:
                    await submit()
                self.assertEqual(busy.exception.status_code,409)
                self.assertEqual(busy.exception.detail['code'],'evaluation_in_progress')
                self.assertEqual(busy.exception.headers['Retry-After'],'5')
                write.assert_not_called()
            finally:
                release.set()
                a=await first
            b=await submit()
        self.assertEqual(a.score,b.score)
        self.assertEqual(create.await_count,1)
        write.assert_called_once()
        self.assertFalse(speaking._locks)

    def test_claim_loopholes_rejected_in_strengths_and_criterion_fields(self):
        for field in ['strengths','improvements','what_was_good','explanation','practice_tip']:
            data=feedback()
            if field in ['strengths','improvements']: data[field]=['You sound confident.']
            else: data['criteria_reviews'][0][field]='Your voice quality is good.'
            with self.assertRaises(ValueError): parse_corrective_feedback(data,ANSWER,True)

    def test_missing_duplicate_criterion_rejected(self):
        for mode in ['missing','duplicate']:
            data=feedback()
            if mode=='missing': data['criteria_reviews'].pop()
            else: data['criteria_reviews'][0]['criterion']='grammar'
            with self.assertRaises(ValueError): parse_corrective_feedback(data,ANSWER,True)


class PreservationTests(unittest.TestCase):
    def test_s1_freezes_all_unrelated_production_files(self):
        import hashlib
        from pathlib import Path
        from speaking_test_support import S1_FILES
        root=Path(__file__).resolve().parents[2]
        before=json.loads((root/'docs/speaking-s1-baseline.json').read_text(encoding='utf-8-sig'))
        for name,digest in before['files'].items():
            if name not in S1_FILES and '/tests/' not in name:
                from speaking_s2_test_support import before_s2
                self.assertEqual(hashlib.sha256(before_s2(name,(root/name).read_bytes())).hexdigest().upper(),digest,name)

    def test_shared_reading_listening_writing_functions_and_ui_unchanged(self):
        import ast, subprocess
        from pathlib import Path
        root=Path(__file__).resolve().parents[2]
        baseline=json.loads((root/'docs/speaking-s1-baseline.json').read_text(encoding='utf-8-sig'))
        def original(name): return subprocess.check_output(['git','cat-file','blob',baseline['head']+':'+name],cwd=root).decode('utf-8')
        name='backend/app/services/openai_service.py'
        old={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(original(name)).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        from speaking_s3_test_support import before_s3
        new={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(before_s3(name,(root/name).read_bytes()).decode('utf-8')).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        for name in old:
            if name not in {'evaluate_speaking','transcribe_audio'}: self.assertEqual(old[name],new[name],name)
        from speaking_s2_test_support import before_s2
        name='frontend/src/pages/student/Exercise.tsx'; old=original(name).replace('\r\n','\n'); new=before_s2(name,(root/name).read_bytes()).decode('utf-8').replace('\r\n','\n')
        self.assertEqual(old[old.index('  // ── READING'):],new[new.index('  // ── READING'):])
        self.assertEqual(old[old.index('  // ── LISTENING'):old.index('  // ── SPEAKING')],new[new.index('  // ── LISTENING'):new.index('  // ── SPEAKING')])
        from generalization_remediation_test_support import before_remediation
        name='backend/app/routes/evaluate.py'; old=original(name); new=before_remediation(name,(root/name).read_bytes()).decode().replace('\r\n','\n')
        begin="    elif skill in ('reading', 'listening'):"; end='    review = (objective_review'
        self.assertEqual(old[old.index(begin):old.index(end)],new[new.index(begin):new.index(end)])

    def test_receipt_cas_serialization_never_puts_transcript_in_query(self):
        from unittest.mock import MagicMock
        from app.services.supabase_service import supabase_update_one
        client=MagicMock(); client.__enter__.return_value=client
        client.patch.return_value=NS(status_code=200,content=b'fixture',json=lambda:[{'id':SESSION}])
        with patch('app.services.supabase_service._validate_config'),patch('app.services.supabase_service._headers',return_value={}),patch('app.services.supabase_service._rest_url',return_value='https://offline.invalid/rest/v1/practice_sessions'),patch('app.services.supabase_service.httpx.Client',return_value=client):
            supabase_update_one('practice_sessions',{'id':SESSION,'score':None,speaking.FILTER:RECEIPT},{'writing_text':ANSWER})
        params=client.patch.call_args.kwargs['params']
        self.assertEqual(params[speaking.FILTER],'eq.'+RECEIPT)
        self.assertEqual(params['score'],'is.null'); self.assertNotIn(ANSWER,str(params))

if __name__=='__main__': unittest.main()
