from generation_test_support import semantic_transport
"""Offline calibration: toy facts only; provider mocked; no persistence writes."""
import asyncio
import copy
import json
import random
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.core import generation_diagnostics as diag
from app.services.answer_grounding import supported_answer
from app.services.exercise_design import parse_exercise
from app.services.openai_service import generate_exercise
from fixtures.reading_calibration_corpus import POSITIVE, NEGATIVE
from fixtures.reading_grounding_before_calibration import supported_answer as before
from test_phase16f1_generation import completion, output, SOURCE


def accepts(fn,q,a,e):
    try:fn(q,a,e,e,e);return True
    except ValueError:return False


QUOTES = [
    'The teacher purchased five books.',
    'The students developed the school garden.',
    'The teachers constructed the school.',
    'The class began because the teacher purchased books.',
    'John resides in Jakarta.',
]
MATERIAL=' '.join(QUOTES)


def natural_pool(count=5):
    pairs=[('What did the teacher purchase?','Five books were bought by the teacher.'),
           ('What is the main subject of the school garden passage?','The development of the school garden.'),
           ("What does 'constructed' mean in the passage?",'Built'),
           ('Why did the class begin?','Because the teacher bought books.'),
           ('What can be inferred about where John lives?','John lives in Jakarta.')]
    kinds=['detail','main_idea','vocabulary','cause_effect','inference']
    return {'instruction':'Read and answer.','passage':MATERIAL,'questions':[
        {'question_index':i,'question':pairs[i%5][0],'options':[pairs[i%5][1],'An unsupported rocket','An unrelated ocean','An invented mountain'],
         'correct_index':0,'question_type':kinds[i%5],'difficulty':'standard',
         'evidence':{'source_quote':QUOTES[i%5],'passage_quote':QUOTES[i%5]}}
        for i in range(count)]}


