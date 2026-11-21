from generation_test_support import semantic_transport
"""Representative real-trace distribution, not captured private candidates.
All provider calls mocked; no live writes. Adversarial unsupported facts stay invalid.
"""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.core import generation_diagnostics as diag
from app.services.exercise_design import candidate_pool, parse_exercise
from app.services.grounding import supported_answer
from app.services.openai_service import generate_exercise, generation_messages
from test_phase16f1_generation import SOURCE, output, completion

MATERIAL=SOURCE+' Maya does not carry a blue bag on Tuesday.'


def rows(indices):
    data=output();data['passage']=MATERIAL
    data['questions']=[copy.deepcopy(data['questions'][i]) for i in indices]
    for i,row in enumerate(data['questions']):row['question_index']=i
    return data


def original_distribution():
    first=rows([0,1,2,3,4,2,3,4,0,1])
    for i in (2,3,4):first['questions'][i]['options'][0]='Unsupported rocket'
    for i in (5,6,7):first['questions'][i]['evidence']['passage_quote']='Absent passage fact'
    first['questions'][8]['evidence']={'source_quote':'Maya does not carry a blue bag on Tuesday.','passage_quote':'Maya does not carry a blue bag on Tuesday.'}
    first['questions'][9]['evidence']['source_quote']='Absent source fact'
    second=rows([2,4,2,4])
    for row in second['questions']:row['options'][0]='Unsupported rocket'
    third=rows([3,2,4,2,4])
    for i in (1,2):third['questions'][i]['evidence']['passage_quote']='Absent passage fact'
    third['questions'][3]['options'][0]='Unsupported rocket'
    third['questions'][4]['question']='What is the capital of Japan?'
    return [first,second,third]


