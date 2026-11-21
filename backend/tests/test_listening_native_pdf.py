"""Connected ASGI + real SDK MockTransport; invented PDF/audio/verdicts only."""
import base64
import copy
import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch, AsyncMock

import httpx
from openai import AsyncOpenAI
from fastapi import Request
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.config import settings
from app.services import listening_native as native
from test_writing_native_pdf import synthetic_pdf
from test_listening_audio import fixture as mp3
from generation_test_support import safe_rpc, synthetic_claim

OWNER='11111111-1111-4111-8111-111111111111'
MATERIAL='22222222-2222-4222-8222-222222222222'
SESSION='33333333-3333-4333-8333-333333333333'
ACTION='44444444-4444-4444-8444-444444444444'
OTHER='55555555-5555-4555-8555-555555555555'
SCRIPT='Plants need water and sunlight to grow. Their leaves use sunlight to make food. Roots take water from the soil. Water moves from the roots to the leaves. A plant grows because it can make its own food.'
PDF=synthetic_pdf(SCRIPT)


def candidate(level='B1'):
    return {'objective':'Understand how plants get water and food.','script':SCRIPT,
        'questions':[{'id':f'Q{i+1}','type':kind,'question':f'Which statement about plants matches idea {i+1}?',
            'options':['Leaves make food.','Plants eat stones.','Roots catch sunlight.','Leaves take water from clouds.'],
            'correct_index':0,'evidence':'Their leaves use sunlight to make food.',
            'explanation':'The script says that leaves use sunlight to make food.',
            'option_explanations':['Leaves use sunlight to make food.','The script does not say plants eat stones.',
                'Sunlight is used by leaves; roots take water.','Roots take water from soil, not leaves from clouds.']} for i,kind in enumerate(native.LEVELS[level][1])]}


def verdict():
    return {'verdict':'SUPPORTED',**{k:True for k in native.CHECKS},
        'questions':[{'id':f'Q{i+1}','supported':True,'audible_answer':True} for i in range(5)]}