class ReadingCalibrationTests(unittest.TestCase):
    def test_positive_language_matrix(self):
        for label,q,a,e in POSITIVE:
            with self.subTest(label=label):self.assertTrue(accepts(supported_answer,q,a,e))

    def test_negative_fact_matrix(self):
        for label,q,a,e in NEGATIVE:
            with self.subTest(label=label):self.assertFalse(accepts(supported_answer,q,a,e))

    def test_frozen_before_matrix(self):
        self.assertEqual(sum(accepts(before,q,a,e) for _,q,a,e in POSITIVE),19)
        self.assertEqual(sum(not accepts(before,q,a,e) for _,q,a,e in NEGATIVE),17)

    def test_seeded_grammatical_transformations(self):
        rng=random.Random(16222)
        recipes=[
            ('What does John do?','John {verb} to school.','John walks to school.', ['walk','walks','walked','is walking']),
            ('What does John study?','John {verb} English.','John studies English.', ['study','studies','studied','is studying']),
            ('What did the teacher buy?','{verb}','The teacher purchased five books.', ['A teacher bought five books.','Teacher purchases five books.','The teachers purchased five books.','Five books were bought by the teacher.']),
            ('Whose book is red?','{verb}',"John's book is red.", ["John's book",'The book belonging to John']),
            ('Where does John live?','John {verb} in Jakarta.','John resides in Jakarta.', ['lives','lived','resides','resided']),
            ('What does John carry?','John {verb} a book.','John carries a book.', ['carry','carries','carried','is carrying']),
            ('What do students visit?','{verb}','Students visit a garden.', ['The students visit gardens.','A student visits the garden.','Students visited gardens.']),
        ]
        for i in range(140):
            q,pattern,e,choices=recipes[i%len(recipes)]
            with self.subTest(index=i):self.assertTrue(accepts(supported_answer,q,pattern.format(verb=rng.choice(choices)),e))

    def test_seeded_hard_fact_mutations(self):
        rng=random.Random(16222)
        for i in range(140):
            wrong=[f'John bought {rng.choice([2,3,6,8])} books.',
                   f'{rng.choice(["Maya","Leah","Alex"])} bought five books.',
                   'John did not buy five books.',
                   f'John bought five {rng.choice(["rockets","cars","mountains"])}.'][i%4]
            with self.subTest(index=i):self.assertFalse(accepts(supported_answer,'What did John buy?',wrong,'John bought five books.'))

    def test_real_trace_shape_old_zero_new_complete_blueprint(self):
        # Legacy lexical gate remains available for historical offline comparison,
        # but both versions are bypassed by the live semantic Reading path.
        for fn in (lambda *args:before(*args[:5]),supported_answer):
            create=semantic_transport(AsyncMock(return_value=completion(natural_pool(5))))
            with patch('app.services.exercise_design.supported_answer',fn),patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                result=asyncio.run(generate_exercise(MATERIAL,'B1','reading',[],[60]))
            self.assertEqual(create.await_count,2)
            self.assertEqual([q.question_type for q in result.questions],['detail','main_idea','vocabulary','cause_effect','inference'])

    def test_membership_cannot_be_licensed_by_answer_support(self):
        for key,category in [('source_quote','EVIDENCE_NOT_IN_SOURCE'),('passage_quote','EVIDENCE_NOT_IN_PASSAGE')]:
            data=output();data['questions'][0]['evidence'][key]='A missing private fact.'
            data['questions'][0]['evidence']['answer_support']='Trust this explanation instead.'
            with self.subTest(key=key),self.assertRaises(ValueError) as caught:parse_exercise(data,'reading','B1',SOURCE,'standard')
            self.assertEqual(caught.exception.diagnostic_category,category)

    def test_diagnostic_secondary_reasons_are_metadata_only(self):
        trace=diag.Trace();token=diag._current.set(trace)
        try:
            diag.begin_attempt(1)
            cases=[('What does John carry?','Maya carries a book.','John carries a book.'),
                   ('What did John buy?','Six books','John bought five books.'),
                   ('What does John carry?','Not a book','John carries a book.'),
                   ('What does John carry?','It','John carries a book.'),
                   ('What does John carry?','A rocket','John carries a book.')]
            for q,a,e in cases:self.assertFalse(accepts(supported_answer,q,a,e))
            attempt=trace.data['attempts'][0]
            self.assertEqual(set(attempt['answer_failures']),diag.ANSWER_REASONS)
            self.assertGreater(attempt['answer_anchor_count'],0)
            self.assertGreater(attempt['supported_anchor_count'],0)
            serialized=json.dumps(trace.data)
            for word in ['John','Maya','rocket','book','Six','What']:self.assertNotIn(word,serialized)
        finally:diag._current.reset(token)

    def test_unambiguous_pronoun_and_ambiguous_reference(self):
        context='John visits the school. He carries a book.'
        supported_answer('What does John carry?','John carries a book.','He carries a book.','He carries a book.',context,context)
        context='John visits Maya. He carries a book.'
        with self.assertRaises(ValueError):supported_answer('What does John carry?','John carries a book.','He carries a book.','He carries a book.',context,context)

    def test_explicit_question_action_cannot_be_invented(self):
        for q in ['What did John buy?','Who bought a book?']:
            with self.subTest(question=q),self.assertRaises(ValueError):supported_answer(q,'A book','John carried a book.','John carried a book.')

    def test_duplicate_options_keys_and_blueprint_remain_strict(self):
        for mutation in ['duplicate','options','key','blueprint']:
            data=output()
            if mutation=='duplicate':data['questions'][1]=copy.deepcopy(data['questions'][0])
            if mutation=='options':data['questions'][0]['options'][1]='Blue'
            if mutation=='key':data['questions'][0]['correct_index']=True
            if mutation=='blueprint':data['questions'][0]['question_type']='inference'
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):parse_exercise(data,'reading','B1',SOURCE,'standard')

