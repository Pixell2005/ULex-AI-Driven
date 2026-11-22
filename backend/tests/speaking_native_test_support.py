"""Synthetic-only full route fixture: native PDF, PCM audio, real SDK MockTransport."""
import copy,hashlib,io,json,uuid,wave
from contextlib import ExitStack
from unittest.mock import patch
import httpx,openai
from fastapi import Request
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user,AuthenticatedUser
from app.services import openai_service as provider
from app.services import speaking_pdf as native,speaking_state as state
from app.services.learning_review import REVIEW_KEY
from test_writing_native_pdf import synthetic_pdf
from test_phase16_security import USER,MATERIAL,SESSION
from test_speaking_s3 import feedback,decision
from generation_test_support import safe_rpc
from evaluation_singleflight_test_support import EvaluationRpcFixture

ACTION='77777777-7777-4777-8777-777777777777'
TEXT='Plants use sunlight to make food in their leaves. This helps plants grow.'
PDF=synthetic_pdf(TEXT)
TRANSCRIPT='Plants use sunlight in their leaves to make food. In an imagined garden, sunlight helps a young plant grow because its leaves can make food.'
CANDIDATE={'objective':'Explain how sunlight helps a plant.',
    'requirements':['Describe what leaves use sunlight for.','Give a clearly imagined example related to the idea.'],
    'instruction':'Give one connected spoken response. You may imagine the example.',
    'task_mode':'CONTEXT_EXPLANATION','context_requirement':'CONTEXT_GROUNDED','public_context':TEXT}


def verdict(count=2):
    return {'verdict':'SUPPORTED','reason':'SUPPORTED',**{k:True for k in native.CHECKS},
        'requirements':[{'id':f'R{i+1}','supported':True,'student_answerable':True} for i in range(count)]}


def audio(seconds=3):
    output=io.BytesIO()
    with wave.open(output,'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0\0'*int(seconds*8000))
    return output.getvalue()