class Harness:
    # Existing Joint/Hybrid assertions exercise the archived contracts. V3 has
    # its own wire and integration tests, with this override explicitly off.
    historical_authoring = True
    def __init__(self,level='B1'):
        self.level=level; self.row=None; self.rows=[]; self.action=None; self.calls=[]; self.writes=0; self.downloads=0
        self.data=candidate(level); self.decision=verdict(); self.lost_ack=False; self.fail=None; self.options=[]; self.tts_calls=[]
    def __enter__(self):
        self.stack=ExitStack(); self.overrides=dict(app.dependency_overrides)
        async def auth(request:Request): return AuthenticatedUser(request.headers.get('x-synthetic-owner',OWNER),'student@example.invalid')
        app.dependency_overrides[get_current_user]=auth
        def at(name,**kwargs): return self.stack.enter_context(patch(name,**kwargs))
        for name in ('app.routes.ai','app.routes.evaluate','app.routes.tts','app.core.authorization'):
            at(name+'.supabase_get_one',side_effect=self.read)
        for name in ('app.routes.evaluate','app.routes.tts'): at(name+'.supabase_select',side_effect=self.select)
        for name in ('app.routes.evaluate','app.routes.tts'): at(name+'.supabase_update_one',side_effect=self.update)
        at('app.routes.ai.generation_rpc',side_effect=self.rpc)
        at('app.routes.ai.load_recent_context',return_value=([],[]))
        at('app.routes.ai.extract_from_private_storage',side_effect=AssertionError('LOCAL_EXTRACTION_FORBIDDEN'))
        at('app.services.supabase_service.supabase_download_object',side_effect=self.download)
        at('app.services.openai_service._get_client',side_effect=self.client)
        if self.historical_authoring:
            self.stack.enter_context(synthetic_claim(lambda name, params: self.rpc(name, params)))
            async def archived_generation(content, level, identity, recent, scores, *, provider_reserved):
                return await native.generate(content, level, identity, recent, scores)

            at('app.services.listening_generation_v3.generate',new=archived_generation)
        self.audio=at('app.routes.tts.generate_listening_audio',new_callable=AsyncMock,return_value=mp3())
        self.browser=self.stack.enter_context(TestClient(app,raise_server_exceptions=True))
        return self
    def __exit__(self,*args): app.dependency_overrides.clear();app.dependency_overrides.update(self.overrides);self.stack.close()
    def read(self,table,filters,columns='*'):
        if table=='profiles': return {'id':filters['id'],'role':'student','status':'Active','cefr_level':self.level}
        if table=='materials': return {'id':MATERIAL,'class_id':ACTION,'title':'Synthetic plants','file_url':'private/lesson.pdf'}
        if table=='class_students': return {'student_id':OWNER,'class_id':ACTION} if filters.get('student_id')==OWNER else None
        if table=='practice_sessions': return copy.deepcopy(self.row)
        if table=='exercise_questions': return copy.deepcopy(self.rows[0]) if self.rows else None
        if table=='practice_generation_actions': return copy.deepcopy(self.action)
        raise AssertionError(table)
    def select(self,table,params):
        if table=='exercise_questions': return copy.deepcopy(self.rows)
        raise AssertionError(table)
    def download(self,bucket,path):
        assert (bucket,path)==('materials','private/lesson.pdf'); self.downloads+=1; return PDF
    def rpc(self,name,params):
        if name=='recover_generated_practice': return copy.deepcopy(self.action['safe_response']) if self.action else None
        assert not self.row and name=='persist_generated_practice'
        safe=safe_rpc(name,params)
        self.row={'id':SESSION,'student_id':OWNER,'material_id':MATERIAL,'skill':'listening','cefr_level_at_session':self.level,
            'score':None,'answers':{},'writing_text':None,'question_count':5,'feedback':None,'strengths':None,'improvements':None,'score_breakdown':None}
        self.rows=[{'question_index':i,'question_text':q['question'],'options':q['options'],'correct_index':q['correct_index'],
            'reading_passage':params['p_passage'],'review_metadata':None} for i,q in enumerate(params['p_questions'])]
        self.action={'action_id':ACTION,'owner_id':OWNER,'session_id':SESSION,'material_id':MATERIAL,'skill':'listening','cefr_level':self.level,'safe_response':safe}
        return safe
    def update(self,table,filters,data):
        assert table=='practice_sessions'
        if any(self.row.get(k)!=v for k,v in filters.items()): return None
        self.row.update(copy.deepcopy(data)); self.writes+=1
        if self.lost_ack and 'score' in data: raise RuntimeError('Synthetic acknowledgement lost')
        return copy.deepcopy(self.row)
    def client(self,**options):
        assert options['max_retries']==0; self.options.append(options)
        return AsyncOpenAI(api_key='offline-placeholder',base_url='https://offline.invalid/v1',max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(self.respond)))
    def respond(self,request):
        if request.url.path.endswith('/audio/speech'):
            self.tts_calls.append(json.loads(request.content))
            return httpx.Response(200,content=mp3(),headers={'Content-Type':'audio/mpeg'})
        self.calls.append(json.loads(request.content))
        if self.fail: return httpx.Response(400,json={'error':{'message':'Synthetic private provider error'}})
        is_generation=self.calls[-1]['text']['format']['name']=='ulex_listening_pdf_generation_v1'
        return httpx.Response(200,json={'status':'completed','output':[{'type':'message','role':'assistant',
            'content':[{'type':'output_text','text':json.dumps(self.data if is_generation else self.decision)}]}]})
    def generate(self): return self.browser.post('/api/ai/exercise',json={'material_id':MATERIAL,'action_id':ACTION,'skill':'listening','level':'C2'})
    def prepare(self,owner=OWNER): return self.browser.post('/api/ai/tts/session/'+SESSION,headers={'x-synthetic-owner':owner})
    def evaluate(self,index=0,owner=OWNER):
        # Fixture offset: zero selects the saved key; one selects a wrong option.
        # Do not assume the correct answer remains at the provider's original A.
        keys=[q['correct_index'] for q in (self.rows or self.data['questions'])]
        return self.browser.post('/api/ai/evaluate',json={'session_id':SESSION,
            'answers':{str(i):(key+index)%4 for i,key in enumerate(keys)}},headers={'x-synthetic-owner':owner})


