"""Saved Speaking review reads; invented fixtures, no live DB or providers."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from test_phase16_security import USER,OTHER,SESSION,MATERIAL,IDENTITY,ACTIVE
from speaking_test_support import established
from test_speaking_s3 import feedback,TRANSCRIPT,TASK
from app.services.learning_review import REVIEW_KEY,parse_corrective_feedback


class SavedReviewTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.addCleanup(app.dependency_overrides.clear)
        self.client=TestClient(app);self.addCleanup(self.client.close)
        self.row=established({'id':SESSION,'student_id':USER,'skill':'speaking','score':85,
            'feedback':'Exact saved feedback.','strengths':['Exact strength.'],'improvements':['Exact focus.'],
            'score_breakdown':dict(zip(('content','grammar','vocabulary','organization'),(90,85,85,80))),
            'cefr_level_at_session':'B1','created_at':'2026-10-13T12:00:00Z','material_id':MATERIAL,'duration_seconds':37},TRANSCRIPT)
        self.row['answers'][REVIEW_KEY]=parse_corrective_feedback(feedback(),TRANSCRIPT,True,semantic_speaking=True)
        self.reads=[]
    def read(self,table,filters,*args,**kwargs):
        self.reads.append((table,filters,args))
        if table=='practice_sessions':return copy.deepcopy(self.row)
        if table=='exercise_questions':return {'question_text':TASK['question'],'correct_index':3,'review_metadata':{'PRIVATE':'secret'}}
        if table=='materials':return {'title':'Plant Growth','file_url':'PRIVATE_LOCATOR'}
        if table=='practice_generation_actions':return None
        raise AssertionError('Unexpected private query: '+table)
    def request(self,profile=ACTIVE):
        with (patch('app.core.authorization.supabase_get_one',return_value=profile),patch('app.routes.evaluate.supabase_get_one',side_effect=self.read),
            patch('app.services.openai_service._get_client') as provider,patch('app.routes.evaluate.supabase_update_one') as write):
            result=self.client.get('/api/ai/review/'+SESSION)
        provider.assert_not_called();write.assert_not_called()
        return result
    def test_modern_exact_prompt_transcript_saved_scores_and_no_private_fields(self):
        result=self.request();self.assertEqual(result.status_code,200,result.text)
        data=result.json();context=data['speaking_context']
        self.assertEqual(context['prompt'],TASK['question']);self.assertEqual(context['transcript'],TRANSCRIPT)
        self.assertEqual(context['transcript_origin'],'server');self.assertEqual(context['material_title'],'Plant Growth')
        self.assertEqual(context['practice_seconds'],37);self.assertEqual(data['score'],85)
        for private in ['correct_index','review_metadata','PRIVATE','receipt','sha256','expected_response_context','safe_response']:
            self.assertNotIn(private,result.text)
        self.assertEqual([t for t,_,_ in self.reads],['practice_sessions','exercise_questions','materials','practice_generation_actions'])
        self.assertEqual(self.reads[1][2],('question_text',))
    def test_zero_score_and_saved_review_recovery_no_write(self):
        self.row['score']=0;self.row['score_breakdown']={c:0 for c in self.row['score_breakdown']}
        self.row['answers'][REVIEW_KEY]=parse_corrective_feedback(feedback((0,0,0,0)),TRANSCRIPT,True,semantic_speaking=True)
        a=self.request();b=self.request();self.assertEqual(a.json(),b.json());self.assertEqual(a.json()['score'],0)
    def test_legacy_without_receipt_does_not_certify_stt(self):
        self.row['answers']={};self.assertEqual(self.request().json()['speaking_context']['transcript_origin'],'legacy')
    def test_bad_receipt_does_not_block_legacy_result(self):
        self.row['answers']['_ulex_speaking_stt_v1']['text_sha256']='wrong'
        result=self.request();self.assertEqual(result.status_code,200);self.assertEqual(result.json()['speaking_context']['transcript_origin'],'legacy')
    def test_missing_transcript_and_optional_context_are_null(self):
        self.row.update(writing_text=None,material_id=None,cefr_level_at_session=None,duration_seconds=None,created_at=None)
        context=self.request().json()['speaking_context']
        self.assertIsNone(context['transcript']);self.assertEqual(context['transcript_origin'],'unavailable');self.assertIsNone(context['practice_seconds'])
    def test_malformed_review_keeps_basic_result(self):
        for review in [{'version':999},'bad',{'version':1,'criteria_reviews':[]}]:
            self.row['answers'][REVIEW_KEY]=review;result=self.request()
            self.assertEqual(result.status_code,200);self.assertIsNone(result.json()['review']);self.assertEqual(result.json()['feedback'],'Exact saved feedback.')
    def test_saved_review_unknown_metadata_is_not_returned(self):
        self.row['answers'][REVIEW_KEY]['source_quote']='PRIVATE SOURCE'
        self.row['answers'][REVIEW_KEY]['criteria_reviews'][0]['reason_code']='PRIVATE REASON'
        result=self.request();self.assertEqual(result.status_code,200)
        self.assertNotIn('PRIVATE',result.text);self.assertNotIn('source_quote',result.text);self.assertNotIn('reason_code',result.text)
    def test_pending_is_not_zero_and_reads_no_question(self):
        self.row['score']=None;result=self.request();self.assertEqual(result.status_code,409)
        self.assertEqual([t for t,_,_ in self.reads],['practice_sessions'])
    def test_wrong_owner_and_nonstudent_denied_before_context(self):
        self.row['student_id']=OTHER;self.assertEqual(self.request().status_code,403)
        self.assertEqual([t for t,_,_ in self.reads],['practice_sessions'])
        self.row['student_id']=USER
        for profile in [{**ACTIVE,'role':'teacher'},{**ACTIVE,'role':'admin'},{**ACTIVE,'status':'Inactive'}]:
            self.reads=[];self.assertEqual(self.request(profile).status_code,403);self.assertEqual(self.reads,[])
    def test_missing_session_and_anonymous(self):
        self.row=None;self.assertEqual(self.request().status_code,404)
        app.dependency_overrides.clear()
        with patch('app.routes.evaluate.supabase_get_one') as read:
            self.assertEqual(self.client.get('/api/ai/review/'+SESSION).status_code,401)
        read.assert_not_called()
    def test_optional_query_failures_preserve_basic_result(self):
        from app.services.speaking_saved_review import context
        def read(*args,**kwargs):raise RuntimeError('PRIVATE DB URL')
        result=context(self.row,read)
        self.assertIsNone(result['prompt']);self.assertIsNone(result['material_title']);self.assertEqual(result['transcript'],TRANSCRIPT)
    def test_bounds_reject_invalid_duration_and_enormous_optional_text(self):
        from app.services.speaking_saved_review import context
        for seconds in [-1,True,100000]:
            row={**self.row,'duration_seconds':seconds,'writing_text':'x'*10001}
            result=context(row,lambda *a,**k: {'question_text':'x'*3001,'title':'x'*501})
            self.assertIsNone(result['practice_seconds']);self.assertIsNone(result['transcript']);self.assertIsNone(result['prompt']);self.assertIsNone(result['material_title'])


class PreservationTests(unittest.TestCase):
    def test_s1_s2_s3_all_non_review_backend_and_migrations_frozen(self):
        from speaking_s4_test_support import ROOT,FILES
        baseline=json.loads((ROOT/'docs/speaking-s4-baseline.json').read_text(encoding='utf-8-sig'))
        for name,digest in baseline['files'].items():
            from speaking_s5_diagnostics_test_support import before_s5
            if name.replace('\\','/') not in FILES:self.assertEqual(hashlib.sha256(before_s5(name.replace('\\','/'),(ROOT/name).read_bytes())).hexdigest().upper(),digest,name)
    def test_only_get_review_context_changes_shared_backend_route(self):
        from speaking_s4_test_support import ROOT,original
        name='backend/app/routes/evaluate.py'
        # Evaluation observability has an independent current-scope preservation test.
        import subprocess
        current=subprocess.check_output(['git','show','258e73b:'+name],cwd=ROOT).decode('utf-8')
        current=current.replace(',writing_text,cefr_level_at_session,material_id,created_at,duration_seconds','')
        current=current.replace("        if row['skill'] == 'speaking':\n            from app.services.speaking_saved_review import context, public_review\n            result['speaking_context'] = context(row,read=supabase_get_one)\n            review = public_review(review)\n",'')
        self.assertEqual(ast.dump(ast.parse(current),include_attributes=False),ast.dump(ast.parse(original(name).decode()),include_attributes=False))

if __name__=='__main__':unittest.main()