class ReadingContractFixTests(unittest.TestCase):
    def generate(self,outputs,skill='reading'):
        trace=diag.Trace();token=diag._current.set(trace)
        create=AsyncMock(side_effect=[completion(data) for data in outputs])
        create=semantic_transport(create)
        if skill == 'listening':
            from generation_test_support import listening_transport
            create = listening_transport(create)
        try:
            with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                try:
                    result=asyncio.run(generate_exercise(MATERIAL,'B1',skill,[f'Historical question {i}?' for i in range(8)],[60,65,70]))
                    failure=None
                except ValueError as exc:result,failure=None,exc
        finally:diag._current.reset(token)
        return result,failure,create,trace.data

    def test_real_rejection_distribution_still_rejects_unsupported_candidates(self):
        _,failure,create,trace=self.generate(original_distribution())
        self.assertIsInstance(failure,ValueError)
        self.assertLessEqual(create.await_count,3)
        self.assertNotIn('Unsupported rocket',json.dumps(trace))
        self.assertTrue(all(a['answer_failures']=={} for a in trace['attempts']))

    def test_corrected_missing_type_contract_finishes_on_third_attempt(self):
        first=rows([0,1]);corrected=rows([2,3,4])
        result,failure,create,trace=self.generate([first,corrected])
        self.assertIsNone(failure);self.assertEqual(len(result.questions),5)
        self.assertEqual(create.await_count,3);self.assertEqual(result.passage,MATERIAL)
        self.assertEqual([a['candidate_count_retained'] for a in trace['attempts']],[2,5])
        top=json.loads(create.call_args_list[1].kwargs['messages'][-1]['content'])
        self.assertEqual(top['missing_types'],['vocabulary','cause_effect','inference'])
        self.assertTrue(top['top_up_only'])

    def test_grammar_equivalence_and_unsupported_paraphrase(self):
        supported_answer('What does Maya do in the garden?','Maya walked in the gardens.','Maya walks in the garden.','Maya walks in the garden.')
        for answer in ('Maya flies in the garden.','Maya walks on Mars.','Maya jogs in the garden.'):
            with self.subTest(answer=answer),self.assertRaises(ValueError):
                supported_answer('What does Maya do in the garden?',answer,'Maya walks in the garden.','Maya walks in the garden.')

    def test_unrelated_negation_does_not_invalidate_supported_fact(self):
        quote='Maya carries a blue bag but she does not carry a red umbrella.'
        supported_answer('What color is the bag Maya carries?','Blue',quote,quote)
        quote='Maya carries a blue bag but Leah does not carry a blue bag.'
        supported_answer('What color is the bag Maya carries?','Blue',quote,quote)

    def test_actual_negation_rejected_in_either_quote(self):
        for source,support in [('Maya does not carry a blue bag.','Maya carries a blue bag.'),('Maya carries a blue bag.','Maya does not carry a blue bag.')]:
            with self.subTest(source=source),self.assertRaises(ValueError):
                supported_answer('What color is the bag Maya carries?','Blue',source,support)
        with self.assertRaises(ValueError):
            supported_answer('What color is the bag Maya carries?','Not blue','Maya carries a blue bag but does not wear red.','Maya carries a blue bag but does not wear red.')
        for quote in ("Maya doesn't carry a blue bag.", 'Maya carries a blue bag but she does not carry a blue bag.'):
            with self.subTest(quote=quote),self.assertRaises(ValueError):
                supported_answer('What color is the bag Maya carries?','Blue',quote,quote)

    def test_number_and_entity_cannot_be_borrowed_from_another_fact(self):
        for answer in ('Two blue bags','Three blue bags','Alex carries a blue bag'):
            with self.subTest(answer=answer),self.assertRaises(ValueError):
                supported_answer('What does Maya carry?',answer,'Maya carries one blue bag and two red umbrellas.','Maya carries one blue bag and two red umbrellas.')
        with self.assertRaises(ValueError):
            supported_answer('What color is the bag Alex carries?','Blue','Maya carries a blue bag.','Maya carries a blue bag.')

    def test_quote_membership_both_sides_stays_mandatory(self):
        for key,category in [('source_quote','EVIDENCE_NOT_IN_SOURCE'),('passage_quote','EVIDENCE_NOT_IN_PASSAGE')]:
            data=output();data['questions'][0]['evidence'][key]='Absent quote'
            with self.subTest(key=key),self.assertRaises(ValueError) as caught:
                parse_exercise(data,'reading','B1',SOURCE,'standard')
            self.assertEqual(caught.exception.diagnostic_category,category)

    def test_cause_and_direct_inference_remain_grounded(self):
        for i in (3,4):
            data=rows([i]);_,_,pool=candidate_pool(data,'reading','B1',MATERIAL,'standard')
            self.assertEqual(len(pool),1)
        with self.assertRaises(ValueError):
            supported_answer('Why does rain help flowers?','Rain prevents all diseases.','Rain helps the flowers grow.','Rain helps the flowers grow.')

    def test_named_vocabulary_target_must_occur_in_passage(self):
        data=output();data['questions'][2]['question']="What does 'silent' mean in Maya's passage?"
        with self.assertRaises(ValueError):parse_exercise(data,'reading','B1',SOURCE,'standard')

    def test_missing_type_requests_redundancy_only_for_that_type(self):
        messages=generation_messages(SOURCE,'B1','reading',[],[],3,['inference'])
        self.assertIn('up to 10 QUESTION CANDIDATES',messages[0]['content'])
        self.assertIn('"inference": 10',messages[0]['content'])
        self.assertIn('requested question types ONLY: inference',messages[0]['content'])
        self.assertIn('answer_support',messages[0]['content'])
        self.assertIn('exact cited text',messages[0]['content'])

    def test_topup_cannot_replace_displayed_passage_or_add_missing_facts(self):
        first=rows([0,1]);second=rows([2,3,4]);second['passage']='A replaced unrelated passage.'
        result,failure,_,_=self.generate([first,second])
        self.assertIsNone(failure);self.assertEqual(result.passage,MATERIAL)
        missing=rows([2,3,4]);missing['passage']='Maya lives on Mars.'
        for row in missing['questions']:row['evidence']['passage_quote']='Maya lives on Mars.'
        _,failure,_,trace=self.generate([first,missing,missing])
        self.assertIsInstance(failure,ValueError)
        self.assertEqual(trace['attempts'][1]['rejections'],{'INVALID_REFERENCE':3})

    def test_listening_uses_same_scoped_missing_type_contract(self):
        first=rows([0,1]);second=rows([2,3,4])
        for data in (first,second):data['script']=data.pop('passage')
        result,failure,create,_=self.generate([first,second],skill='listening')
        self.assertIsNone(failure);self.assertEqual(len(result.questions),5)
        self.assertEqual(result.script,MATERIAL);self.assertEqual(create.await_count,3)

if __name__=='__main__':unittest.main()
