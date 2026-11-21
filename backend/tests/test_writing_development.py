"""Writing v2 production parser, live route boundary and saved-review tests.
All task/answer fixtures are synthetic; all provider and persistence IO mocked.
"""
import copy
import ast
import base64
import json
import zlib
import unittest
from unittest.mock import patch
from app.services.learning_review import parse_corrective_feedback, stored_review, REVIEW_KEY
from app.services import writing_development as dev
from app.services.writing_saved_review import UNAVAILABLE
from test_phase16f2_review import feedback, ANSWER
from test_writing_speaking_contract_repair import UNSAFE
import test_writing_diagnostics as harness
from test_phase16_security import SESSION, USER, ACTIVE

QUESTION='Describe your morning routine and explain one reason for an activity.'


def packet():
    data=feedback();data['review_version']=2;data['improved_version']=None
    for row in data['criteria_reviews']:
        row.update(feedback_mode='LOCAL_CORRECTION' if row['issue'] else 'NO_ISSUE',development_kind=None,example_kind=None)
    return data


def developmental(kind='MISSING_DETAIL',evidence=None,example=False):
    data=packet();criterion=dev.DEVELOPMENT[kind][0]
    row=next(r for r in data['criteria_reviews'] if r['criterion']==criterion)
    row.update({k:None for k in dev.CLAIMS})
    row.update(feedback_mode='DEVELOPMENTAL_FEEDBACK',development_kind=kind,
               example_kind='PLACEHOLDER' if example else None,
               evidence_from_student_answer=evidence,correction_operation=None)
    return data


def parse(data,answer=ANSWER):
    return parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=QUESTION)


