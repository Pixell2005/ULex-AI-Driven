"""Reading native contracts through real ASGI/SDK; no real external effects."""
import base64
import copy
import io
import json
import logging
import unittest
from unittest.mock import patch
import httpx

from app.core.config import settings
from app.services import reading_native as native
from test_listening_native_pdf import Harness as ListeningHarness, OWNER, MATERIAL, SESSION, ACTION, OTHER, PDF, SCRIPT
from generation_test_support import safe_rpc, review_wire

CHAPTER='77777777-7777-4777-8777-777777777777'


def candidate(level='B1'):
    return {'objective':'Understand how plants use water and sunlight.','passage':SCRIPT,
        'questions':[{'id':f'Q{i+1}','type':kind,'question':f'Which statement explains plant idea {i+1}?',
            'options':['Leaves use sunlight to make food.','Plants eat stones.','Roots catch sunlight.','Leaves take water from clouds.'],
            'correct_index':0,'evidence':SCRIPT} for i,kind in enumerate(native.LEVELS[level][1])]}


def verdict(data):
    return {'verdict':'SUPPORTED',**{k:True for k in native.CHECKS},'questions':[
        {'id':q['id'],'supported':True,'visible_answerable':True,**review_wire(q['type'],q['correct_index'])} for q in data['questions']]}


class Harness(ListeningHarness):
    def __init__(self,level='B1'):
        super().__init__(level);self.data=candidate(level);self.decision=verdict(self.data);self.material_class=ACTION;self.material_chapter=CHAPTER;self.wire_mode=None
        self.repair_response = None
        self.final_review = lambda value: None
    def read(self,table,filters,columns='*'):
        result=super().read(table,filters,columns)
        if table=='materials':result.update(class_id=self.material_class,chapter_id=self.material_chapter)
        return result
    def rpc(self,name,params):
        if name=='recover_generated_practice':return copy.deepcopy(self.action['safe_response']) if self.action else None
        assert name=='persist_generated_practice' and not self.row
        safe=safe_rpc(name,params)
        self.row={'id':SESSION,'student_id':OWNER,'material_id':MATERIAL,'skill':'reading','cefr_level_at_session':self.level,
            'score':None,'answers':{},'writing_text':None,'question_count':5,'feedback':None,'strengths':None,'improvements':None,'score_breakdown':None}
        self.rows=[{'question_index':i,'question_text':q['question'],'options':q['options'],'correct_index':q['correct_index'],
            'reading_passage':params['p_passage'],'review_metadata':copy.deepcopy(q['review_metadata'])} for i,q in enumerate(params['p_questions'])]
        self.action={'action_id':ACTION,'owner_id':OWNER,'session_id':SESSION,'material_id':MATERIAL,'skill':'reading','cefr_level':self.level,'safe_response':copy.deepcopy(safe)}
        return safe
    def respond(self,request):
        payload=json.loads(request.content);self.calls.append(payload)
        if self.fail:return httpx.Response(400,json={'error':{'message':'PRIVATE_SYNTHETIC_PROVIDER_ERROR'}})
        if self.wire_mode=='timeout':raise httpx.ReadTimeout('PRIVATE_SYNTHETIC_PROVIDER_ERROR',request=request)
        if self.wire_mode in ('failed','incomplete','error'):
            return httpx.Response(200,json={'status':'incomplete' if self.wire_mode=='incomplete' else 'failed','output':[]})
        if self.wire_mode=='missing_output':return httpx.Response(200,json={'status':'completed'})
        if self.wire_mode=='refusal':return httpx.Response(200,json={'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'refusal','refusal':'PRIVATE_SYNTHETIC_PROVIDER_ERROR'}]}]})
        if self.wire_mode=='duplicate_json':raw='{"objective":"one","objective":"two"}'
        elif self.wire_mode=='nan':raw='{"objective":NaN}'
        elif self.wire_mode=='bad_json':raw='PRIVATE_SYNTHETIC_PROVIDER_ERROR'
        else:raw=None
        if raw is not None:return httpx.Response(200,json={'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':raw}]}]})
        name = payload['text']['format']['name']
        if name == 'ulex_reading_pdf_repair_v1':
            return self.provider_result(self.repair_response)
        generation = name == 'ulex_reading_pdf_generation_v1'
        value = self.data if generation else copy.deepcopy(self.decision)
        if not generation:
            candidate = json.loads(payload['input'][0]['content'][-1]['text'])['candidate']
            if sum(call['text']['format']['name'] == name for call in self.calls) > 1:
                value = verdict(candidate)
                self.final_review(value)
                return self.provider_result(value)
            original_by_id = {question['id']: question for question in self.data['questions']}
            displayed_by_id = {question['id']: question for question in candidate['questions']}
            for review in value.get('questions', []):
                original = original_by_id.get(review['id'])
                displayed = displayed_by_id.get(review['id'])
                if original is None or displayed is None:
                    continue
                for assessment in review.get('option_assessments', []):
                    index = assessment['option_index']
                    if type(index) is int and 0 <= index < 4:
                        assessment['option_index'] = displayed['options'].index(original['options'][index])
        return self.provider_result(value)

    def provider_result(self, value):
        return httpx.Response(200, json={'status': 'completed', 'output': [{'type': 'message', 'role': 'assistant',
            'content': [{'type': 'output_text', 'text': json.dumps(value)}]}]})

    def generate(self,owner=OWNER):
        return self.browser.post('/api/ai/exercise',json={'material_id':MATERIAL,'action_id':ACTION,'skill':'reading','level':'C2'},headers={'x-synthetic-owner':owner})

    def evaluate(self, index=0, owner=OWNER):
        answers = {str(i): (row['correct_index'] + index) % 4 for i, row in enumerate(self.rows)}
        return self.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': answers},
                                 headers={'x-synthetic-owner': owner})


