from generation_test_support import attach_review
from collections import OrderedDict
from generation_test_support import semantic_transport
"""Phase 16F.1: no paid calls or live writes; real routes and generation guards."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.services.exercise_design import LEVELS, load_recent_context, parse_exercise, difficulty_band, similarity
from app.services.openai_service import generate_exercise, generation_messages
from test_phase16_security import USER, OTHER, MATERIAL, SESSION, IDENTITY, ACTIVE

SOURCE = 'Maya visits a garden on Monday. She carries a blue bag. Rain helps the flowers grow. The garden opens at nine. Maya enjoys quiet mornings.'
QUESTIONS = ['Which color is the bag carried by Maya?', 'What is the main subject of the garden passage?', 'What does quiet mean in the passage?', 'Why does rain benefit the flowers?', 'What can be inferred about Maya choosing mornings?']

def output(skill='reading', level='B1', suffix='', band='standard'):
    options = [['Blue','Red','Green','Yellow'], ['A garden visit','A shopping trip','A late bus','A noisy school'], ['Calm','Noisy','Late','Bright'], ['It helps them grow','It changes their color','It opens the gate','It fills the bag'], ['She likes calm mornings','She avoids flowers','She goes at night','She dislikes gardens']]
    quotes = ['She carries a blue bag.', 'Maya visits a garden on Monday.', 'Maya enjoys quiet mornings.', 'Rain helps the flowers grow.', 'Maya enjoys quiet mornings.']
    return {'instruction' :'Read and answer.' if skill=='reading' else 'Listen and answer.',
            'passage' if skill=='reading' else 'script':SOURCE,
            'questions':[{'question_index':i,'question':text+suffix,'options':options[i], 'correct_index':0,
                'question_type':LEVELS[level][1][i],'difficulty':band,
                'evidence':{'source_quote':quotes[i], 'passage_quote':quotes[i]}}
                for i,text in enumerate(QUESTIONS)]}

def completion(data):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))])

class DesignTests(unittest.TestCase):
    def generate(self, outputs, recent=None, skill='reading', scores=None, level='B1'):
        client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=[completion(o) for o in outputs]))))
        if skill=='reading':client.chat.completions.create=semantic_transport(client.chat.completions.create)
        if skill=='listening':
            from generation_test_support import listening_transport
            client.chat.completions.create = listening_transport(client.chat.completions.create)
        with patch('app.services.openai_service._get_client',return_value=client),patch('app.services.speaking_generation.verify',new_callable=AsyncMock,return_value=True):
            result=asyncio.run(generate_exercise(SOURCE,level,skill,recent,scores))
        return result,client.chat.completions.create
    def test_five_questions_validated_for_both_skills(self):
        for skill in ['reading','listening']:
            result,_=self.generate([output(skill)],skill=skill)
            self.assertEqual(len(result.questions),5)
            self.assertEqual(result.passage if skill=='reading' else result.script,SOURCE)
    def test_student_repeat_exact_is_regenerated(self):
        first,_=self.generate([output()])
        new=output()
        variants=['What personal possession does Maya take on her visit?', 'Which sentence best summarizes the visit?', 'Which word describes the atmosphere Maya likes?', 'How do the flowers receive help from the weather?', "What preference does Maya's choice of time suggest?"]
        for i,text in enumerate(variants):new['questions'][i]['question']=text
        second,calls=self.generate([output(),new],[q.question for q in first.questions])
        self.assertEqual(calls.await_count,3)
        self.assertEqual(len(second.questions),5)
        self.assertFalse({q.question for q in first.questions} & {q.question for q in second.questions})
    def test_obvious_close_duplicate_is_regenerated(self):
        close=output(); close['questions'][0]['question']='Which color is the bag that Maya carries?'
        new=output();new['questions'][0]['question']='Which item accompanies Maya to the garden?'
        self.assertGreaterEqual(similarity(QUESTIONS[0],close['questions'][0]['question']),.82)
        _,calls=self.generate([close,new],[QUESTIONS[0]])
        self.assertEqual(calls.await_count,3)
    def test_exact_repeats_use_valid_finite_source_fallback(self):
        result,calls=self.generate([output()]*3,[QUESTIONS[0]])
        self.assertEqual(len(result.questions),5);self.assertEqual(calls.await_count,3)
    def test_non_identical_grounded_close_variant_bounded_fallback(self):
        close=output();close['questions'][0]['question']='Which color is the bag that Maya carries?'
        result,calls=self.generate([close]*3,[QUESTIONS[0]])
        self.assertEqual(calls.await_count,3);self.assertNotEqual(result.questions[0].question,QUESTIONS[0])
    def test_materially_distinct_level_constraints(self):
        prompts=[generation_messages(SOURCE,level,'reading',[],[],1)[0]['content'] for level in ['A2','B1','B2']]
        self.assertIn('no advanced inference',prompts[0]);self.assertIn('moderate inference',prompts[1]);self.assertIn('stronger contextual inference',prompts[2])
        self.assertEqual(len(set(prompts)),3)
    def test_adaptation_includes_zero_and_does_not_change_cefr(self):
        self.assertEqual([difficulty_band(s) for s in [[0,20],[60,70],[80,100],[]]],['supported','standard','stretch','standard'])
        prompt=generation_messages(SOURCE,'B1','writing',[],[0],1)
        self.assertIn('CEFR B1',prompt[0]['content']);self.assertIn('supported',prompt[0]['content'])
    def test_history_scope_is_independent_per_student(self):
        for identity,session in [(USER,SESSION),(OTHER,MATERIAL)]:
            with patch('app.services.exercise_design.supabase_select',side_effect=[[{'id':session}],[{'question_text':'Prior prompt'}],[{'score':0},{'score':None}]]) as read:
                questions,scores=load_recent_context(identity,MATERIAL,'writing')
                self.assertEqual(scores,[0]);self.assertEqual(questions,['Prior prompt'])
                for call in [read.call_args_list[0],read.call_args_list[2]]:
                    self.assertEqual(call.args[1]['student_id'],f'eq.{identity}');self.assertEqual(call.args[1]['material_id'],f'eq.{MATERIAL}');self.assertEqual(call.args[1]['skill'],'eq.writing');self.assertEqual(call.args[1]['limit'],'8')
                self.assertEqual(read.call_args_list[1].args[1]['session_id'],f'in.({session})')
                self.assertEqual(read.call_args_list[2].args[1]['score'],'not.is.null')
    def test_student_b_does_not_inherit_student_a_exclusions(self):
        _,call=self.generate([output()],[])
        self.assertEqual(call.await_count,2)
        self.assertEqual(json.loads(call.call_args_list[0].kwargs['messages'][1]['content'])['DO NOT REPEAT / DO NOT CLOSELY PARAPHRASE'],[])
    def test_productive_prompts_varied_with_bounded_retries(self):
        for skill in ['writing','speaking']:
            old={'instruction':'Respond.','question':'Describe your visit to the garden.','source_quote':'Maya visits a garden on Monday.'}
            if skill=='speaking':old['expected_response_context']='A visit to the garden.';old.pop('source_quote');old['evidence_id']='E1';old.update(task_mode='CONTEXT_EXPLANATION',context_requirement='CONTEXT_GROUNDED',context_evidence_ids=['E1'])
            new={**old,'question':'Explain how rain can help a garden.'}
            result,calls=self.generate([old,new],[old['question']],skill)
            self.assertEqual(calls.await_count,2);self.assertEqual(result.question,new['question']);self.assertFalse(result.questions)
    def test_invalid_count_options_indexes_keys_blueprint_and_evidence_rejected(self):
        cases=[]
        for alteration in ['count','options','index','key','type','source','support','duplicate']:
            bad=output()
            if alteration=='count':bad['questions'].pop()
            elif alteration=='options':bad['questions'][0]['options']=['A','B']
            elif alteration=='index':bad['questions'][1]['question_index']=0
            elif alteration=='key':bad['questions'][0]['correct_index']=True
            elif alteration=='type':bad['questions'][0]['question_type']='inference'
            elif alteration=='source':bad['questions'][0]['evidence']['source_quote']='Unsupported fact'
            elif alteration=='support':bad['questions'][0]['evidence']['passage_quote']='Absent in passage'
            else:bad['questions'][1]['question']=bad['questions'][0]['question']
            with self.subTest(alteration=alteration),self.assertRaises(ValueError):parse_exercise(bad,'reading','B1',SOURCE,'standard')

class TransportTests(unittest.TestCase):
    def test_question_batch_one_post_and_all_identities_confirmed(self):
        from app.services.supabase_service import supabase_insert_many
        import httpx
        rows=[{'session_id':SESSION,'question_index':i} for i in range(5)]
        for returned in [rows, rows[:-1], [{**r,'session_id':OTHER} for r in rows]]:
            with patch('app.services.supabase_service._validate_config'), patch('app.services.supabase_service.httpx.Client') as factory:
                post=factory.return_value.__enter__.return_value.post
                post.return_value=httpx.Response(201,json=returned)
                if returned==rows:self.assertEqual(supabase_insert_many('exercise_questions',rows),rows)
                else:
                    with self.assertRaises(RuntimeError):supabase_insert_many('exercise_questions',rows)
                post.assert_called_once();self.assertEqual(post.call_args.kwargs['json'],rows)
    def test_non_object_and_punctuation_only_evidence_rejected(self):
        bad=output();bad['questions'][0]['evidence']['source_quote']='!!!'
        for value in [[],bad]:
            with self.assertRaises(ValueError):parse_exercise(value,'reading','B1',SOURCE,'standard')

class RouteTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.client=TestClient(app)
        self.auth=patch('app.core.authorization.supabase_get_one',return_value=ACTIVE);self.auth.start();self.addCleanup(self.auth.stop)
    def tearDown(self):app.dependency_overrides.clear();self.client.close()
    def generation(self,skill='reading',failure=False,profile=None):
        exercise=parse_exercise(output(skill),'reading' if skill=='reading' else 'listening','B1',SOURCE,'standard')
        from generation_test_support import safe_rpc
        def transport(name,params):
            if failure and name=='persist_generated_practice':raise RuntimeError('transaction failure')
            return safe_rpc(name,params)
        with patch('app.routes.ai.generation_rpc',side_effect=transport) as rpc,patch('app.routes.ai.require_material_access'),patch('app.routes.ai.supabase_get_one',side_effect=[{'id':MATERIAL,'file_url':'private.pdf'},profile or {**ACTIVE,'cefr_level':'B1'}]),patch('app.routes.ai.load_recent_passages',return_value=[]),patch('app.services.reading_variety._snapshots',new_callable=OrderedDict),patch('app.routes.ai.load_recent_context',return_value=(['Prior distinct question'],[0])) as history,patch('app.routes.ai.extract_from_private_storage',return_value=SimpleNamespace(text=SOURCE)),patch('app.routes.ai.generate_exercise',new_callable=AsyncMock,return_value=attach_review(exercise) if skill=='reading' else exercise) as ai,patch('app.services.supabase_service.supabase_insert') as insert,patch('app.services.supabase_service.supabase_insert_many') as batch,patch('app.services.supabase_service.supabase_delete') as rollback:
            response=self.client.post('/api/ai/exercise',json={'action_id': SESSION, 'material_id':MATERIAL,'skill':skill,'level':'C2','student_id':OTHER})
        return response,ai,rpc,batch,rollback,history
    def test_one_session_five_questions_safe_response_authoritative_cefr(self):
        for skill in ['reading','listening']:
            response,ai,insert,batch,_,history=self.generation(skill)
            self.assertEqual(response.status_code,200,response.text);data=response.json()
            self.assertEqual(data['level'],'B1');self.assertEqual(len(data['questions']),5);self.assertIsNone(data['script'])
            self.assertNotIn('correct_index',response.text);self.assertNotIn('evidence',response.text)
            self.assertEqual(insert.call_count,2);self.assertEqual(insert.call_args.args[1]['p_owner'],USER)
            self.assertEqual(len(insert.call_args.args[1]['p_questions']),5);batch.assert_not_called()
            self.assertEqual(history.call_args.args,(USER,MATERIAL,skill));self.assertEqual(ai.call_args.kwargs['level'],'B1')
            self.assertEqual(ai.call_args.kwargs['action_id'],SESSION)
            self.assertEqual(ai.call_args.kwargs['material_id'],MATERIAL)
            if skill=='listening':self.assertNotIn(SOURCE,response.text)
    def test_rpc_failure_never_uses_rest_compensation(self):
        response,_,_,_,rollback,_=self.generation(failure=True)
        self.assertEqual(response.status_code,502);rollback.assert_not_called()
    def test_missing_student_level_fails_before_ai(self):
        response,ai,insert,_,_,_=self.generation(profile=ACTIVE)
        self.assertEqual(response.status_code,409);ai.assert_not_called();insert.assert_not_called()
    def evaluate(self,answers,skill='reading',rows=None,raw=None):
        rows=rows if rows is not None else [{'question_index':i,'options':['A','B','C','D'],'correct_index':0} for i in range(5)]
        # get_one is also used for canonical action lookup and post-write reload.
        # A legacy session has no native action; PATCH returns the durable row.
        session={'id':SESSION,'student_id':USER,'skill':skill,'question_count':len(rows),'score':None,'answers':{}}
        def get_one(table=None,filters=None,columns=None,**kwargs):
            return copy.deepcopy(session) if table=='practice_sessions' else None
        def commit(*,table,filters,data):
            if any(session.get(k)!=v for k,v in filters.items()):return None
            session.update(copy.deepcopy(data));return copy.deepcopy(session)
        with patch('app.routes.evaluate.supabase_get_one',side_effect=get_one),patch('app.routes.evaluate.supabase_select',return_value=rows) as read,patch('app.routes.evaluate.supabase_update_one',side_effect=commit) as update:
            response=self.client.post('/api/ai/evaluate',content=raw,headers={'content-type':'application/json'}) if raw else self.client.post('/api/ai/evaluate',json={'session_id':SESSION,'answers':answers})
        return response,read,update
    def test_four_of_five_is_eighty_and_same_session_updated(self):
        for skill in ['reading','listening']:
            answers={str(i):0 if i<4 else 1 for i in range(5)}
            response,read,update=self.evaluate(answers,skill)
            self.assertEqual(response.status_code,200,response.text);self.assertEqual(response.json()['score'],80)
            self.assertEqual(read.call_args.args[1]['order'],'question_index.asc')
            self.assertEqual(update.call_args.kwargs['filters'],{'id':SESSION,'student_id':USER,'score':None});self.assertEqual(update.call_args.kwargs['data']['answers'],answers)
            self.assertNotIn('correct_index',response.text)
    def test_all_wrong_is_zero(self):
        response,_,_=self.evaluate({str(i):1 for i in range(5)});self.assertEqual(response.json()['score'],0)
    def test_missing_extra_noncanonical_and_invalid_selections_no_write(self):
        good={str(i):0 for i in range(5)}
        for bad in [None,{}, {'0':0}, {**good,'5':0}, {**good,'00':0}, {**good,'4':-1}, {**good,'4':4}, {**good,'4':True}, {**good,'4':'0'}, {**good,'4':1.5}]:
            with self.subTest(bad=bad):
                response,_,update=self.evaluate(bad);self.assertEqual(response.status_code,400,response.text);update.assert_not_called()
    def test_duplicate_json_question_index_rejected(self):
        response,_,update=self.evaluate(None,raw='{"session_id":"'+SESSION+'","answers":{"0":0,"0":1,"1":0,"2":0,"3":0,"4":0}}')
        self.assertEqual(response.status_code,400);update.assert_not_called()
    def test_inconsistent_stored_indexes_rejected(self):
        response,_,update=self.evaluate({'0':0},rows=[{'question_index':1,'correct_index':0,'options':['A','B']}]);self.assertEqual(response.status_code,422);update.assert_not_called()
    def test_objective_missing_or_other_students_session_denied_before_question_read(self):
        for row,status in [(None,404),({'id':SESSION,'student_id':OTHER,'skill':'reading'},403)]:
            with patch('app.routes.evaluate.supabase_get_one',return_value=row),patch('app.routes.evaluate.supabase_select') as read,patch('app.routes.evaluate.supabase_update_one') as update:
                response=self.client.post('/api/ai/evaluate',json={'session_id':SESSION,'answers':{str(i):0 for i in range(5)}})
                self.assertEqual(response.status_code,status);read.assert_not_called();update.assert_not_called()
    def test_session_audio_script_stays_server_side(self):
        with patch('app.routes.tts.supabase_get_one',side_effect=[{'id':SESSION,'student_id':USER,'skill':'listening','cefr_level_at_session':'B1'},{'reading_passage':SOURCE}]),patch('app.routes.tts.generate_listening_audio',new_callable=AsyncMock,return_value=b'MP3 fixture') as tts:
            response=self.client.post(f'/api/ai/tts/session/{SESSION}')
            self.assertEqual(response.status_code,200);self.assertEqual(response.headers['content-type'],'audio/mpeg');self.assertEqual(tts.await_args.args[:2],(SOURCE,'B1'));self.assertNotIn(SOURCE,response.text)
    def test_session_audio_missing_auth_and_inactive_user_denied(self):
        app.dependency_overrides.clear()
        with patch('app.routes.tts.supabase_get_one') as read:
            response=self.client.post(f'/api/ai/tts/session/{SESSION}')
            self.assertEqual(response.status_code,401);read.assert_not_called()
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        with patch('app.core.authorization.supabase_get_one',return_value={**ACTIVE,'status':'Inactive'}),patch('app.routes.tts.generate_tts',new_callable=AsyncMock) as tts:
            response=self.client.post(f'/api/ai/tts/session/{SESSION}')
            self.assertEqual(response.status_code,403);tts.assert_not_called()
    def test_session_audio_wrong_owner_denied_before_question_or_tts(self):
        with patch('app.routes.tts.supabase_get_one',return_value={'id':SESSION,'student_id':OTHER,'skill':'listening'}) as read,patch('app.routes.tts.generate_tts',new_callable=AsyncMock) as tts:
            response=self.client.post(f'/api/ai/tts/session/{SESSION}');self.assertEqual(response.status_code,403);tts.assert_not_called();self.assertEqual(read.call_count,1)

if __name__=='__main__':unittest.main()
