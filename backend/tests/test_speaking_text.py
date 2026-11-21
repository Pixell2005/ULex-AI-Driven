from final_stabilization_test_support import historical_inventory
from writing_diag_test_support import without_writing_diag
from writing_diag_test_support import historical_writing_file
"""Typed feedback text locations, safe fixed repairs, unchanged other skills."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import unittest
from app.services import learning_review as review, speaking_feedback as feedback
from app.core import evaluation_diagnostics as diag
import test_speaking_feedback_contract as contract
import test_speaking_s3 as fixtures

FIELDS=review.SPEAKING_TEXT_FIELDS


def candidate(field=None,value='',missing=False):
    data=contract.good(issue=True)
    target=data if field in {'feedback','strengths','improvements','improved_version'} else data['criteria_reviews'][1]
    if field:
        if missing:target.pop(field,None)
        else:target[field]=[value] if field in {'strengths','improvements'} else value
    return data


class ParserTests(unittest.TestCase):
    def invalid(self,field,value='',missing=False):
        with self.assertRaises(review.SpeakingFeedbackTextInvalid) as failed:
            feedback.parse(candidate(field,value,missing),contract.LEARNER)
        error=failed.exception
        self.assertEqual(error.category,FIELDS[field]);self.assertEqual(str(error),'Invalid corrective feedback text.')
        self.assertEqual(vars(error),{'category':FIELDS[field]})
        token=diag._current.set({'stages':[]})
        try:
            diag.failure(error,'FEEDBACK_PARSE');self.assertEqual(diag._current.get()['category'],FIELDS[field])
        finally:diag._current.reset(token)

    def test_empty_arrays_valid_empty_items_rejected(self):
        data=candidate();data['strengths']=[];data['improvements']=[]
        self.assertIsNotNone(feedback.parse(data,contract.LEARNER))
        for field in ['strengths','improvements']:self.invalid(field)

    def test_all_eleven_text_locations_reject_empty_whitespace_and_bad_types(self):
        for field in FIELDS:
            for value in ['', '  \n\t',False,23,[],{}]:
                with self.subTest(field=field,value_type=type(value).__name__):self.invalid(field,value)

    def test_required_fields_missing_or_null_have_fixed_category(self):
        for field in ['feedback','what_was_good','explanation','practice_tip','improved_version']:
            with self.subTest(field=field):self.invalid(field,None);self.invalid(field,missing=True)

    def test_nullable_fields_use_null_not_empty_and_no_fake_issue(self):
        data=contract.good(issue=False)
        parsed=feedback.parse(data,contract.LEARNER)
        for row in parsed['criteria_reviews']:
            for field in ['issue','evidence_from_student_answer','correction','improved_example']:self.assertIsNone(row[field])
        for field in ['issue','evidence_from_student_answer','correction','improved_example']:self.invalid(field,'')
        data['criteria_reviews'][0]['correction']='A fabricated correction.'
        with self.assertRaisesRegex(ValueError,'without an issue'):feedback.parse(data,contract.LEARNER)

    def test_length_limits_remain_fail_closed_and_field_specific(self):
        limits={'feedback':500,'strengths':1500,'improvements':1500,'what_was_good':500,'issue':500,'correction':500,'explanation':500,'improved_example':500,'practice_tip':500,'improved_version':900}
        for field,limit in limits.items():
            with self.subTest(field=field):
                self.assertIsNotNone(feedback.parse(candidate(field,'x'*limit),contract.LEARNER))
                self.invalid(field,'x'*(limit+1))
        self.invalid('evidence_from_student_answer','x'*1501)
        # The 250-character quote rule retains its separate exact-quote category.
        data=candidate('evidence_from_student_answer','x'*251)
        with self.assertRaisesRegex(ValueError,'exact short student fragment') as failed:feedback.parse(data,'x'*251)
        self.assertNotIsInstance(failed.exception,review.SpeakingFeedbackTextInvalid)

    def test_quote_and_no_issue_contracts_unchanged(self):
        self.assertIsNotNone(feedback.parse(candidate(),contract.LEARNER))
        data=candidate('evidence_from_student_answer','I water my plants every morning.')
        with self.assertRaisesRegex(ValueError,'exact short student fragment'):feedback.parse(data,contract.LEARNER)

    def test_exception_and_diagnostic_reject_unknown_categories(self):
        error=review.SpeakingFeedbackTextInvalid('PRIVATE_PROVIDER_SENTINEL')
        self.assertEqual(error.category,'FEEDBACK_TEXT_INVALID');self.assertNotIn('PRIVATE',str(error));self.assertNotIn('PRIVATE',repr(vars(error)))
        token=diag._current.set({'stages':[]})
        try:
            diag.observe(category='PRIVATE_PROVIDER_SENTINEL',feedback='PRIVATE_PROVIDER_SENTINEL')
            self.assertNotIn('PRIVATE',json.dumps(diag._current.get()))
        finally:diag._current.reset(token)
        self.assertEqual(set(FIELDS.values()),set(diag.TEXT_CATEGORIES));self.assertEqual(set(FIELDS.values()),set(feedback.TEXT_FIELD_REPAIRS))

    def test_writing_and_legacy_parser_behavior_unchanged(self):
        root=Path(__file__).resolve().parents[2]
        namespace={}
        exec(compile((root/'docs/speaking-text-before-learning_review.py.txt').read_text(encoding='utf-8'),'before-learning-review','exec'),namespace)
        original=namespace['parse_corrective_feedback']
        valid=contract.good(issue=False);valid['improved_version']=contract.LEARNER
        values=[valid]
        for field in FIELDS:
            for invalid in ['',False,'x'*1501]:
                data=copy.deepcopy(valid)
                if field in {'feedback','improved_version'}:data[field]=invalid
                elif field in {'strengths','improvements'}:data[field]=[invalid]
                else:data['criteria_reviews'][1][field]=invalid
                values.append(data)
        data=copy.deepcopy(valid);data['improved_version']=None;values.append(data)
        def outcome(fn,data,speaking):
            try:return ('value',fn(copy.deepcopy(data),contract.LEARNER,speaking))
            except ValueError as error:return ('error',type(error).__name__,str(error))
        for speaking in [False,True]:
            for data in values:self.assertEqual(outcome(original,data,speaking),outcome(review.parse_corrective_feedback,data,speaking))


class RouteTests(unittest.TestCase):
    def fixture(self):
        value=contract.RouteTests();value.setUp();self.addCleanup(value.doCleanups);return value

    def test_each_text_field_gets_fixed_repair_then_verifier(self):
        for field in FIELDS:
            with self.subTest(field=field):
                fixture=self.fixture()
                response,calls=fixture.run_case([candidate(field),candidate(),fixtures.decision('feedback')])
                self.assertEqual(response.status_code,200);self.assertEqual(calls.await_count,3);self.assertEqual(fixture.persist.call_count,1)
                first,second=fixture.fixture.traces[-1]['attempts']
                self.assertEqual(first['category'],FIELDS[field]);self.assertFalse(first['verifier_started'])
                self.assertTrue(second['feedback_parsed']);self.assertTrue(second['verifier_started']);self.assertTrue(second['semantic_accepted'])
                repair=calls.await_args_list[1].kwargs['messages'][-1]['content']
                self.assertIn('TEXT_FIELDS_MUST_BE_NON_EMPTY_AND_TYPED',repair)
                self.assertIn(feedback.TEXT_FIELD_REPAIRS[FIELDS[field]],repair)
                self.assertNotIn(contract.LEARNER,repair);self.assertNotIn('Invalid corrective feedback text.',repair)
                self.assertEqual(json.loads(calls.await_args_list[1].kwargs['messages'][1]['content'])['transcript'],contract.LEARNER)
                fixture.doCleanups()

    def test_repeated_text_failure_safe_422_no_verifier_or_persistence_private_metadata(self):
        fixture=self.fixture();bad=candidate('strengths','PRIVATE_PROVIDER_SENTINEL')
        bad['strengths'].append('')
        response,calls=fixture.run_case([bad,bad])
        self.assertEqual(response.status_code,422);self.assertEqual(calls.await_count,2);fixture.persist.assert_not_called()
        for attempt in fixture.fixture.traces[-1]['attempts']:
            self.assertEqual(attempt['category'],'FEEDBACK_STRENGTH_INVALID');self.assertFalse(attempt['verifier_started'])
        for private in ['PRIVATE_PROVIDER_SENTINEL',contract.LEARNER,contract.MODEL]:
            self.assertNotIn(private,json.dumps(fixture.fixture.traces[-1]));self.assertNotIn(private,response.text)
            self.assertNotIn(private,calls.await_args_list[1].kwargs['messages'][-1]['content'])

    def test_no_issue_empty_lists_and_required_honest_text_reach_verifier(self):
        fixture=self.fixture();data=contract.good(issue=False);data['strengths']=[];data['improvements']=[]
        response,calls=fixture.run_case([data,fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);self.assertEqual(calls.await_count,2)
        system=calls.await_args_list[0].kwargs['messages'][0]['content']
        self.assertIn(feedback.TEXT_CONTRACT,system);self.assertIn('if none use [], NEVER [',system)

    def test_valid_text_still_requires_strict_verifier(self):
        fixture=self.fixture();rejected=fixtures.decision('feedback','no_invented_error','INVENTED_ERROR')
        response,calls=fixture.run_case([candidate('issue'),candidate(),rejected])
        self.assertEqual(response.status_code,422);self.assertEqual(calls.await_count,3);fixture.persist.assert_not_called()

    def test_repair_works_with_disabled_diagnostics_and_broken_sink(self):
        for options in [{'enabled':False},{'broken_sink':True}]:
            fixture=self.fixture()
            response,calls=fixture.run_case([candidate('improved_version',None),candidate(),fixtures.decision('feedback')],**options)
            self.assertEqual(response.status_code,200)
            self.assertIn('IMPROVED_VERSION_REQUIRED_NON_EMPTY',calls.await_args_list[1].kwargs['messages'][-1]['content'])
            fixture.doCleanups()


class PreservationTests(unittest.TestCase):
    def test_only_three_approved_production_files_changed(self):
        root=Path(__file__).resolve().parents[2];before=json.loads((root/'docs/speaking-text-baseline.json').read_text())
        now={p.relative_to(root).as_posix():hashlib.sha256(without_writing_diag(p.relative_to(root).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (root/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts and historical_writing_file(p)}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},{'backend/app/services/learning_review.py','backend/app/services/speaking_feedback.py','backend/app/core/evaluation_diagnostics.py'})
        old=ast.parse((root/'docs/speaking-text-before-speaking_feedback.py.txt').read_text());new=ast.parse((root/'backend/app/services/speaking_feedback.py').read_text())
        def constants(tree):return [ast.dump(n) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in {'RUBRIC','BANDS','NO_ISSUE_CONTRACT','CORRECTION_REPAIR','QUOTE_CONTRACT','QUOTE_REPAIR','SCORE_CONTRACT','SCORE_REPAIR','SCORE_MATCH_REPAIR'} for t in n.targets)]
        self.assertEqual(constants(old),constants(new))
        old_review=ast.parse((root/'docs/speaking-text-before-learning_review.py.txt').read_text(encoding='utf-8'));new_review=ast.parse((root/'backend/app/services/learning_review.py').read_text(encoding='utf-8'))
        def score(tree):return next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='score')
        self.assertEqual(ast.dump(score(old_review)),ast.dump(score(new_review)))
