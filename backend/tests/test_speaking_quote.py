from final_stabilization_test_support import historical_inventory
from writing_diag_test_support import historical_writing_file
"""Strict quote evidence and bounded fixed repair; invented fixtures only."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import unittest
from speaking_text_test_support import without_speaking_text
from app.services import speaking_feedback as feedback
from app.core import evaluation_diagnostics as diag
import test_speaking_feedback_contract as contract
import test_speaking_s3 as fixtures

TRANSCRIPT="On weekdays, I'm at home. I don't playing video games. I study Monday until Friday."
ORIGINAL="I don't playing video games."
CORRECTED="I don't play video games."


def candidate(quote=ORIGINAL):
    data=contract.good(issue=True)
    data['criteria_reviews'][1].update(evidence_from_student_answer=quote,correction=CORRECTED,improved_example=CORRECTED)
    return data


class ParserTests(unittest.TestCase):
    def assert_quote_invalid(self,quote,transcript=TRANSCRIPT):
        with self.assertRaisesRegex(ValueError,'^Feedback quote is not an exact short student fragment.$') as failed:
            feedback.parse(candidate(quote),transcript)
        token=diag._current.set({'stages':[]})
        try:
            diag.failure(failed.exception,'FEEDBACK_PARSE')
            self.assertEqual(diag._current.get()['category'],'FEEDBACK_QUOTE_INVALID')
        finally:diag._current.reset(token)

    def test_exact_original_and_separate_correction_parse(self):
        review=feedback.parse(candidate(),TRANSCRIPT)
        row=review['criteria_reviews'][1]
        self.assertEqual(row['evidence_from_student_answer'],ORIGINAL)
        self.assertEqual(row['correction'],CORRECTED)
        self.assertNotEqual(row['evidence_from_student_answer'],row['correction'])

    def test_corrected_grammar_used_as_quote_rejected(self): self.assert_quote_invalid(CORRECTED)

    def test_paraphrase_and_joined_nonadjacent_text_rejected(self):
        for quote in ['I avoid playing computer games.',"I'm at home. I study Monday until Friday."]:
            self.assert_quote_invalid(quote)

    def test_exact_contractions_commas_periods_and_capitalization(self):
        for quote in ["On weekdays, I'm at home.",ORIGINAL,'I study Monday until Friday.',"I'm","don't playing"]:
            with self.subTest(quote=quote):
                self.assertEqual(feedback.parse(candidate(quote),TRANSCRIPT)['criteria_reviews'][1]['evidence_from_student_answer'],quote)

    def test_case_punctuation_and_apostrophe_changes_rejected(self):
        for quote in ["i don't playing video games.","I don't, playing video games.","I don’t playing video games.","On weekdays I'm at home."]:
            self.assert_quote_invalid(quote)

    def test_exact_unicode_apostrophe_is_valid(self):
        transcript=TRANSCRIPT.replace("don't",'don’t')
        self.assertIsNotNone(feedback.parse(candidate(ORIGINAL.replace("don't",'don’t')),transcript))

    def test_exact_internal_spaces_and_linebreaks_retained(self):
        for separator in ['  ','\n','\r\n']:
            quote="I don't"+separator+'playing video games.'
            transcript=TRANSCRIPT.replace(ORIGINAL,quote)
            review=feedback.parse(candidate(quote),transcript)
            self.assertEqual(review['criteria_reviews'][1]['evidence_from_student_answer'],quote)
            self.assert_quote_invalid(ORIGINAL,transcript)

    def test_outer_whitespace_already_trimmed_without_internal_fuzzy_matching(self):
        review=feedback.parse(candidate(' \n'+ORIGINAL+'\t '),TRANSCRIPT)
        self.assertEqual(review['criteria_reviews'][1]['evidence_from_student_answer'],ORIGINAL)

    def test_exact_length_boundary(self):
        self.assertIsNotNone(feedback.parse(candidate('a'*250),'a'*251))
        self.assert_quote_invalid('a'*251,'a'*251)

    def test_missing_empty_invalid_type_and_null_issue_evidence_have_distinct_rules(self):
        for quote in ['',123,False,[],{},'a'*1501]:
            with self.assertRaisesRegex(ValueError,'Invalid corrective feedback text'):
                feedback.parse(candidate(quote),TRANSCRIPT)
        data=candidate();del data['criteria_reviews'][1]['evidence_from_student_answer']
        with self.assertRaisesRegex(ValueError,'A correction must be grounded'):feedback.parse(data,TRANSCRIPT)
        with self.assertRaisesRegex(ValueError,'A correction must be grounded'):feedback.parse(candidate(None),TRANSCRIPT)

    def test_no_issue_does_not_require_a_quote_or_fabricated_correction(self):
        data=contract.good(issue=False)
        review=feedback.parse(data,TRANSCRIPT)
        for row in review['criteria_reviews']:
            for key in ['issue','correction','improved_example','evidence_from_student_answer']:self.assertIsNone(row[key])
        data['criteria_reviews'][0]['evidence_from_student_answer']="I'm at home."
        self.assertIsNotNone(feedback.parse(data,TRANSCRIPT))
        data['criteria_reviews'][0]['correction']=CORRECTED
        with self.assertRaisesRegex(ValueError,'without an issue'):feedback.parse(data,TRANSCRIPT)


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.fixture=contract.RouteTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)

    def bad(self):
        data=contract.good(issue=True)
        data['criteria_reviews'][1]['evidence_from_student_answer']='REJECTED_QUOTE_PRIVATE_SENTINEL'
        data['feedback']='PROVIDER_OUTPUT_PRIVATE_SENTINEL'
        return data

    def test_fixed_repair_exact_second_quote_runs_verifier_and_persists_once(self):
        response,calls=self.fixture.run_case([self.bad(),contract.good(issue=True),fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);self.assertEqual(calls.await_count,3)
        self.assertEqual(self.fixture.persist.call_count,1)
        first,second=self.fixture.fixture.traces[-1]['attempts']
        self.assertEqual(first['category'],'FEEDBACK_QUOTE_INVALID');self.assertFalse(first['feedback_parsed']);self.assertFalse(first['verifier_started'])
        self.assertTrue(second['feedback_parsed']);self.assertTrue(second['verifier_started']);self.assertTrue(second['semantic_accepted'])
        repair=calls.await_args_list[1].kwargs['messages'][-1]['content']
        self.assertIn('QUOTE_MUST_BE_EXACT_TRANSCRIPT_SUBSTRING',repair)
        self.assertIn(feedback.QUOTE_CONTRACT,repair)
        for private in ['REJECTED_QUOTE_PRIVATE_SENTINEL','PROVIDER_OUTPUT_PRIVATE_SENTINEL',contract.LEARNER,'Feedback quote is not an exact short student fragment.']:
            self.assertNotIn(private,repair)
        for call in calls.await_args_list[:2]:
            payload=json.loads(call.kwargs['messages'][1]['content'])
            self.assertEqual(payload['transcript'],contract.LEARNER)
        self.assertEqual(self.fixture.fixture.fixture.row['writing_text'],contract.LEARNER)

    def test_both_invalid_keep_safe_422_no_verifier_no_persistence(self):
        response,calls=self.fixture.run_case([self.bad(),self.bad()])
        self.assertEqual(response.status_code,422);self.assertEqual(calls.await_count,2);self.fixture.persist.assert_not_called()
        self.assertIsNone(self.fixture.fixture.fixture.row['score'])
        for attempt in self.fixture.fixture.traces[-1]['attempts']:
            self.assertEqual(attempt['category'],'FEEDBACK_QUOTE_INVALID');self.assertFalse(attempt['verifier_started'])
        for private in ['REJECTED_QUOTE_PRIVATE_SENTINEL','PROVIDER_OUTPUT_PRIVATE_SENTINEL',contract.LEARNER]:self.assertNotIn(private,response.text)

    def test_prompt_schema_explicitly_separates_original_from_correction(self):
        response,calls=self.fixture.run_case([contract.good(issue=True),fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200)
        system=calls.await_args_list[0].kwargs['messages'][0]['content']
        for required in [feedback.QUOTE_CONTRACT,'ONE VERBATIM contiguous ORIGINAL transcript substring','Preserve original grammar','Do not paraphrase','JSON escaping','Do not manufacture an issue']:
            self.assertIn(required,system)

    def test_valid_quote_still_requires_unchanged_strict_verifier(self):
        rejection=fixtures.decision('feedback','no_invented_error','INVENTED_ERROR')
        response,calls=self.fixture.run_case([self.bad(),contract.good(issue=True),rejection])
        self.assertEqual(response.status_code,422);self.assertEqual(calls.await_count,3);self.fixture.persist.assert_not_called()
        self.assertTrue(self.fixture.fixture.traces[-1]['attempts'][1]['verifier_started'])

    def test_repair_independent_of_disabled_diagnostics(self):
        response,calls=self.fixture.run_case([self.bad(),contract.good(issue=True),fixtures.decision('feedback')],enabled=False)
        self.assertEqual(response.status_code,200);self.assertEqual(self.fixture.fixture.traces,[])
        self.assertIn('QUOTE_MUST_BE_EXACT_TRANSCRIPT_SUBSTRING',calls.await_args_list[1].kwargs['messages'][-1]['content'])

    def test_broken_sink_does_not_change_repair_or_result(self):
        response,_=self.fixture.run_case([self.bad(),contract.good(issue=True),fixtures.decision('feedback')],broken_sink=True)
        self.assertEqual(response.status_code,200)

    def test_quote_failure_metadata_contains_no_content(self):
        response,_=self.fixture.run_case([self.bad(),self.bad()]);self.assertEqual(response.status_code,422)
        trace=json.dumps(self.fixture.fixture.traces[-1])
        for private in ['REJECTED_QUOTE_PRIVATE_SENTINEL','PROVIDER_OUTPUT_PRIVATE_SENTINEL',contract.LEARNER,contract.MODEL,self.fixture.fixture.snapshot['task']]:self.assertNotIn(private,trace)
        self.assertIn('FEEDBACK_QUOTE_INVALID',trace)


class PreservationTests(unittest.TestCase):
    def test_production_scope_parser_verifier_score_and_all_other_skills_frozen(self):
        root=Path(__file__).resolve().parents[2];before=json.loads((root/'docs/speaking-quote-baseline.json').read_text())
        now={p.relative_to(root).as_posix():hashlib.sha256(without_speaking_text(p.relative_to(root).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (root/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts and historical_writing_file(p)}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},{'backend/app/services/speaking_feedback.py'})
        old=ast.parse((root/'docs/speaking-quote-before-speaking_feedback.py.txt').read_text());new=ast.parse(without_speaking_text('backend/app/services/speaking_feedback.py',(root/'backend/app/services/speaking_feedback.py').read_bytes()).decode())
        def selected(tree):
            return [ast.dump(n) for n in tree.body if getattr(n,'name',None)=='parse' or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in {'RUBRIC','BANDS','NO_ISSUE_CONTRACT','CORRECTION_REPAIR','SCORE_CONTRACT','SCORE_REPAIR','SCORE_MATCH_REPAIR'} for t in n.targets)]
        self.assertEqual(selected(old),selected(new))
