"""Synthetic JWT/DB/Storage only; no mutation, provider, or live network."""
import copy
import hashlib
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user, AuthenticatedUser
from app.services import speaking_pilot as service, speaking_source as source, speaking_pdf as native
from speaking_native_test_support import CANDIDATE, PDF
from app.routes.ai import ExerciseResponse

OWNER='10000000-0000-4000-8000-000000000001'
MATERIAL='20000000-0000-4000-8000-000000000002'
CLASS='30000000-0000-4000-8000-000000000003'
CHAPTER='40000000-0000-4000-8000-000000000004'
ACTION='50000000-0000-4000-8000-000000000005'
OTHER='60000000-0000-4000-8000-000000000006'
SESSION='70000000-0000-4000-8000-000000000007'
CHALLENGE='a'*64
BASE='/api/ai/speaking/pilot/'


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.profile={'id':OWNER,'role':'student','status':'Active','cefr_level':'B1'}
        self.material={'id':MATERIAL,'class_id':CLASS,'chapter_id':CHAPTER,'added_by':OTHER,
            'deletion_state':'active','file_url':'synthetic.pdf'}
        self.cls={'id':CLASS};self.chapter={'id':CHAPTER};self.enrolled=True
        self.latest={'student_id':OWNER,'material_id':MATERIAL,'skill':'speaking','score':None,
            'lifecycle':{'version':1,'state':'ABANDONED','replacement_action':ACTION}}
        self.pending=[];self.actions=[];self.records=[];self.questions=[];self.reads=[]
        self.patches=[]
        def add(target,**kwargs):
            item=patch(target,**kwargs);value=item.start();self.patches.append(item);return value
        add('app.core.authorization.supabase_get_one',side_effect=self.one)
        add('app.services.speaking_pilot.supabase_get_one',side_effect=self.one)
        add('app.services.speaking_pilot.supabase_select',side_effect=self.select)
        self.storage=add('app.services.speaking_pdf.fetch',return_value=PDF)
        self.provider=add('app.services.openai_service._get_client',side_effect=AssertionError('PROVIDER_FORBIDDEN'))
        self.mutations=[add('app.services.supabase_service.'+name,side_effect=AssertionError('WRITE_FORBIDDEN'))
            for name in ('supabase_insert','supabase_update_one','supabase_delete','supabase_upload_object','supabase_delete_object')]
        app.dependency_overrides[get_current_user]=lambda:AuthenticatedUser(OWNER,None)
        self.client=TestClient(app)

    def tearDown(self):
        self.client.close();app.dependency_overrides.clear()
        self.provider.assert_not_called()
        for item in self.mutations:item.assert_not_called()
        for item in reversed(self.patches):item.stop()

    def one(self,table,filters,columns='*'):
        self.reads.append((table,copy.deepcopy(filters)))
        rows={'profiles':self.profile,'materials':self.material,'classes':self.cls,'chapters':self.chapter}
        if table=='class_students':
            return {'class_id':CLASS} if self.enrolled and filters=={'class_id':CLASS,'student_id':OWNER} else None
        row=rows.get(table)
        return copy.deepcopy(row) if row else None

    def select(self,table,params):
        self.reads.append((table,copy.deepcopy(params)))
        if table=='practice_sessions':
            if 'id' in params:return copy.deepcopy(self.records)
            if params.get('select')=='id':return copy.deepcopy(self.pending)
            return [copy.deepcopy(self.latest)] if self.latest else []
        if table=='practice_generation_actions':return copy.deepcopy(self.actions)
        if table=='exercise_questions':return copy.deepcopy(self.questions)
        raise AssertionError('UNEXPECTED_TABLE')

    def get(self,action=ACTION,challenge=CHALLENGE,kind='preflight'):
        path=BASE+kind+'/'+MATERIAL+('/'+action if kind=='outcome' else '')
        params={'challenge':challenge}
        if kind=='preflight' and action is not None:params['action_id']=action
        return self.client.get(path,params=params)

    def generated(self):
        snapshot=native.candidate(copy.deepcopy(CANDIDATE),PDF,'B1',
            {'owner_id':OWNER,'material_id':MATERIAL,'action_id':ACTION})
        raw={'success':True,'session_id':SESSION,'material_id':MATERIAL,'level':'B1','skill':'speaking',
            'instruction':source.encode(snapshot),'question':snapshot['task'],'options':None,
            'passage':None,'script':None}
        self.actions=[{'action_id':ACTION,'owner_id':OWNER,'material_id':MATERIAL,'session_id':SESSION,
            'skill':'speaking','cefr_level':'B1','safe_response':raw}]
        self.records=[{'id':SESSION,'student_id':OWNER,'material_id':MATERIAL,'skill':'speaking',
            'cefr_level_at_session':'B1','score':None,'question_count':None,'writing_text':None,'answers':None}]
        self.questions=[{'session_id':SESSION,'question_index':0,'question_text':snapshot['task']}]
        return snapshot

    def test_authorized_current_student_returns_minimal_fresh_binding(self):
        response=self.get();self.assertEqual(response.status_code,200,response.text)
        value=response.json();self.assertEqual(value['kind'],'ELIGIBLE')
        self.assertEqual(value['binding'],{'owner':OWNER,'classroom':CLASS,'chapter':CHAPTER,
            'material':MATERIAL,'level':'B1','action':ACTION,
            'pdf_bytes_sha256':hashlib.sha256(PDF).hexdigest(),'pdf_byte_count':len(PDF)})
        self.assertEqual(value['challenge'],CHALLENGE)
        self.assertEqual(value['expires_at']-value['issued_at'],30)
        self.assertEqual(response.headers['cache-control'],'no-store')
        self.assertNotIn('file_url',response.text);self.assertNotIn('synthetic.pdf',response.text)
        self.assertEqual(self.storage.call_count,1)
        self.assertEqual(sum(t=='practice_generation_actions' for t,_ in self.reads),2)

    def test_discovery_uses_server_canonical_action_not_client_identity(self):
        self.assertEqual(self.get(action=None).json()['binding']['action'],ACTION)
        self.assertEqual(self.get(action=OTHER).status_code,409)

    def test_missing_and_invalid_jwt_rejected_before_any_data_access(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.get().status_code,401);self.assertEqual(self.reads,[])
        async def invalid(_transport,request):return httpx.Response(401,json={'message':'PRIVATE_SENTINEL'})
        with patch('httpx.AsyncHTTPTransport.handle_async_request',new=invalid):
            response=self.client.get(BASE+'preflight/'+MATERIAL,params={'challenge':CHALLENGE},
                headers={'Authorization':'Bearer synthetic-invalid'})
        self.assertEqual(response.status_code,401);self.assertEqual(self.reads,[])
        self.storage.assert_not_called();self.assertNotIn('PRIVATE_SENTINEL',response.text)

    def test_foreign_student_role_inactive_and_level_reject_before_storage(self):
        for key,value in [('id',OTHER),('role','teacher'),('role','admin'),('status','Inactive'),('cefr_level','C1')]:
            prior=self.profile[key];self.profile[key]=value
            with self.subTest(key=key,value=value):self.assertEqual(self.get().status_code,403)
            self.profile[key]=prior
        self.storage.assert_not_called()

    def test_enrollment_class_chapter_material_are_authoritative(self):
        for target,key,value in [(self.material,'id',OTHER),(self.material,'class_id',OTHER),
                (self.material,'chapter_id',OTHER),(self.material,'deletion_state','pending_delete'),
                (self.cls,'id',OTHER),(self.chapter,'id',OTHER)]:
            previous=target[key];target[key]=value
            with self.subTest(key=key):self.assertGreaterEqual(self.get().status_code,400)
            target[key]=previous
        self.enrolled=False;self.assertEqual(self.get().status_code,403)
        self.storage.assert_not_called()

    def test_action_mismatch_used_foreign_and_abandoned_action_never_recovered(self):
        self.assertEqual(self.get(OTHER).status_code,409)
        for row in [{'action_id':ACTION},{'action_id':ACTION,'owner_id':OTHER,'state':'ABANDONED'}]:
            self.actions=[row];self.assertEqual(self.get().status_code,409)
        self.storage.assert_not_called()

    def test_conflicting_pending_completed_stale_and_malformed_lifecycle(self):
        self.pending=[{'id':SESSION}];self.assertEqual(self.get().status_code,409);self.pending=[]
        for key,value in [('score',0),('student_id',OTHER),('material_id',OTHER),('skill','writing'),
                ('lifecycle',None),('lifecycle',{'version':True,'state':'ABANDONED','replacement_action':ACTION}),
                ('lifecycle',{'version':1,'state':'STOPPED','replacement_action':ACTION})]:
            previous=self.latest[key];self.latest[key]=value
            with self.subTest(key=key):self.assertEqual(self.get().status_code,409)
            self.latest[key]=previous
        self.latest=None;self.assertEqual(self.get().status_code,409);self.storage.assert_not_called()

    def test_invalid_and_foreign_storage_locators_reject_before_download(self):
        for value in ['../secret.pdf','https://other.invalid/materials/x.pdf',
                f'{OTHER}/{OWNER}/{ACTION}.pdf',f'{CLASS}/{OWNER}/{ACTION}.pdf',None]:
            self.material['file_url']=value
            with self.subTest(locator_type=type(value).__name__):self.assertGreaterEqual(self.get().status_code,400)
        self.storage.assert_not_called()

    def test_authorized_structured_locator_preserved_exactly(self):
        path=f'{CLASS}/{OTHER}/{ACTION}.pdf';self.material['file_url']=path
        self.assertEqual(self.get().status_code,200);self.storage.assert_called_once_with(path)

    def test_eligibility_rechecked_after_pdf_no_stale_proof_issued(self):
        def changed(_path):self.pending=[{'id':SESSION}];return PDF
        self.storage.side_effect=changed
        self.assertEqual(self.get().status_code,409)

    def test_backend_failures_are_sanitized_no_raw_exception_or_partial_proof(self):
        with patch.object(service,'supabase_select',side_effect=RuntimeError('PRIVATE_SENTINEL')):
            response=self.get()
        self.assertEqual(response.status_code,502);self.assertNotIn('PRIVATE_SENTINEL',response.text)
        self.storage.assert_not_called()
        self.storage.side_effect=RuntimeError('PRIVATE_SENTINEL')
        response=self.get();self.assertEqual(response.status_code,502);self.assertNotIn('PRIVATE_SENTINEL',response.text)

    def test_challenge_uuid_and_post_reject_without_side_effects(self):
        self.assertEqual(self.get(challenge='invalid').status_code,422)
        self.assertEqual(self.get(action='invalid').status_code,422)
        self.assertEqual(self.client.post(BASE+'preflight/'+MATERIAL).status_code,405)
        self.assertEqual(self.reads,[]);self.storage.assert_not_called()

    def test_current_native_v3_and_null_question_count_outcome(self):
        self.generated();before=copy.deepcopy((self.actions,self.records,self.questions))
        response=self.get(kind='outcome');self.assertEqual(response.status_code,200,response.text)
        value=response.json();self.assertEqual(value['kind'],'GENERATED')
        self.assertIsNone(value['persistence']['session']['question_count'])
        self.assertEqual((self.actions,self.records,self.questions),before)
        self.assertNotIn('file_url',response.text)
        # Independent existing guard parser can still validate the exact proof.
        self.assertEqual(value['persistence']['questions'],self.questions)

    def test_outcome_foreign_completed_abandoned_and_bad_count_rejected(self):
        self.generated()
        for key,value in [('student_id',OTHER),('material_id',OTHER),('score',83),
                ('question_count',True),('question_count',2),('answers',{'_ulex_speaking_lifecycle_v1':{'state':'ABANDONED'}})]:
            prior=self.records[0][key];self.records[0][key]=value
            with self.subTest(key=key):self.assertGreaterEqual(self.get(kind='outcome').status_code,400)
            self.records[0][key]=prior
        self.actions[0]['owner_id']=OTHER
        self.assertEqual(self.get(kind='outcome').status_code,403)

    def test_outcome_bad_question_source_or_absent_action(self):
        response=self.get(kind='outcome');self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['kind'],'NOT_OBSERVED');self.storage.assert_not_called()
        self.generated();self.questions.append(copy.deepcopy(self.questions[0]))
        self.assertEqual(self.get(kind='outcome').status_code,409);self.questions.pop()
        self.storage.return_value=PDF+b' changed';self.assertEqual(self.get(kind='outcome').status_code,409)

    def test_outcome_authorizes_session_before_question_and_storage_reads(self):
        self.generated();self.records[0]['student_id']=OTHER
        self.assertEqual(self.get(kind='outcome').status_code,409)
        self.assertFalse(any(table=='exercise_questions' for table,_ in self.reads))
        self.storage.assert_not_called()
        params=next(params for table,params in self.reads if table=='practice_generation_actions')
        self.assertEqual(params['owner_id'],'eq.'+OWNER)
        self.assertEqual(params['material_id'],'eq.'+MATERIAL)
        self.assertEqual(params['skill'],'eq.speaking')

