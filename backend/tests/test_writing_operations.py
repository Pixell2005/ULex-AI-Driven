"""Direct current-production tests; no historical adapters or provider traffic."""
import copy
import json
import unittest
from app.services import writing_corrections as operations, learning_review, openai_service
from test_phase16f2_review import feedback
import test_writing_diagnostics as harness


def case(original='The lesson start early every day.', corrected='The lesson starts early every day.',
         kind='PRESENT_AGREEMENT', old='start', new='starts', occurrence=0):
    data=feedback();data['improved_version']=None
    for row in data['criteria_reviews']:
        row.update(issue=None,evidence_from_student_answer=None,correction=None,improved_example=None,correction_operation=None)
    row=data['criteria_reviews'][1];start=original.index(old)
    row.update(issue='A bounded grammar error.',evidence_from_student_answer=original,correction=corrected,
        improved_example=corrected,explanation='Use '+new+' for subject agreement, base auxiliary, destination or article.',
        correction_operation=dict(original=original,occurrence=occurrence,start=start,end=start+len(old),replacement=new,kind=kind))
    return data


def parse(data,answer):
    return learning_review.parse_corrective_feedback(data,answer,False,structured_writing=True)


class OperationTests(unittest.TestCase):
    def test_valid_reviewed_operation_families(self):
        for original,corrected,kind,old,new in [
            ('The lesson start early every day.','The lesson starts early every day.','PRESENT_AGREEMENT','start','starts'),
            ('She study daily.','She studies daily.','PRESENT_AGREEMENT','study','studies'),
            ('They plays every morning.','They play every morning.','PRESENT_AGREEMENT','plays','play'),
            ('She does works daily.','She does work daily.','AUXILIARY_BASE','works','work'),
            ('I can speaks English.','I can speak English.','AUXILIARY_BASE','speaks','speak'),
            ('I can speaks 2 languages at 7 AM.','I can speak 2 languages at 7 AM.','AUXILIARY_BASE','speaks','speak'),
            ('They did cooked dinner.','They did cook dinner.','AUXILIARY_BASE','cooked','cook'),
            ('She does not works daily.','She does not work daily.','AUXILIARY_BASE','works','work'),
            ('I go campus every morning.','I go to campus every morning.','DESTINATION_TO','','to '),
            ('I read book.','I read a book.','SINGULAR_ARTICLE','','a '),
        ]:
            with self.subTest(original=original):
                data=case(original,corrected,kind,old,new)
                if not old:
                    noun='campus' if kind=='DESTINATION_TO' else 'book'
                    op=data['criteria_reviews'][1]['correction_operation'];op['start']=op['end']=original.index(noun)
                result=parse(data,original)
                self.assertEqual(result['criteria_reviews'][1]['correction'],corrected)
                self.assertEqual(len(result['criteria_reviews']),4);self.assertEqual(result['version'],1)
                self.assertNotIn('correction_operation',json.dumps(result))
                self.assertIsNotNone(learning_review.stored_review(result))

    def test_invalid_ambiguous_and_invented_operations(self):
        for original,corrected,kind,old,new in [
            ('She starts early every day.','She start early every day.','PRESENT_AGREEMENT','starts','start'),
            ('She study daily.','He studies daily.','PRESENT_AGREEMENT','study','studies'),
            ('She study daily.','She studies every night.','PRESENT_AGREEMENT','study','studies'),
            ('I can speak English.','I can speaks English.','AUXILIARY_BASE','speak','speaks'),
            ('I can speaks 2 languages.','I can speak 3 languages.','AUXILIARY_BASE','speaks','speak'),
            ('She does not works daily.','She does work daily.','AUXILIARY_BASE','works','work'),
            ('I work daily.','I worked daily.','PRESENT_AGREEMENT','work','worked'),
            ('She dance daily.','She dances daily.','PRESENT_AGREEMENT','dance','dances'),
            ('Anna helps Ben.','Ben helps Anna.','PRESENT_AGREEMENT','Anna','Ben'),
            ('She likes tea.','He likes tea.','PRESENT_AGREEMENT','She','He'),
            ('She study daily.','She learns daily.','PRESENT_AGREEMENT','study','learns'),
            ('She study daily in 2020.','She studies daily in 2020.','PRESENT_AGREEMENT','study','studies'),
            ('I go home.','I go to home.','DESTINATION_TO','','to '),
            ('I drink water.','I drink a water.','SINGULAR_ARTICLE','','a '),
        ]:
            with self.subTest(original=original):
                with self.assertRaises(operations.InvalidOperation):parse(case(original,corrected,kind,old,new),original)

    def test_offsets_occurrences_and_unicode(self):
        data=case();original=data['criteria_reviews'][1]['evidence_from_student_answer'];answer='An emoji 😀 is visible. '+original+' '+original
        self.assertEqual(parse(data,answer)['criteria_reviews'][1]['correction'],data['criteria_reviews'][1]['correction'])
        data['criteria_reviews'][1]['correction_operation']['occurrence']=1;parse(data,answer)
        for changes in [dict(occurrence=2),dict(occurrence=True),dict(occurrence=None),dict(start=-1),dict(end=999),
                        dict(start=True),dict(start=12.0),dict(start=18,end=2),dict(kind='ARBITRARY'),dict(replacement='starts elsewhere')]:
            bad=copy.deepcopy(data);bad['criteria_reviews'][1]['correction_operation'].update(changes)
            with self.assertRaises(operations.InvalidOperation):parse(bad,answer)
        bad=copy.deepcopy(data);del bad['criteria_reviews'][1]['correction_operation']['occurrence']
        with self.assertRaises(operations.InvalidOperation):parse(bad,answer)
        # Code-point indexing within a Unicode-containing authoritative quote.
        text='She study café topics every day.';data=case(text,text.replace('study','studies'),old='study',new='studies')
        parse(data,text)
        with self.assertRaises(ValueError):parse(data,'A different answer.')

    def test_explanation_example_and_legacy_live_boundary(self):
        for field,value in [('explanation','Keep learning.'),('improved_example','She starts elsewhere.'),('correction','A broad rewrite.')]:
            data=case();data['criteria_reviews'][1][field]=value
            with self.assertRaises(operations.InvalidOperation):parse(data,'The lesson start early every day.')
        legacy=feedback()
        for row in legacy['criteria_reviews']:row.pop('correction_operation')
        with self.assertRaises(operations.InvalidOperation):parse(legacy,harness.ANSWER)
        old=learning_review.parse_corrective_feedback(feedback(),harness.ANSWER,False)
        self.assertIsNotNone(learning_review.stored_review(old))

    def test_correct_no_issue_and_unmodified_speaking_parser(self):
        data=case()
        for row in data['criteria_reviews']:row.update(issue=None,evidence_from_student_answer=None,correction=None,improved_example=None,correction_operation=None)
        result=parse(data,'I study every day.');self.assertTrue(all(r['issue'] is None for r in result['criteria_reviews']))
        # Existing Speaking parser ignores the internal Writing representation.
        learning_review.parse_corrective_feedback(feedback(),harness.ANSWER,True)


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_first_and_targeted_second_attempt(self):
        good=case();answer='The lesson start early every day.'
        result,_,calls=await harness.ServiceTests().run_evaluation([good],answer=answer)
        self.assertIsInstance(result,openai_service.EvaluationResult);self.assertEqual(result.score,70);self.assertEqual(len(calls),1)
        bad=copy.deepcopy(good);bad['criteria_reviews'][1]['correction_operation']['start']=-1
        result,trace,calls=await harness.ServiceTests().run_evaluation([bad,good],answer=answer)
        self.assertIsInstance(result,openai_service.EvaluationResult);self.assertEqual(len(calls),2)
        repair=calls[1]['messages'][-1]['content']
        for word in ['grammar','PRESENT_AGREEMENT','OFFSET',operations.CONTRACT]:self.assertIn(word,repair)
        self.assertNotIn(answer,repair)
        self.assertEqual(calls[0]['messages'][:2],calls[1]['messages'][:2])
        for call in calls:self.assertEqual(call['max_completion_tokens'],8000)
        self.assertNotIn(answer,json.dumps(trace));self.assertEqual(trace['attempts'][0]['operation_reason'],'OFFSET')

    async def test_two_failures_and_no_provider_for_parser(self):
        bad=case();bad['criteria_reviews'][1]['correction_operation']['replacement']='travel'
        result,_,calls=await harness.ServiceTests().run_evaluation([bad,bad],answer='The lesson start early every day.')
        self.assertIsInstance(result,ValueError);self.assertEqual(len(calls),2)


class RouteTests(unittest.TestCase):
    def test_invalid_operation_never_completes(self):
        fixture=harness.RouteTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        bad=feedback();bad['criteria_reviews'][1]['correction_operation']['start']=-1
        response,_,update,create=fixture.run_case([bad,bad])
        self.assertEqual(response.status_code,422);self.assertEqual(create.await_count,2);update.assert_not_called()


if __name__=='__main__':unittest.main()