class NativeTests(unittest.TestCase):
    def test_same_canonical_pdf_all_levels_actual_sdk_public_passage_and_recovery(self):
        for level in native.LEVELS:
            with self.subTest(level=level),Harness(level) as h:
                response=h.generate();self.assertEqual(response.status_code,200,response.text)
                public=response.json();self.assertEqual(public['level'],level);self.assertEqual(public['passage'],SCRIPT)
                self.assertEqual(public['reading_task']['kind'],'MODEL_PARAPHRASE')
                self.assertNotIn(native.PREFIX,response.text);self.assertNotIn('correct_index',response.text);self.assertNotIn('correct_explanation',response.text)
                self.assertEqual((h.downloads,len(h.calls)),(1,2))
                draft = h.calls[0]['text']['format']['schema']
                self.assertEqual(draft['properties']['passage'], native.SCHEMA['properties']['passage'])
                question_fields = draft['properties']['questions']['items']['properties']
                self.assertEqual(question_fields['type']['enum'], list(native.LEVELS[level][1]))
                self.assertEqual(question_fields['evidence'], native.QUESTION['properties']['evidence'])
                self.assertIn('Evidence must be an exact passage substring', h.calls[0]['instructions'])
                verified = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['candidate']['questions']
                self.assertEqual({q['correct_index'] for q in verified}, {0, 1, 2, 3})
                for original, displayed, saved in zip(h.data['questions'], verified, h.rows, strict=True):
                    self.assertEqual(displayed['options'][displayed['correct_index']],
                                     original['options'][original['correct_index']])
                    self.assertEqual(displayed['options'], saved['options'])
                for payload in h.calls:
                    self.assertEqual(payload['reasoning'], {'effort': 'low'})
                    self.assertEqual(payload['model'],'gpt-5.5');self.assertFalse(payload['store']);self.assertTrue(payload['text']['format']['strict'])
                    self.assertEqual(base64.b64decode(payload['input'][0]['content'][0]['file_data'].split(',',1)[1]),PDF)
                    self.assertNotIn(OWNER,json.dumps(payload));self.assertNotIn('max_tokens',payload)
                self.assertEqual(h.generate().json(),public);self.assertEqual((h.downloads,len(h.calls)),(1,2))
    def test_one_reading_reserve_replaces_only_the_rejected_slot_in_two_calls(self):
        with Harness('A1') as h:
            primary = h.data['questions'][:]
            reserve = {**primary[3], 'id': 'Q6', 'question': 'What do leaves use to make food?'}
            h.data['questions'].append(reserve)
            final = [*primary[:3], reserve, primary[4]]
            h.decision = {**verdict({**h.data, 'questions': final}), 'replaced_question_id': 'Q4'}

            response = h.generate()

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(h.calls), 2)
            self.assertEqual(h.calls[0]['text']['format']['schema']['properties']['questions']['maxItems'], 6)
            sent = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['candidate']['questions']
            self.assertEqual([q['id'] for q in sent], [f'Q{i}' for i in range(1, 7)])
            public = response.json()
            self.assertEqual(public['passage'], SCRIPT)
            self.assertEqual([q['question'] for q in public['questions']], [q['question'] for q in final])
            self.assertEqual([q['options'] for q in public['questions']],
                             [sent[i]['options'] for i in (0, 1, 2, 5, 4)])
            self.assertNotIn('replaced_question_id', response.text)
            self.assertNotIn('correct_index', response.text)
            result = h.evaluate()
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()['score'], 100)
            self.assertEqual(h.generate().json(), public)

    def test_reading_reserve_requires_matching_review_and_all_final_checks(self):
        for failure in ('cefr', 'wrong row', 'not a primary ID'):
            with self.subTest(failure=failure), Harness('A1') as h:
                primary = h.data['questions'][:]
                reserve = {**primary[3], 'id': 'Q6', 'question': 'What do leaves use to make food?'}
                h.data['questions'].append(reserve)
                h.decision = {**verdict({**h.data, 'questions': [*primary[:3], reserve, primary[4]]}),
                              'replaced_question_id': 'Q4'}
                if failure == 'cefr':
                    h.decision['cefr_suitable'] = False
                elif failure == 'wrong row':
                    h.decision['questions'][3]['id'] = 'Q4'
                else:
                    h.decision['replaced_question_id'] = 'Q6'

                response = h.generate()

                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(len(h.calls), 2)
                self.assertIsNone(h.row)

    def test_reading_keeps_a_passing_primary_set_with_a_valid_reserve(self):
        with Harness('A1') as h:
            primary = h.data['questions'][:]
            h.data['questions'].append({**primary[0], 'id': 'Q6', 'question': 'What do leaves use to make food?'})
            h.decision['replaced_question_id'] = None

            response = h.generate()

            self.assertEqual(response.status_code, 200, response.text)
            sent = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['candidate']['questions']
            self.assertEqual(len(sent), 6)
            self.assertEqual([q['question'] for q in response.json()['questions']], [q['question'] for q in primary])
            self.assertEqual(h.evaluate().json()['score'], 100)

    def test_reading_drops_reserve_with_evidence_outside_the_passage(self):
        with Harness('A1') as h:
            h.data['questions'].append({**h.data['questions'][0], 'id': 'Q6',
                                       'question': 'What is an unrelated fact?', 'evidence': 'Outside the passage.'})
            response = h.generate()
            self.assertEqual(response.status_code, 200, response.text)
            sent = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['candidate']['questions']
            self.assertEqual(len(sent), 5)
            self.assertNotIn('unrelated fact', response.text)

    def test_reading_repairs_only_missing_questions_using_the_same_passage(self):
        with Harness('A1') as h:
            primary = copy.deepcopy(h.data['questions'])
            reserve = {**primary[0], 'id': 'Q6', 'question': 'What helps the leaves make food?'}
            h.data['questions'].append(reserve)
            h.decision.update(verdict='UNSUPPORTED', replaced_question_id=None, visible_answerability=False,
                failure_report={'scope': 'QUESTIONS', 'level_reason': None, 'reserve_usable': True,
                                'items': [{'id': qid, 'reason': 'UNANSWERABLE'} for qid in ('Q1', 'Q2', 'Q4')]})
            for i in (0, 1, 3):
                h.decision['questions'][i]['visible_answerable'] = False
            new_question = {**primary[1], 'question': 'Which part uses sunlight?'}
            second_question = {**primary[3], 'question': 'What do the leaves make?'}
            h.repair_response = {'questions': [new_question, second_question]}

            response = h.generate()

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(h.calls), 4)
            original = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['candidate']
            repair = json.loads(h.calls[2]['input'][0]['content'][-1]['text'])
            self.assertEqual([part['type'] for part in h.calls[2]['input'][0]['content']], ['input_text'])
            self.assertEqual([item['id'] for item in repair['replace']], ['Q2', 'Q4'])
            self.assertEqual(repair['passage'], SCRIPT)
            checked = json.loads(h.calls[3]['input'][0]['content'][-1]['text'])['candidate']
            self.assertEqual(checked['passage'], SCRIPT)
            self.assertEqual([row['correct_index'] for row in checked['questions']],
                             [row['correct_index'] for row in original['questions'][:5]])
            self.assertEqual([row['question'] for row in response.json()['questions']],
                             [reserve['question'], new_question['question'], primary[2]['question'],
                              second_question['question'], primary[4]['question']])
            self.assertEqual(h.evaluate().json()['score'], 100)
            self.assertEqual(h.generate().json(), response.json())
            self.assertEqual(len(h.calls), 4)

    def test_reading_replaces_one_when_the_primary_and_reserve_both_fail(self):
        with Harness('A1') as h:
            original = h.data['questions'][0]
            h.data['questions'].append({**original, 'id': 'Q6', 'question': 'What can you infer about plants here?'})
            h.decision.update(verdict='UNSUPPORTED', replaced_question_id=None, visible_answerability=False,
                failure_report={'scope': 'QUESTIONS', 'level_reason': None, 'reserve_usable': False,
                                'items': [{'id': 'Q1', 'reason': 'EVIDENCE'}]})
            h.decision['questions'][0]['visible_answerable'] = False
            replacement = {**original, 'question': 'What helps the leaves make food?'}
            h.repair_response = {'questions': [replacement]}

            response = h.generate()

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(h.calls), 4)
            sent = json.loads(h.calls[2]['input'][0]['content'][-1]['text'])
            self.assertEqual([item['id'] for item in sent['replace']], ['Q1'])
            self.assertEqual(response.json()['questions'][0]['question'], replacement['question'])

    def test_reading_rechecks_the_usable_reserve_without_requesting_a_replacement(self):
        with Harness('A1') as h:
            reserve = {**h.data['questions'][0], 'id': 'Q6', 'question': 'What helps the leaves make food?'}
            h.data['questions'].append(reserve)
            h.decision.update(verdict='UNSUPPORTED', replaced_question_id=None, visible_answerability=False,
                failure_report={'scope': 'QUESTIONS', 'level_reason': None, 'reserve_usable': True,
                                'items': [{'id': 'Q1', 'reason': 'UNANSWERABLE'}]})
            h.decision['questions'][0]['visible_answerable'] = False

            response = h.generate()

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual([call['text']['format']['name'] for call in h.calls],
                             ['ulex_reading_pdf_generation_v1', 'ulex_reading_pdf_verifier_v1',
                              'ulex_reading_pdf_verifier_v1'])
            self.assertEqual(response.json()['questions'][0]['question'], reserve['question'])
            self.assertEqual(h.evaluate().json()['score'], 100)

    def test_reading_bad_initial_quote_can_use_reserve_without_an_extra_call(self):
        with Harness('A1') as h:
            h.data['questions'][0]['evidence'] = 'Unrelated quote.'
            h.data['questions'].append({**h.data['questions'][0], 'id': 'Q6',
                                        'question': 'What helps the leaves make food?', 'evidence': SCRIPT})

            response = h.generate()

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(h.calls), 2)
            sent = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['candidate']
            self.assertEqual(sent['questions'][0]['evidence'], SCRIPT)
            self.assertEqual(response.json()['questions'][0]['question'], 'What helps the leaves make food?')

    def test_reading_respects_the_browser_deadline_before_requesting_a_repair(self):
        with Harness('A1') as h, patch('app.services.generation_repair.monotonic', side_effect=[0.0, 190.0]):
            h.decision.update(verdict='UNSUPPORTED', visible_answerability=False,
                failure_report={'scope': 'QUESTIONS', 'level_reason': None, 'reserve_usable': False,
                                'items': [{'id': 'Q1', 'reason': 'UNANSWERABLE'}]})
            h.decision['questions'][0]['visible_answerable'] = False
            response = h.generate()
        self.assertEqual(response.status_code, 422)
        self.assertEqual(len(h.calls), 2)
        self.assertIsNone(h.row)

    def test_reading_level_rejection_makes_no_item_retry(self):
        with Harness('C1') as h:
            h.decision.update(verdict='UNSUPPORTED', cefr_suitable=False,
                failure_report={'scope': 'SET', 'level_reason': 'CEFR_TOO_EASY', 'items': [], 'reserve_usable': False})

            response = h.generate()

            self.assertEqual(response.status_code, 422, response.text)
            self.assertEqual(response.json()['detail']['reason_code'], 'CEFR_TOO_EASY')
            self.assertEqual(len(h.calls), 2)
            self.assertIsNone(h.row)

    def test_scaffolding_scores_use_the_verified_cefr_and_keep_question_history(self):
        from app.services import exercise_design

        records = [
            {'id': SESSION, 'cefr': 'B1', 'score': 10},
            {'id': ACTION, 'cefr': None, 'score': 20},
            {'id': CHAPTER, 'cefr': 'C1', 'score': 90},
        ]

        def select(table, params):
            if table == 'exercise_questions':
                self.assertIn(SESSION, params['session_id'])
                return [{'question_text': 'An earlier question from another level.'}]
            self.assertEqual((params['student_id'], params['material_id'], params['skill']),
                             (f'eq.{OWNER}', f'eq.{MATERIAL}', 'eq.reading'))
            if params['select'] == 'id':
                return [{'id': row['id']} for row in records]
            level = params.get('cefr_level_at_session')
            self.assertEqual(level, 'eq.C1')
            return [{'score': row['score']} for row in records if f"eq.{row['cefr']}" == level]

        with Harness('C1') as h, \
             patch('app.routes.ai.load_recent_context', wraps=exercise_design.load_recent_context), \
             patch.object(exercise_design, 'supabase_select', side_effect=select):
            result = h.generate()  # The submitted level is C2, but the profile is C1.
            self.assertEqual((result.status_code, result.json()['level'], len(h.calls)), (200, 'C1', 2))
            packet = json.loads(h.calls[0]['input'][0]['content'][-1]['text'])
            self.assertEqual(packet['difficulty_band'], 'stretch')
            self.assertEqual(packet['recent_questions'], ['An earlier question from another level.'])

    def test_completed_result_history_duplicate_and_lost_ack_are_identical(self):
        with Harness() as h:
            h.generate();h.lost_ack=True
            response=h.evaluate();self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['score'],100);self.assertEqual(h.writes,1)
            self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json(),response.json())
            self.assertEqual(h.evaluate().json(),response.json());self.assertEqual(h.writes,1)
            self.assertEqual(h.evaluate(1).status_code,409);self.assertEqual(len(h.calls),2)
            self.assertEqual(response.json()['reading_context']['passage'],SCRIPT)
            self.assertIsNone(response.json()['review']['transcript']);h.audio.assert_not_awaited();self.assertFalse(h.tts_calls)
    def test_zero_score_is_saved_and_foreign_owner_rejected_before_generation_or_review(self):
        with Harness() as h:
            self.assertEqual(h.generate(OTHER).status_code,403);self.assertEqual((h.downloads,len(h.calls)),(0,0))
            h.generate();self.assertEqual(h.evaluate(owner=OTHER).status_code,403)
            response=h.evaluate(1);self.assertEqual(response.status_code,200,response.text);self.assertEqual(response.json()['score'],0)
            self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json()['score'],0)
            self.assertEqual(h.browser.get('/api/ai/review/'+SESSION,headers={'x-synthetic-owner':OTHER}).status_code,403)
    def test_do_not_force_category_distribution(self):
        with Harness('A1') as h:
            for q in h.data['questions']:q['type']='detail'
            h.decision=verdict(h.data)
            self.assertEqual(h.generate().status_code,200)
            self.assertIn('do NOT force every type',h.calls[0]['instructions'])
    def test_missing_uncertain_negative_and_nonboolean_verdict_fail_closed_within_two_calls(self):
        for delta in ({'verdict':'UNCERTAIN'},{'visible_answerability':False},{'pdf_support':True,'unique_keys':1},{'questions':[]}):
            with self.subTest(delta=delta),Harness() as h:
                h.decision.update(delta);self.assertEqual(h.generate().status_code,422)
                self.assertIsNone(h.row);self.assertLessEqual(len(h.calls),2)
    def test_duplicate_question_options_hidden_evidence_and_bad_key_never_persist(self):
        for mode in ('question','options','hidden','key','type','id'):
            with self.subTest(mode=mode),Harness() as h:
                q=h.data['questions'][0]
                if mode=='question':q['question']=h.data['questions'][1]['question']
                if mode=='options':q['options'][1]=q['options'][0]
                if mode=='hidden':q['evidence']='Fact available only in the private PDF.'
                if mode=='key':q['correct_index']=True
                if mode=='type':q['type']='unsupported'
                if mode=='id':q['id']='Q5'
                self.assertEqual(h.generate().status_code,422);self.assertIsNone(h.row);self.assertEqual(len(h.calls),1)
    def test_passage_at_limit_requires_a_sentence_ending_before_verifier(self):
        cases = [('The remaining evidence is about access,', 422),
                 ('Maya asked, “What should we measure?”', 200)]
        for ending, status in cases:
            with self.subTest(status=status), Harness('C1') as h:
                passage = SCRIPT.ljust(native.PASSAGE_MAX_CHARS - len(ending)) + ending
                h.data['passage'] = passage
                traces = []
                with patch('app.core.generation_diagnostics._emit', side_effect=traces.append):
                    response = h.generate()
                self.assertEqual(response.status_code, status, response.text)
                self.assertIn('Aim for at most 2500 characters', h.calls[0]['instructions'])
                if status == 422:
                    self.assertEqual(len(h.calls), 1)
                    self.assertIsNone(h.row)
                    attempt = traces[-1]['reading_native']['attempts'][0]
                    self.assertEqual(attempt['local_validation_rejection_code'], 'PASSAGE_END_INCOMPLETE')
                else:
                    self.assertEqual(len(h.calls), 2)
                    self.assertEqual(response.json()['passage'], passage)

    def test_c1_visible_evidence_marks_the_exact_excerpt_in_review(self):
        with Harness('C1') as h:
            paragraphs = (
                SCRIPT,
                'Maya described the shortcut as “promising”, while acknowledging a limit.',
                'The final decision depended on support for busy days.',
            )
            h.data['passage'] = '\n\n'.join(paragraphs)
            expected = '\n\n'.join(paragraphs[1:])
            h.data['questions'][0]['evidence'] = expected

            response = h.generate()

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()['passage'], h.data['passage'])
            self.assertEqual(len(h.calls), 2)
            verifier_candidate = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['candidate']
            self.assertEqual(verifier_candidate['questions'][0]['evidence'], expected)
            bounds = h.rows[0]['review_metadata']['evidence']
            self.assertEqual(h.data['passage'][bounds['start']:bounds['end']], expected)
            self.assertEqual(h.evaluate().status_code, 200)

    def test_invalid_review_or_multiple_supported_options_rejected_before_rpc(self):
        for mode in ('multiple','duplicate_index','missing','wrong_type_status','generic'):
            with self.subTest(mode=mode),Harness() as h:
                row=h.decision['questions'][0]
                if mode=='multiple':row['option_assessments'][1]['assessment']='SUPPORTED'
                if mode=='duplicate_index':row['option_assessments'][1]['option_index']=0
                if mode=='missing':row.pop('correct_answer_explanation')
                if mode=='wrong_type_status':row['option_assessments'][1]['assessment']='WRONG_CONTEXTUAL_SENSE'
                if mode=='generic':row['correct_answer_explanation']='The correct answer is option A.'
                self.assertEqual(h.generate().status_code,422);self.assertIsNone(h.row);self.assertLessEqual(len(h.calls),2)
    def test_passage_questions_keys_metadata_class_and_chapter_tampering_rejected(self):
        for mode in ('passage','key','metadata','boolean_index','class','chapter','owner','action'):
            with self.subTest(mode=mode),Harness() as h:
                h.generate()
                if mode=='passage':h.rows[1]['reading_passage']='Changed visible passage.'
                if mode=='key':h.rows[0]['correct_index']=(h.rows[0]['correct_index']+1)%4
                if mode=='metadata':h.rows[0]['review_metadata']['correct_explanation']='Changed explanation.'
                if mode=='boolean_index':h.rows[0]['question_index']=False
                if mode=='class':h.material_class=OTHER
                if mode=='chapter':h.material_chapter=OTHER
                if mode=='owner':h.action['owner_id']=OTHER
                if mode=='action':h.action['action_id']=OTHER
                self.assertEqual(h.evaluate().status_code,422);self.assertEqual(h.writes,0);self.assertEqual(len(h.calls),2)
    def test_completed_binding_cannot_be_missing_modified_or_downgraded(self):
        for mode in ('missing','tampered','no_action','listening_snapshot'):
            with self.subTest(mode=mode),Harness() as h:
                h.generate();h.evaluate()
                if mode=='missing':h.row['answers'].pop(native.BINDING_KEY)
                if mode=='tampered':h.row['answers'][native.BINDING_KEY]['task_sha256']='0'*64
                if mode=='no_action':h.action=None
                if mode=='listening_snapshot':h.action['safe_response']['instruction']='ULEX_LISTENING_NATIVE_V1:{}'
                self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).status_code,502)
                self.assertEqual((h.row['score'],h.writes,len(h.calls)),(100,1,2))
    def test_legacy_completed_reading_remains_readable(self):
        with Harness() as h:
            h.generate();h.action=None
            for row in h.rows:row['review_metadata']=None
            response=h.evaluate(1);self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['score'],0);self.assertNotIn('reading_context',response.json())
            saved=h.browser.get('/api/ai/review/'+SESSION);self.assertEqual(saved.status_code,200,saved.text)
            self.assertEqual(saved.json(),response.json())
    def test_roles_no_legacy_override_and_transport_failure_no_retry(self):
        with patch.object(settings,'OPENAI_MODEL','other'):
            for role in native.MODELS:self.assertEqual(native.model(role),'gpt-5.5')
        for role,field in native.MODELS.items():
            with patch.object(settings,field,'other'),self.assertRaises(RuntimeError):native.model(role)
        with Harness() as h:
            h.fail=True;r=h.generate();self.assertEqual(r.status_code,502);self.assertEqual(len(h.calls),1)
            self.assertNotIn('PRIVATE_SYNTHETIC',r.text);self.assertIsNone(h.row)
    def test_signature_size_and_strict_json_before_model_use(self):
        for raw in (b'not pdf',b'%PDF-'+b'x'*(20*1024*1024)):
            with self.assertRaises(ValueError):native.validate_pdf(raw)
        for raw in ('{"x":1,"x":2}','{"x":NaN}'):
            with self.assertRaises(ValueError):native.strict(raw)
        # Escaping can expand otherwise bounded fields beyond the saved-reader cap.
        with Harness() as h:
            h.data['passage']='"'*3000
            for i,q in enumerate(h.data['questions']):
                q.update(type='main_idea',question='"'*499+str(i),evidence=h.data['passage'],
                    options=['"'*249+str(j) for j in range(4)])
            h.decision=verdict(h.data)
            self.assertEqual(h.generate().status_code,422);self.assertIsNone(h.row);self.assertLessEqual(len(h.calls),2)
    def test_debug_logging_hides_pdf_output_and_private_storage_locator(self):
        output=io.StringIO();handler=logging.StreamHandler(output);loggers=[logging.getLogger(n) for n in ('openai._base_client','httpx')]
        levels=[l.level for l in loggers]
        for logger in loggers:logger.addHandler(handler);logger.setLevel(logging.DEBUG)
        def download(bucket,path):logging.getLogger('httpx').info('PRIVATE_LOCATOR '+path);return PDF
        try:
            with Harness() as h,patch('app.services.supabase_service.supabase_download_object',side_effect=download):h.generate();h.evaluate()
        finally:
            for logger,level in zip(loggers,levels):logger.removeHandler(handler);logger.setLevel(level)
        logged=output.getvalue();self.assertNotIn(base64.b64encode(PDF).decode(),logged);self.assertNotIn(SCRIPT,logged);self.assertNotIn('PRIVATE_LOCATOR',logged)
    def test_native_transport_matrix_and_call_accounting_without_retry_or_fallback(self):
        for mode in ('timeout','failed','incomplete','error','missing_output','refusal','duplicate_json','nan','bad_json'):
            with self.subTest(mode=mode),Harness() as h:
                h.wire_mode=mode;traces=[]
                with patch('app.core.generation_diagnostics._emit',side_effect=traces.append):response=h.generate()
                self.assertIn(response.status_code,(422,502));self.assertIsNone(h.row);self.assertLessEqual(len(h.calls),2)
                self.assertNotIn('PRIVATE_SYNTHETIC',response.text)
                self.assertEqual(traces[-1]['provider_call_count'],len(h.calls))
                if mode in ('timeout','failed','incomplete','error'):self.assertEqual(len(h.calls),1)
    def test_native_verdict_missing_fields_wrong_ids_and_hidden_answerability_fail_closed(self):
        for mode in ('missing_verdict','missing_flag','wrong_id','negative_question','extra'):
            with self.subTest(mode=mode),Harness() as h:
                if mode=='missing_verdict':h.decision.pop('verdict')
                if mode=='missing_flag':h.decision.pop('visible_answerability')
                if mode=='wrong_id':h.decision['questions'][1]['id']='Q1'
                if mode=='negative_question':h.decision['questions'][1]['visible_answerable']=False
                if mode=='extra':h.decision['unexpected']='PRIVATE_SYNTHETIC_PROVIDER_ERROR'
                self.assertEqual(h.generate().status_code,422);self.assertIsNone(h.row);self.assertEqual(len(h.calls),2)
    def test_bad_pdf_and_invalid_canonical_chapter_reject_before_provider(self):
        with Harness() as h,patch('app.services.supabase_service.supabase_download_object',return_value=b'not PDF'):
            self.assertEqual(h.generate().status_code,422);self.assertFalse(h.calls)
        with Harness() as h:
            h.material_chapter='not-a-canonical-uuid'
            self.assertEqual(h.generate().status_code,422);self.assertFalse(h.calls)