class FlowTests(unittest.TestCase):
    def test_native_sdk_same_pdf_all_levels_and_no_private_public_fields(self):
        for level in native.LEVELS:
            with self.subTest(level=level),Harness(level) as h:
                response=h.generate(); self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(response.json()['level'],level);self.assertIsNone(response.json()['script'])
                self.assertEqual((h.downloads,len(h.calls)),(1,2))
                self.assertNotIn('correct_index',response.text);self.assertNotIn(SCRIPT,response.text);self.assertNotIn(native.PREFIX,response.text)
                for call in h.calls:
                    self.assertEqual(call['model'],'gpt-5.5');self.assertFalse(call['store']);self.assertTrue(call['text']['format']['strict'])
                    self.assertEqual(base64.b64decode(call['input'][0]['content'][0]['file_data'].split(',',1)[1]),PDF)
                    self.assertNotIn(OWNER,json.dumps(call)); self.assertNotIn('max_tokens',call)
                self.assertEqual(h.generate().status_code,200);self.assertEqual(len(h.calls),2)
    def test_audio_then_completion_saved_get_and_duplicate_lost_ack(self):
        with Harness() as h:
            self.assertEqual(h.generate().status_code,200)
            self.assertEqual(h.evaluate().status_code,422);self.assertEqual(h.writes,0)
            self.assertEqual(h.prepare().status_code,200)
            self.assertEqual(h.audio.await_args.args[0],SCRIPT)
            h.lost_ack=True
            response=h.evaluate();self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['score'],100);self.assertEqual(h.writes,2)
            saved=h.browser.get('/api/ai/review/'+SESSION)
            self.assertEqual(saved.status_code,200,saved.text)
            self.assertEqual(saved.json(),response.json())
            self.assertEqual(h.evaluate().json(),response.json());self.assertEqual(h.writes,2)
            self.assertEqual(h.evaluate(1).status_code,409);self.assertEqual(len(h.calls),2)
            self.assertEqual(response.json()['review']['transcript'],SCRIPT)
    def test_zero_score_owner_isolation_and_no_completed_overwrite(self):
        with Harness() as h:
            h.generate(); self.assertEqual(h.prepare(OTHER).status_code,403);h.audio.assert_not_awaited()
            h.prepare(); self.assertEqual(h.evaluate(owner=OTHER).status_code,403)
            result=h.evaluate(1);self.assertEqual(result.status_code,200,result.text);self.assertEqual(result.json()['score'],0)
            self.assertEqual(h.browser.get('/api/ai/review/'+SESSION,headers={'x-synthetic-owner':OTHER}).status_code,403)
            self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json()['score'],0)
            writes=h.writes;self.assertEqual(h.prepare().status_code,200);self.assertEqual(h.writes,writes)
    def test_unsupported_uncertain_missing_flag_and_bad_verdict_are_bounded(self):
        for change in ({'verdict':'UNCERTAIN'},{'audio_answerable':False},{'keys_supported':1},{'questions':[]}):
            with self.subTest(change=change),Harness() as h:
                h.decision.update(change);self.assertEqual(h.generate().status_code,422)
                self.assertIsNone(h.row);self.assertLessEqual(len(h.calls),4)
    def test_invalid_script_keys_questions_duplicate_and_hidden_evidence(self):
        for change in ('evidence','options','correct_index','id','script'):
            with self.subTest(change=change),Harness() as h:
                q=h.data['questions'][0]
                if change=='evidence':q['evidence']='Hidden PDF-only statement.'
                if change=='options':q['options'][1]=q['options'][0]
                if change=='correct_index':q['correct_index']=True
                if change=='id':q['id']='Q5'
                if change=='script':h.data['script']=''
                self.assertEqual(h.generate().status_code,422);self.assertIsNone(h.row);self.assertEqual(len(h.calls),2)
    def test_audio_failure_invalid_audio_and_stale_task_never_grade(self):
        with Harness() as h:
            h.generate();h.audio.side_effect=RuntimeError('Synthetic failure')
            self.assertEqual(h.prepare().status_code,502);self.assertEqual(h.writes,0)
            h.audio.side_effect=None;h.audio.return_value=b''
            self.assertEqual(h.prepare().status_code,422);self.assertEqual(h.writes,0)
            h.audio.return_value=mp3();h.prepare()
            h.rows[1]['options'][0]='Changed after audio preparation.'
            self.assertEqual(h.evaluate().status_code,422)
    def test_provider_error_no_retry_no_persistence(self):
        with Harness() as h:
            h.fail=True;r=h.generate();self.assertEqual(r.status_code,502);self.assertEqual(len(h.calls),1)
            self.assertNotIn('Synthetic private',r.text);self.assertIsNone(h.row)
    def test_legacy_model_override_cannot_change_roles(self):
        with patch.object(settings,'OPENAI_MODEL','other'):
            for role in native.MODELS:self.assertEqual(native.model(role),'gpt-5.5')
        for role,field in native.MODELS.items():
            with patch.object(settings,field,'other'),self.assertRaises(RuntimeError):native.model(role)
    def test_forged_receipt_canonical_action_and_stale_audio(self):
        with Harness() as h:
            h.generate();h.prepare();h.row['answers'][native.AUDIO_KEY]['task_sha256']='0'*64
            self.assertEqual(h.evaluate().status_code,422)
        with Harness() as h:
            h.generate();h.action['action_id']=OTHER
            self.assertEqual(h.prepare().status_code,422);h.audio.assert_not_awaited()
    def test_connected_real_tts_sdk_codec_receipt_and_saved_review(self):
        from app.services.listening_audio import generate_listening_audio, decode_mp3
        with Harness() as h:
            h.audio.side_effect=generate_listening_audio
            self.assertEqual(h.generate().status_code,200)
            response=h.prepare();self.assertEqual(response.status_code,200,response.text)
            self.assertTrue(decode_mp3(response.content))
            self.assertLessEqual(len(h.tts_calls),7)
            self.assertTrue(h.tts_calls)
            self.assertEqual(' '.join(p['input'] for p in h.tts_calls).split(),SCRIPT.split())
            for p in h.tts_calls:
                self.assertEqual(p['model'],'gpt-4o-mini-tts');self.assertEqual(p['response_format'],'mp3')
                self.assertIn('B1',p['instructions'])
            self.assertEqual(h.evaluate().status_code,200)
            count=len(h.tts_calls)
            self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).status_code,200)
            self.assertEqual(len(h.tts_calls),count)
    def test_bad_pdf_size_signature_and_duplicate_json_rejected(self):
        for raw in (b'not PDF',b'%PDF-'+b'x'*(20*1024*1024)):
            with self.assertRaises(ValueError):native.validate_pdf(raw)
        for raw in ('{"x":1,"x":2}','{"x":NaN}'):
            with self.assertRaises(ValueError):native.strict(raw)
    def test_native_debug_logs_hide_pdf_script_and_model_output(self):
        import logging,io
        output=io.StringIO();handler=logging.StreamHandler(output)
        logger=logging.getLogger('openai._base_client');old=logger.level;logger.addHandler(handler);logger.setLevel(logging.DEBUG)
        try:
            with Harness() as h:
                h.generate();h.prepare();h.evaluate()
        finally:logger.removeHandler(handler);logger.setLevel(old)
        logged=output.getvalue()
        self.assertNotIn(base64.b64encode(PDF).decode(),logged)
        self.assertNotIn(SCRIPT,logged);self.assertNotIn('Hidden PDF-only',logged)
    def test_completed_corruption_does_not_regrade_or_overwrite(self):
        with Harness() as h:
            h.generate();h.prepare();h.evaluate();writes=h.writes
            h.rows[0]['reading_passage']='ULEX_LISTENING_BROKEN:'
            self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).status_code,502)
            self.assertEqual(h.writes,writes);self.assertEqual(len(h.calls),2)
    def test_prepared_native_cannot_downgrade_to_legacy_or_boolean_indexes(self):
        with Harness() as h:
            h.generate();h.prepare()
            for row in h.rows:row['reading_passage']=SCRIPT
            self.assertEqual(h.prepare().status_code,422);self.assertEqual(h.evaluate().status_code,422)
        with Harness() as h:
            h.generate();h.rows[0]['question_index']=False
            self.assertEqual(h.prepare().status_code,422);h.audio.assert_not_awaited()
    def test_scoped_http_privacy_does_not_log_storage_locator_or_change_other_requests(self):
        import logging,io
        output=io.StringIO();handler=logging.StreamHandler(output)
        logger=logging.getLogger('httpx');old=logger.level;logger.addHandler(handler);logger.setLevel(logging.DEBUG)
        def download(bucket,path):
            logger.info('PRIVATE_STORAGE_LOCATOR '+path)
            return PDF
        try:
            with Harness() as h,patch('app.services.supabase_service.supabase_download_object',side_effect=download):
                self.assertEqual(h.generate().status_code,200)
            logger.info('OTHER_REQUEST_LOG_RETAINED')
        finally:logger.removeHandler(handler);logger.setLevel(old)
        self.assertNotIn('PRIVATE_STORAGE_LOCATOR',output.getvalue());self.assertNotIn('private/lesson.pdf',output.getvalue())
        self.assertIn('OTHER_REQUEST_LOG_RETAINED',output.getvalue())
