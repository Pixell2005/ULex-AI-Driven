from outbound_test_support import without_outbound
"""Strict score representations, fixed repair, and unchanged non-Speaking behavior."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from app.core import evaluation_diagnostics as diag
from app.services import speaking_feedback as feedback, learning_review as review
import test_speaking_feedback_contract as contract
import test_speaking_s3 as fixtures

ROOT=Path(__file__).resolve().parents[2]
INVALID=[75.0,75.5,'75','75%',True,False,None,-1,101,'Good']
def example(scores=(75,75,75,75),advisory=75):
    data=contract.good(issue=True);data['score']=advisory
    data['score_breakdown']=dict(zip(review.CRITERIA,scores))
    for row in data['criteria_reviews']:row['score']=data['score_breakdown'][row['criterion']]
    return data

class ParserTests(unittest.TestCase):
    def test_valid_integer_zero_hundred_normal(self):
        for value in [0,100,75]:
            data=example((value,)*4,advisory=value)
            self.assertIsNotNone(feedback.parse(data,contract.LEARNER))

    def test_each_invalid_overall_representation(self):
        for value in INVALID:
            with self.subTest(type=type(value).__name__):
                data=example();data['score']=value
                with self.assertRaises(review.SpeakingScoreInvalid) as error:feedback.parse(data,contract.LEARNER)
                self.assertEqual(error.exception.category,'FEEDBACK_OVERALL_SCORE_INVALID')
                self.assertEqual(str(error.exception),'Invalid evaluation score.')

    def test_each_invalid_criterion_representation(self):
        for value in INVALID:
            data=example();data['criteria_reviews'][1]['score']=value
            with self.assertRaises(review.SpeakingScoreInvalid) as error:feedback.parse(data,contract.LEARNER)
            self.assertEqual(error.exception.category,'FEEDBACK_CRITERION_SCORE_INVALID')

    def test_each_invalid_breakdown_representation(self):
        for value in INVALID:
            data=example();data['score_breakdown']['grammar']=value
            with self.assertRaises(review.SpeakingScoreInvalid) as error:feedback.parse(data,contract.LEARNER)
            self.assertEqual(error.exception.category,'FEEDBACK_BREAKDOWN_SCORE_INVALID')

    def test_missing_required_scores_are_not_implicitly_zero(self):
        for field in ['overall','criterion','breakdown']:
            data=example()
            if field=='overall':data.pop('score')
            elif field=='criterion':data['criteria_reviews'][0].pop('score')
            else:data['score_breakdown']['content']=None
            with self.assertRaises(review.SpeakingScoreInvalid):feedback.parse(data,contract.LEARNER)

    def test_valid_integers_mismatch_is_separate(self):
        data=example();data['criteria_reviews'][0]['score']=74
        with self.assertRaisesRegex(ValueError,'Criterion score mismatch') as error:feedback.parse(data,contract.LEARNER)
        self.assertNotIsInstance(error.exception,review.SpeakingScoreInvalid)
        token=diag._current.set({'stages':[]})
        try:
            diag.failure(error.exception,'FEEDBACK_PARSE')
            self.assertEqual(diag._current.get()['category'],'FEEDBACK_CRITERION_SCORE_MISMATCH')
        finally:diag._current.reset(token)

    def test_advisory_mismatch_remains_valid_and_informational(self):
        for advisory in [0,100]:self.assertIsNotNone(feedback.parse(example(advisory=advisory),contract.LEARNER))

    def test_no_issue_and_acoustic_integrity_still_strict(self):
        with self.assertRaisesRegex(ValueError,'without an issue'):feedback.parse(contract.bad(),contract.LEARNER)
        data=example();data['feedback']='Your pronunciation is excellent.'
        with self.assertRaisesRegex(ValueError,'audio assessment'):feedback.parse(data,contract.LEARNER)

class RouteTests(unittest.TestCase):
    def setUp(self):
        self.fixture=contract.RouteTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)

    def test_fixed_score_repair_reaches_verifier_saves_same_session_once(self):
        bad=example();bad['score']=75.0
        response,calls=self.fixture.run_case([bad,example(),fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);self.assertEqual(response.json()['score'],75)
        self.assertEqual(calls.await_count,3);self.assertEqual(self.fixture.persist.call_count,1)
        first,second=self.fixture.fixture.traces[-1]['attempts']
        self.assertEqual(first['category'],'FEEDBACK_OVERALL_SCORE_INVALID');self.assertFalse(first['verifier_started'])
        self.assertTrue(second['feedback_parsed']);self.assertTrue(second['verifier_started']);self.assertTrue(second['semantic_accepted'])
        repair=calls.await_args_list[1].kwargs['messages'][-1]['content']
        self.assertIn('SCORES_MUST_BE_INTEGER_0_100',repair);self.assertIn('JSON integer',repair)
        self.assertNotIn('Invalid evaluation score.',repair);self.assertNotIn(contract.LEARNER,repair)
        self.assertEqual(self.fixture.fixture.run_evaluation().status_code,200);self.assertEqual(self.fixture.persist.call_count,1)

    def test_two_invalid_attempts_no_verifier_or_persistence(self):
        bad=example();bad['score_breakdown']['grammar']='75%'
        response,calls=self.fixture.run_case([bad,bad])
        self.assertEqual(response.status_code,422);self.assertEqual(calls.await_count,2);self.fixture.persist.assert_not_called()
        for attempt in self.fixture.fixture.traces[-1]['attempts']:
            self.assertEqual(attempt['category'],'FEEDBACK_BREAKDOWN_SCORE_INVALID');self.assertFalse(attempt['verifier_started'])

    def test_matching_repair_is_distinct(self):
        bad=example();bad['criteria_reviews'][0]['score']=74
        response,calls=self.fixture.run_case([bad,example(),fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200)
        repair=calls.await_args_list[1].kwargs['messages'][-1]['content']
        self.assertIn('CRITERION_SCORES_MUST_MATCH_BREAKDOWN',repair)
        self.assertEqual(self.fixture.fixture.traces[-1]['attempts'][0]['category'],'FEEDBACK_CRITERION_SCORE_MISMATCH')

    def test_corrected_integers_still_need_semantic_acceptance(self):
        bad=example();bad['score']=None
        rejection=fixtures.decision('feedback','scores_calibrated','SCORE_MISMATCH')
        response,calls=self.fixture.run_case([bad,example(),rejection])
        self.assertEqual(response.status_code,422);self.assertEqual(calls.await_count,3);self.fixture.persist.assert_not_called()
        self.assertTrue(self.fixture.fixture.traces[-1]['attempts'][1]['verifier_verdict_valid'])
        self.assertFalse(self.fixture.fixture.traces[-1]['attempts'][1]['semantic_accepted'])

    def test_server_mean_half_up_ignores_valid_provider_advisory_total(self):
        response,_=self.fixture.run_case([example(scores=(0,0,0,2),advisory=100),fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);self.assertEqual(response.json()['score'],1)

    def test_disabled_or_broken_diagnostics_do_not_disable_score_repair(self):
        for options in [{'enabled':False},{'broken_sink':True}]:
            # Fresh instance so each case exercises first completion.
            fixture=contract.RouteTests();fixture.setUp()
            try:
                bad=example();bad['criteria_reviews'][0]['score']=75.0
                response,calls=fixture.run_case([bad,example(),fixtures.decision('feedback')],**options)
                self.assertEqual(response.status_code,200)
                self.assertIn('SCORES_MUST_BE_INTEGER_0_100',calls.await_args_list[1].kwargs['messages'][-1]['content'])
            finally:fixture.doCleanups()

    def test_diagnostics_never_record_score_values_or_content(self):
        bad=example();bad['score']='PRIVATE_SCORE_SENTINEL'
        response,_=self.fixture.run_case([bad,bad]);self.assertEqual(response.status_code,422)
        serialized=json.dumps(self.fixture.fixture.traces)
        for value in ['PRIVATE_SCORE_SENTINEL',contract.LEARNER,contract.MODEL,'75%']:self.assertNotIn(value,serialized)
        for attempt in self.fixture.fixture.traces[-1]['attempts']:self.assertNotIn('score',attempt)

    def test_evaluator_stays_json_object_with_explicit_numeric_contract(self):
        response,calls=self.fixture.run_case([example(),fixtures.decision('feedback')]);self.assertEqual(response.status_code,200)
        request=calls.await_args_list[0].kwargs
        self.assertEqual(request['response_format'],__import__('app.services.speaking_semantics',fromlist=['evaluation_response_format']).evaluation_response_format())
        system=request['messages'][0]['content']
        for text in ['JSON integer','No decimals','percentages','booleans','null','SAME assessment']:self.assertIn(text,system)
        payload=json.loads(request['messages'][1]['content']);self.assertEqual(payload['transcript'],contract.LEARNER)

class PreservationTests(unittest.TestCase):
    def test_only_score_contract_diagnostic_scope_changes(self):
        allowed={'backend/app/routes/ai.py','backend/app/routes/evaluate.py','backend/app/routes/speaking_pending.py','backend/app/routes/transcribe.py','backend/app/services/speaking_state.py','frontend/src/lib/speaking-pending.ts','frontend/src/pages/student/Exercise.tsx','frontend/src/pages/student/GeneratePractice.tsx','backend/app/services/speaking_semantics.py','backend/app/main.py','backend/app/services/learning_review.py','backend/app/services/speaking_feedback.py','backend/app/core/evaluation_diagnostics.py'}
        # Current task's source edits are authorized; other paths remain frozen.
        allowed.update({'backend/app/services/speaking_generation.py','backend/app/services/speaking_source.py',
            'frontend/src/components/layout/AppShell.tsx'})
        before=json.loads((ROOT/'docs/speaking-score-baseline.json').read_text())
        for name,digest in before.items():
            if name not in allowed:self.assertEqual(hashlib.sha256(without_outbound(name,(ROOT/name).read_bytes())).hexdigest(),digest,name)

    def test_all_other_review_functions_and_non_speaking_acceptance_unchanged(self):
        original=(ROOT/'docs/speaking-score-parser-entry.py').read_text(encoding='utf-8')
        from writing_v3_test_support import before_v3
        name='backend/app/services/learning_review.py'
        current=before_v3(name,(ROOT/name).read_bytes()).decode().replace('\r\n','\n')
        def funcs(text):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)}
        old,new=funcs(original),funcs(current)
        # Approved Writing v2 adds only an early saved-review dispatch. Compare
        # the actual remaining v1 reader, rather than skipping its preservation.
        reader=next(n for n in ast.parse(current).body if isinstance(n,ast.FunctionDef) and n.name=='stored_review')
        self.assertIsInstance(reader.body[1],ast.If)
        self.assertIn('valid_saved',ast.dump(reader.body[1]))
        reader.body.pop(1)
        new['stored_review']=ast.dump(reader,include_attributes=False)
        for name in old:
            if name!='parse_corrective_feedback':self.assertEqual(old[name],new[name],name)
        namespace={};exec(compile(original,'<entry-parser>','exec'),namespace)
        from test_phase16f2_review import feedback as writing_feedback, ANSWER
        for speaking in [False,True]:
            for value in [0,75,100,*INVALID]:
                data=writing_feedback();data['score']=value
                outcomes=[]
                for function in [namespace['parse_corrective_feedback'],review.parse_corrective_feedback]:
                    try:outcomes.append(('return',function(copy.deepcopy(data),ANSWER,speaking)))
                    except ValueError as error:outcomes.append(('error',type(error).__name__,str(error)))
                self.assertEqual(outcomes[0],outcomes[1])