class Harness:
    def __init__(self,level='B1'):
        self.level=level;self.row=None;self.question=None;self.action=None;self.calls=[];self.sdk=[];self.client_options=[]
        self.generated=0;self.transcribed=0;self.completed=0;self.pdf=PDF;self.candidate=copy.deepcopy(CANDIDATE)
        self.verdicts=[];self.generator_invalid=0;self.feedback_invalid=0;self.feedback_reject=0;self.stt_text=TRANSCRIPT
        self.wire_failure=None;self.write_mode='normal';self.source_downloads=0;self.feedback_scores=(90,85,85,80)
        self.scope_calls=[]

    def __enter__(self):
        self.stack=ExitStack();self.old_overrides=dict(app.dependency_overrides)
        async def auth(request:Request):
            return AuthenticatedUser(request.headers.get('x-synthetic-owner',USER),'student@example.invalid')
        app.dependency_overrides[get_current_user]=auth
        def patch_name(name,**kwargs):return self.stack.enter_context(patch(name,**kwargs))
        for module in ('app.routes.ai','app.routes.evaluate','app.routes.transcribe','app.routes.speaking_pending','app.services.speaking_lifecycle','app.core.authorization'):
            patch_name(module+'.supabase_get_one',side_effect=self.read)
        for module in ('app.routes.evaluate','app.routes.speaking_pending','app.services.speaking_source'):
            patch_name(module+'.supabase_select',side_effect=self.select)
        for module in ('app.routes.evaluate','app.routes.transcribe','app.services.speaking_lifecycle'):
            patch_name(module+'.supabase_update_one',side_effect=self.update)
        patch_name('app.services.evaluation_singleflight.rpc', side_effect=EvaluationRpcFixture())
        patch_name('app.routes.ai.generation_rpc',side_effect=self.rpc)
        patch_name('app.core.config.settings.GENERATION_SINGLE_FLIGHT_ENABLED',new=True)
        patch_name('app.services.generation_singleflight.generation_rpc',side_effect=self.scoped_rpc)
        patch_name('app.routes.ai.load_recent_context',return_value=([],[]))
        patch_name('app.routes.ai.extract_from_private_storage',side_effect=AssertionError('LOCAL_PDF_EXTRACTION_FORBIDDEN'))
        patch_name('app.services.speaking_source.select_speaking_source',side_effect=AssertionError('LOCAL_TEXT_SELECTION_FORBIDDEN'))
        patch_name('app.services.supabase_service.supabase_download_object',side_effect=self.download)
        self.stack.enter_context(patch.object(provider,'_get_client',side_effect=self.sdk_client))
        self.browser=self.stack.enter_context(TestClient(app,raise_server_exceptions=False))
        return self

    def __exit__(self,*args):
        app.dependency_overrides.clear();app.dependency_overrides.update(self.old_overrides);self.stack.close()

    def read(self,table,filters,columns='*'):
        if table=='profiles':return {'id':filters.get('id'),'role':'student','status':'Active','cefr_level':self.level}
        if table=='materials':return {'id':MATERIAL,'class_id':ACTION,'added_by':ACTION,'title':'Synthetic plant lesson','file_url':'private/lesson.pdf'} if filters.get('id')==MATERIAL else None
        if table=='class_students':return {'student_id':USER,'class_id':ACTION} if filters.get('student_id')==USER else None
        if table=='practice_sessions':return copy.deepcopy(self.row) if self.row and filters.get('id')==SESSION else None
        if table=='exercise_questions':return copy.deepcopy(self.question) if filters.get('session_id')==SESSION else None
        if table=='practice_generation_actions':return copy.deepcopy(self.action) if self.action and filters.get('session_id')==SESSION and filters.get('owner_id',USER)==USER else None
        raise AssertionError('UNEXPECTED_MOCK_TABLE')

    def select(self,table,params):
        if table=='practice_generation_actions':
            return [copy.deepcopy(self.action)] if self.action and all(str(self.action.get(k))==str(v).removeprefix('eq.') for k,v in params.items() if k in ('session_id','owner_id','action_id','material_id','skill')) else []
        if table=='practice_sessions':
            if not self.row:return []
            if self.row['score'] is not None and params.get('score')=='is.null':return []
            if self.row.get('answers',{}).get('_ulex_speaking_lifecycle_v1',{}).get('state')=='ABANDONED' and any('lifecycle' in k for k in params):return []
            return [copy.deepcopy(self.row)]
        raise AssertionError('UNEXPECTED_MOCK_SELECT')

    def download(self,bucket,path):
        assert bucket=='materials' and path=='private/lesson.pdf';self.source_downloads+=1;return self.pdf

    def scoped_rpc(self, name, params):
        assert name=='coordinate_speaking_generation' and 'p_skill' not in params
        op=params['p_operation']
        self.scope_calls.append(op)
        context={**{k:params[k] for k in ('p_action','p_owner','p_material','p_level')},'p_skill':'speaking'}
        if op=='claim':
            response=self.rpc('recover_generated_practice',context)
            if response is not None:return {'version':1,'status':'COMPLETED','response':response}
            if self.row and self.row['score'] is None:return {'version':1,'status':'PENDING'}
            return {'version':1,'status':'ACQUIRED','fence':1,'lease_seconds':120}
        assert params['p_fence']==1
        if op=='persist':
            assert 'reserve' in self.scope_calls
            return self.rpc('persist_generated_practice',context|params['p_payload'])
        return {'version':1,'status':{'reserve':'STARTED','renew':'RENEWED','finish':'FINISHED'}[op]}

    def rpc(self,name,params):
        if name=='recover_generated_practice':
            return copy.deepcopy(self.action['safe_response']) if self.action and self.action['action_id']==params['p_action'] else None
        assert name=='persist_generated_practice' and not self.row
        safe=safe_rpc(name,params);self.generated+=1
        self.row={'id':SESSION,'student_id':USER,'material_id':MATERIAL,'skill':'speaking','cefr_level_at_session':self.level,
            'score':None,'score_breakdown':None,'writing_text':None,'answers':{},'feedback':None,'strengths':None,'improvements':None,
            'question_count':None,'duration_seconds':0,'created_at':'2026-10-25T00:00:00Z'}
        self.question={'id':ACTION,'question_index':0,'question_text':safe['question']}
        self.action={'action_id':params['p_action'],'owner_id':USER,'session_id':SESSION,'material_id':MATERIAL,'skill':'speaking','cefr_level':self.level,'safe_response':copy.deepcopy(safe)}
        return safe

    def update(self,table,filters,data):
        assert table=='practice_sessions' and self.row
        if any(self.row.get(k)!=v for k,v in filters.items() if k in ('id','student_id','skill','score')):return None
        receipt=state.state(self.row)
        if state.FILTER in filters and filters[state.FILTER]!=(receipt['receipt'] if receipt else None):return None
        if self.write_mode=='fail':raise RuntimeError('synthetic write failure')
        self.row.update(copy.deepcopy(data))
        if 'score' in data:self.completed+=1
        else:self.transcribed+=1
        if self.write_mode=='ack_lost':raise RuntimeError('synthetic lost acknowledgement')
        return copy.deepcopy(self.row)

    def sdk_client(self,**kwargs):
        assert kwargs['max_retries']==0;self.client_options.append(kwargs)
        client=openai.AsyncOpenAI(api_key='offline-placeholder',base_url='https://offline.invalid/v1',max_retries=0,
            timeout=kwargs['timeout'],http_client=httpx.AsyncClient(transport=httpx.MockTransport(self.respond)))
        self.sdk.append(client);return client

    def respond(self,request):
        if request.url.path.endswith('/audio/transcriptions'):
            self.calls.append(('stt',request.content));return httpx.Response(200,json={'text':self.stt_text,'languages':[{'code':'en'}]})
        payload=json.loads(request.content)
        if request.url.path.endswith('/responses'):
            role='generation' if payload['text']['format']['name']=='ulex_speaking_pdf_generation_v1' else 'task_verifier'
            self.calls.append((role,payload))
            if self.wire_failure=='timeout':raise httpx.ReadTimeout('synthetic',request=request)
            if self.wire_failure=='http400':return httpx.Response(400,json={'error':{'message':'synthetic'}})
            if self.wire_failure=='refusal':return httpx.Response(200,json={'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'refusal','refusal':'synthetic'}]}]})
            if role=='generation':
                data=copy.deepcopy(self.candidate)
                if self.generator_invalid>0:self.generator_invalid-=1;data['unexpected']='synthetic'
            else:data=self.verdicts.pop(0) if self.verdicts else verdict(len(self.candidate['requirements']))
            return httpx.Response(200,json={'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':json.dumps(data)}]}]})
        assert request.url.path.endswith('/chat/completions')
        role='feedback_verifier' if payload['response_format']['json_schema']['name']=='ulex_speaking_feedback_verdict' else 'evaluation'
        self.calls.append((role,payload))
        if role=='evaluation':
            data=feedback(scores=self.feedback_scores,answer=self.stt_text);data['improved_version']=TRANSCRIPT
            if payload['response_format']['json_schema']['name']=='ulex_speaking_assessment_v3':
                from speaking_structured_test_support import compact
                contexts=json.loads(payload['messages'][1]['content'])['transcript_evidence']
                data=compact(data,contexts)
                if self.feedback_invalid>0:self.feedback_invalid-=1;data['criteria_reviews'][0]['positive_evidence_id']='invented'
            elif self.feedback_invalid>0:self.feedback_invalid-=1;data['criteria_reviews'][0]['evidence_from_student_answer']='Invented original quote.'
        else:
            data=decision('feedback')
            if self.feedback_reject>0:self.feedback_reject-=1;data=decision('feedback','praise_supported','UNSUPPORTED_PRAISE')
        return httpx.Response(200,json={'id':'synthetic','object':'chat.completion','created':0,'model':'gpt-5.5',
            'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(data)}}]})

    def generate(self,action=ACTION):
        return self.browser.post('/api/ai/exercise',json={'skill':'speaking','material_id':MATERIAL,'action_id':action,'level':'C2'})

    def stt(self,body=None,request_id=ACTION,expected=None):
        return self.browser.post('/api/ai/transcribe',data={'session_id':SESSION,'request_id':request_id,**({'expected_receipt':expected} if expected else {})},files={'audio':('recording.wav',audio() if body is None else body,'audio/wav')})

    def evaluate(self,receipt=None,owner=USER):
        receipt=receipt or state.state(self.row)['receipt']
        return self.browser.post('/api/ai/evaluate',json={'session_id':SESSION,'transcription_receipt':receipt},headers={'x-synthetic-owner':owner})

    def snapshot(self):
        return {'generated':self.generated,'stt_writes':self.transcribed,'completion_writes':self.completed,
            'score':self.row['score'] if self.row else None,'calls':{role:sum(r==role for r,_ in self.calls) for role in ('generation','task_verifier','stt','evaluation','feedback_verifier')},
            'review_version':self.row['answers'].get(REVIEW_KEY,{}).get('version') if self.row else None}