class ParserTests(unittest.TestCase):
    def test_v1_saved_reader_is_exactly_preserved_after_v2_dispatch(self):
        from architecture_repair_test_support import ROOT, MANIFEST
        name='backend/app/services/learning_review.py'
        before=ast.parse(zlib.decompress(base64.b64decode(MANIFEST['changes'][name]['before_zlib'])))
        from writing_v3_test_support import before_v3
        current=ast.parse(before_v3(name,(ROOT/name).read_bytes()))
        get=lambda tree:next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='stored_review')
        old,new=get(before),get(current)
        self.assertIsInstance(new.body[1],ast.If)
        self.assertIn('valid_saved',ast.dump(new.body[1]))
        new.body.pop(1)
        self.assertEqual(ast.dump(old),ast.dump(new))

    def test_local_no_issue_four_scores_and_exact_task(self):
        result=parse(packet());self.assertEqual(result['version'],2);self.assertEqual(result['skill'],'writing')
        self.assertEqual(result['task_reference'],QUESTION);self.assertEqual(result['answer_word_count'],len(ANSWER.split()))
        self.assertEqual([r['score'] for r in result['criteria_reviews']],[70]*4)
        self.assertEqual(result['criteria_reviews'][1]['correction'],'I go to campus every morning.')
        self.assertEqual(result['criteria_reviews'][0]['feedback_mode'],'NO_ISSUE')
        self.assertIsNotNone(stored_review(result))

    def test_missing_detail_without_invented_quote(self):
        result=parse(developmental());row=result['criteria_reviews'][0]
        self.assertIsNotNone(row['issue']);self.assertIsNone(row['evidence_from_student_answer'])
        self.assertIsNone(row['correction']);self.assertIsNone(row['improved_example'])
        self.assertIn('true for you',row['guidance']);self.assertIsNotNone(stored_review(result))

    def test_each_supported_developmental_focus(self):
        for kind in dev.DEVELOPMENT:
            data=developmental(kind,'English' if kind=='VOCABULARY_REPETITION' else None)
            answer=ANSWER+' I practice English.' if kind=='VOCABULARY_REPETITION' else ANSWER
            with self.subTest(kind=kind):
                result=parse(data,answer);self.assertIsNotNone(stored_review(result))
                row=next(r for r in result['criteria_reviews'] if r['development_kind']==kind)
                self.assertTrue(row['guidance']);self.assertTrue(row['practice_tip'])

    def test_optional_hypothetical_placeholder_is_distinct(self):
        row=parse(developmental(example=True))['criteria_reviews'][0]
        self.assertIn('[your point]',row['hypothetical_example'].lower())
        self.assertIsNone(row['correction']);self.assertIsNone(row['improved_example'])

    def test_invented_quote_and_no_actual_repetition_reject(self):
        for data in [developmental(evidence='I never wrote this.'),developmental('VOCABULARY_REPETITION','English')]:
            with self.assertRaises(ValueError):parse(data)

    def test_factual_changes_cannot_use_developmental_fields(self):
        for name,answer,changed in UNSAFE:
            for field in ['issue','correction','improved_example','explanation','practice_tip','what_was_good','guidance','hypothetical_example']:
                data=developmental();data['criteria_reviews'][0][field]=changed
                with self.subTest(case=name,field=field):
                    with self.assertRaises(ValueError):parse(data,answer)

    def test_grammar_cannot_disguise_as_developmental(self):
        data=developmental();data['criteria_reviews'][0].update(feedback_mode='NO_ISSUE',development_kind=None,example_kind=None,
            what_was_good='Clear ideas.',issue=None,correction=None,improved_example=None,
            explanation='The idea is understandable.',practice_tip='Keep expressing your own ideas.')
        data['criteria_reviews'][1].update(feedback_mode='DEVELOPMENTAL_FEEDBACK',development_kind='MISSING_DETAIL')
        with self.assertRaises(ValueError):parse(data)

    def test_unsupported_local_corrections_still_reject(self):
        for _,answer,changed in UNSAFE:
            data=packet();row=data['criteria_reviews'][1]
            row.update(evidence_from_student_answer=answer,correction=changed,improved_example=changed)
            with self.assertRaises(ValueError):parse(data,answer)

    def test_mode_schema_and_score_mismatch_reject(self):
        for changes in [dict(feedback_mode='UNKNOWN'),dict(feedback_mode=None),dict(development_kind='ORGANIZATION'),
                        dict(score=True),dict(score=101),dict(score=69),dict(example_kind='a fictional activity')]:
            data=developmental();data['criteria_reviews'][0].update(changes)
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):parse(data)
        for key in ['feedback_mode','development_kind','correction_operation']:
            data=developmental();del data['criteria_reviews'][0][key]
            with self.assertRaises(ValueError):parse(data)

    def test_full_answer_factual_rewrite_and_wrong_version_reject(self):
        for value in ['I visit another city.','I study English.']:
            data=developmental();data['improved_version']=value
            with self.assertRaises(ValueError):parse(data)
        for version in [1,3,True,'2']:
            data=packet();data['review_version']=version
            with self.assertRaises(ValueError):parse(data)
        with self.assertRaises(ValueError):parse_corrective_feedback(packet(),ANSWER,False,structured_writing=True)

    def test_v1_parser_and_saved_review_are_unchanged(self):
        old=parse_corrective_feedback(feedback(),ANSWER,False,structured_writing=True)
        self.assertEqual(old['version'],1);self.assertIs(stored_review(old),old)
        self.assertNotIn('feedback_mode',json.dumps(old))

    def test_saved_v2_rejects_fictional_correction_and_corrupt_shape(self):
        saved=parse(developmental(example=True))
        for field,value in [('correction','I met Maria.'),('hypothetical_example','I met Maria.'),('issue','You visited Paris.'),
                            ('guidance','Change Anna to Maria.'),('feedback_mode','NO_ISSUE'),('score',-1)]:
            data=copy.deepcopy(saved);data['criteria_reviews'][0][field]=value
            self.assertIsNone(stored_review(data))
        for field,value in [('skill','speaking'),('version',3),('criteria_reviews',[]),('question_reviews',[])]:
            data=copy.deepcopy(saved);data[field]=value
            self.assertIsNone(stored_review(data))


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_success_initial_and_retry_contract(self):
        bad=developmental();bad['criteria_reviews'][0]['correction']='I invented a fact.'
        result,_,calls=await harness.ServiceTests().run_evaluation([bad,developmental()])
        self.assertNotIsInstance(result,Exception);self.assertEqual(result.review['version'],2)
        self.assertEqual(len(calls),2)
        self.assertIn(dev.CONTRACT,calls[0]['messages'][0]['content'])
        self.assertIn(dev.CONTRACT,calls[1]['messages'][-1]['content'])
        for call in calls:self.assertEqual(call['max_completion_tokens'],8000)

    async def test_two_invalid_attempts_fail_closed(self):
        bad=developmental();bad['criteria_reviews'][0]['correction']='I invented a fact.'
        result,_,calls=await harness.ServiceTests().run_evaluation([bad,bad])
        self.assertIsInstance(result,ValueError);self.assertEqual(len(calls),2)


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.fixture=harness.RouteTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)

    def test_completed_result_and_history_round_trip_v2(self):
        response,_,update,create=self.fixture.run_case([developmental(example=True)])
        self.assertEqual(response.status_code,200);self.assertEqual(create.await_count,1)
        payload=update.call_args.kwargs['data'];saved=payload['answers'][REVIEW_KEY]
        self.assertEqual(saved['version'],2);self.assertIs(stored_review(saved),saved)
        self.assertEqual(payload['writing_text'],ANSWER);self.assertEqual(payload['score'],70)
        self.assertIsNone(response.json()['review']);self.assertIsNone(response.json()['score_breakdown'])
        self.assertEqual(response.json()['score'],payload['score']);self.assertEqual(response.json()['feedback'],UNAVAILABLE)
        self.assertEqual(response.json()['strengths'],[]);self.assertEqual(response.json()['improvements'],[])
        filters=update.call_args.kwargs['filters'];self.assertIsNone(filters['score']);self.assertEqual(filters['student_id'],USER)
        row=dict(id=SESSION,student_id=USER,skill='writing',**payload)
        original=copy.deepcopy(row)
        with patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.evaluate.supabase_get_one',return_value=row),\
             patch('app.routes.evaluate.supabase_update_one') as rewrite,patch.object(harness.service,'_get_client') as regrade:
            history=self.fixture.client.get('/api/ai/review/'+SESSION)
        self.assertEqual(history.status_code,200);self.assertEqual(history.json()['score'],70)
        self.assertIsNone(history.json()['review']);self.assertIsNone(history.json()['score_breakdown'])
        self.assertEqual(history.json()['feedback'],UNAVAILABLE);self.assertEqual(history.json()['strengths'],[]);self.assertEqual(history.json()['improvements'],[])
        self.assertEqual(row,original);self.assertEqual(payload['answers'][REVIEW_KEY],original['answers'][REVIEW_KEY])
        self.assertIs(stored_review(row['answers'][REVIEW_KEY]),saved)
        rewrite.assert_not_called();regrade.assert_not_called();self.assertEqual(create.await_count,1)

    def test_invalid_developmental_feedback_never_persists(self):
        bad=developmental();bad['criteria_reviews'][0]['improved_example']='I visited Paris.'
        response,_,update,create=self.fixture.run_case([bad,bad])
        self.assertEqual(response.status_code,422);self.assertEqual(create.await_count,2);update.assert_not_called()

    def test_history_v1_still_readable(self):
        old=parse_corrective_feedback(feedback(),ANSWER,False,structured_writing=True)
        self.assertIs(stored_review(old),old)
        row=dict(id=SESSION,student_id=USER,skill='writing',score=70,answers={REVIEW_KEY:old})
        row.update(feedback='UNVERIFIED_LEGACY_FEEDBACK',strengths=['UNVERIFIED_LEGACY_STRENGTH'],improvements=['UNVERIFIED_LEGACY_IMPROVEMENT'])
        original=copy.deepcopy(row)
        with patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.evaluate.supabase_get_one',return_value=row),\
             patch('app.routes.evaluate.supabase_update_one') as rewrite,patch.object(harness.service,'_get_client') as regrade:
            history=self.fixture.client.get('/api/ai/review/'+SESSION)
        self.assertEqual(history.status_code,200);self.assertEqual(history.json()['score'],70)
        self.assertIsNone(history.json()['review']);self.assertIsNone(history.json()['score_breakdown'])
        self.assertEqual(history.json()['feedback'],UNAVAILABLE);self.assertEqual(history.json()['strengths'],[]);self.assertEqual(history.json()['improvements'],[])
        self.assertNotIn('UNVERIFIED_LEGACY',history.text)
        self.assertEqual(row,original);self.assertIs(stored_review(row['answers'][REVIEW_KEY]),old)
        rewrite.assert_not_called();regrade.assert_not_called()


if __name__=='__main__':unittest.main()
