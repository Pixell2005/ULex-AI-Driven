from final_stabilization_test_support import historical_inventory
"""Observational-only Writing relation labels; synthetic data, mocked transport/storage."""
import ast
import copy
import hashlib
import itertools
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from app.core import evaluation_diagnostics as diag, writing_evaluation_diagnostics as writing
from app.services import grounding, learning_review, openai_service as service
from test_phase16f2_review import ANSWER, feedback
import test_writing_diagnostics as harness
from speaking_repeat_test_support import without_speaking_repeat

ROOT = Path(__file__).resolve().parents[2]
LABELS = (
    'WRITING_CORRECTION_UNCHANGED',
    'WRITING_EVIDENCE_TERMS_EMPTY',
    'WRITING_CORRECTION_CONTENT_MISMATCH',
    'WRITING_EXAMPLE_MISSING_CORRECTED_CONTENT',
)
MESSAGE = 'Correction changes meaning or invents an issue'


def branch_case(label):
    data = feedback()
    row = data['criteria_reviews'][1]
    if label == LABELS[0]:
        row.update(correction=row['evidence_from_student_answer'], improved_example=row['evidence_from_student_answer'])
    elif label == LABELS[1]:
        row.update(evidence_from_student_answer='I', correction='we', improved_example='we')
    elif label == LABELS[2]:
        row.update(correction='I travel abroad every evening.', improved_example='I travel abroad every evening.')
    elif label == LABELS[3]:
        row['improved_example'] = 'I go.'
    else:
        raise AssertionError('Unknown synthetic case')
    return data


class BranchTests(unittest.TestCase):
    def test_four_existing_conditions_have_allowlisted_labels(self):
        for label in LABELS:
            with self.subTest(label=label), self.assertRaises(grounding.CorrectionRelationInvalid) as failed:
                learning_review.parse_corrective_feedback(branch_case(label), ANSWER, False)
            self.assertEqual(failed.exception.category, label)
            self.assertIsInstance(failed.exception, ValueError)
            self.assertEqual(str(failed.exception), MESSAGE)
            self.assertEqual(failed.exception.args, (MESSAGE,))
            self.assertEqual(vars(failed.exception), {'category': label})

    def test_identical_case_and_surrounding_whitespace_share_first_label(self):
        for correction in ['I play games.', 'i PLAY GAMES.', '  I play games.  ']:
            with self.assertRaises(grounding.CorrectionRelationInvalid) as failed:
                grounding.related_correction('I play games.', correction, '', '')
            self.assertEqual(failed.exception.category, LABELS[0])

    def test_left_to_right_short_circuit_precedence_preserved(self):
        # Each earlier failure wins even when later conditions would also fail.
        for fragment, correction, label in [
            ('It is.', 'it IS.', LABELS[0]),
            ('It is.', 'New content.', LABELS[1]),
            ('I play games.', 'I study games.', LABELS[2]),
        ]:
            with self.assertRaises(grounding.CorrectionRelationInvalid) as failed:
                grounding.related_correction(fragment, correction, None, '')
            self.assertEqual(failed.exception.category, label)

    def test_accepted_preposition_and_bounded_morphology_unchanged(self):
        for fragment, correction, explanation in [
            ('I go campus.', 'I go to campus.', 'Use to before campus.'),
            ("I don't playing games.", "I don't play games.", 'Use play instead of playing.'),
            ('She study daily.', 'She studies daily.', 'Use studies for she.'),
            ('Yesterday I play games.', 'Yesterday I played games.', 'Use played after yesterday.'),
        ]:
            grounding.related_correction(fragment, correction, correction, explanation)

    def test_number_negation_and_explanation_keep_separate_categories(self):
        for fragment, correction, explanation, category in [
            ('I go campus 2 times and study 3 hours.', 'I go to campus 3 times and study 2 hours.', 'Use to before campus.', 'WRITING_CORRECTION_FACT_INVALID'),
            ('I never go campus and do not study.', 'I do not go to campus and never study.', 'Use to before campus.', 'WRITING_CORRECTION_FACT_INVALID'),
            ('I go campus.', 'I go to campus.', 'Keep learning daily.', 'WRITING_CORRECTION_EXPLANATION_INVALID'),
        ]:
            with self.assertRaises(ValueError) as failed:
                grounding.related_correction(fragment, correction, correction, explanation)
            self.assertNotIsInstance(failed.exception, grounding.CorrectionRelationInvalid)
            self.assertEqual(writing.PARSE_REASONS[str(failed.exception)], category)

    def test_typed_error_refuses_private_or_unknown_category(self):
        for invalid in ['PRIVATE_ANSWER_SENTINEL', '', None, [], True]:
            with self.assertRaises(ValueError) as failed:
                grounding.CorrectionRelationInvalid(invalid)
            self.assertEqual(str(failed.exception), 'Invalid correction relation diagnostic category.')

    def test_differential_acceptance_messages_and_helper_unchanged(self):
        namespace = {}
        original = (ROOT / 'docs/writing-branch-before-grounding.py.txt').read_text()
        exec(compile(original, 'before-branch-diagnostics', 'exec'), namespace)
        def outcome(function, args):
            try:
                return ('accepted', function(*args))
            except ValueError as error:
                return ('rejected', str(error))
        words = ['play', 'plays', 'played', 'playing', 'study', 'studies', 'studying',
                 'watch', 'watches', 'watching', 'wake', 'waking', 'work', 'see', 'Alice']
        count = 0
        for before, after, complete in itertools.product(words, words, [False, True]):
            fragment, correction = f'I {before} games 2 times.', f'I {after} games 2 times.'
            args = (fragment, correction, correction if complete else 'I go.', f'Use {after} instead of {before}.')
            self.assertEqual(outcome(namespace['related_correction'], args), outcome(grounding.related_correction, args))
            count += 1
        self.assertEqual(count, 450)
        def function_ast(text, name):
            return ast.dump(next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name))
        current = (ROOT / 'backend/app/services/grounding.py').read_text()
        for name in ['terms', '_minimal_verb_edit']:
            self.assertEqual(function_ast(original, name), function_ast(current, name))


from app.services.writing_corrections import CONTRACT as operation_contract

class TraceTests(unittest.IsolatedAsyncioTestCase):
    async def test_each_branch_reaches_both_attempts_without_changing_retry(self):
        for label in LABELS:
            bad = branch_case(label)
            bad['feedback'] = 'PRIVATE_PROVIDER_SENTINEL'
            result, trace, calls = await harness.ServiceTests().run_evaluation([bad, bad])
            self.assertIsInstance(result, ValueError)
            self.assertEqual(len(calls), 2)
            for attempt in trace['attempts']:
                self.assertEqual(attempt['category'], 'WRITING_OPERATION_INVALID')
                self.assertEqual(attempt['operation_reason'], dict(zip(LABELS, ['RECONSTRUCTION','QUOTE','RECONSTRUCTION','EXAMPLE']))[label])
                self.assertTrue(attempt['provider_returned'])
                self.assertFalse(attempt['feedback_parsed'])
            self.assertEqual(trace['operation_reason'], dict(zip(LABELS, ['RECONSTRUCTION','QUOTE','RECONSTRUCTION','EXAMPLE']))[label])
            repair = calls[1]['messages'][-1]['content']
            self.assertTrue(repair.startswith(' WRITING_OPERATION_REPAIR: '))
            for value in [ANSWER, 'PRIVATE_PROVIDER_SENTINEL', 'Describe your morning.',
                          bad['criteria_reviews'][1]['correction'], MESSAGE, harness.USER, harness.SESSION]:
                self.assertNotIn(value, json.dumps(trace))
            self.assertNotIn('PRIVATE_PROVIDER_SENTINEL', repair)

    async def test_attempt_labels_distinct_and_success_has_no_stale_top_label(self):
        _, trace, _ = await harness.ServiceTests().run_evaluation([branch_case(LABELS[0]), branch_case(LABELS[3])])
        self.assertEqual([a['operation_reason'] for a in trace['attempts']], ['RECONSTRUCTION', 'EXAMPLE'])
        result, trace, _ = await harness.ServiceTests().run_evaluation([branch_case(LABELS[2]), feedback()])
        self.assertEqual(result.score, 70)
        self.assertEqual(trace['attempts'][0]['operation_reason'], 'RECONSTRUCTION')
        self.assertNotIn('operation_reason', trace['attempts'][1])
        self.assertNotIn('operation_reason', trace)

    async def test_disabled_diagnostics_preserve_fixed_retry(self):
        result, trace, calls = await harness.ServiceTests().run_evaluation(
            [branch_case(LABELS[2]), feedback()], enabled=False)
        self.assertEqual(result.score, 70)
        self.assertEqual(trace, {'stages': []})
        self.assertEqual(len(calls), 2)
        self.assertIn(operation_contract, calls[1]['messages'][-1]['content'])

    async def test_entire_provider_requests_identical_before_after(self):
        original = {}
        exec(compile((ROOT / 'docs/writing-branch-before-grounding.py.txt').read_text(), 'before-branch', 'exec'), original)
        for outputs in [[feedback()], [branch_case(LABELS[2]), feedback()], [branch_case(LABELS[3])] * 2]:
            # The historical helper predates the Writing-only opt-in keyword.
            def historical_relation(*args, writing_auxiliary=False):
                return original['related_correction'](*args)
            with patch.object(learning_review, 'related_correction', historical_relation):
                old, _, old_calls = await harness.ServiceTests().run_evaluation(outputs)
            new, _, new_calls = await harness.ServiceTests().run_evaluation(outputs)
            self.assertEqual(old_calls, new_calls)
            self.assertEqual(isinstance(old, Exception), isinstance(new, Exception))
            if isinstance(old, Exception):
                self.assertEqual(str(old), str(new))
            else:
                self.assertEqual(old.score, new.score)
                self.assertEqual(old.review, new.review)


class MetadataTests(unittest.TestCase):
    def test_only_allowlisted_typed_labels_are_recorded(self):
        token = diag._current.set({'stages': []})
        try:
            writing.observe(attempt=1)
            for value in ['PRIVATE_ANSWER_SENTINEL', None, [], True]:
                writing.observe(relation_category=value, answer='PRIVATE_ANSWER_SENTINEL')
            self.assertNotIn('relation_category', diag._current.get())
            arbitrary = ValueError(MESSAGE)
            arbitrary.category = LABELS[0]
            writing.failure(arbitrary)
            self.assertNotIn('relation_category', diag._current.get())
            error = grounding.CorrectionRelationInvalid(LABELS[0])
            error.category = 'PRIVATE_ANSWER_SENTINEL'
            writing.failure(error)
            self.assertNotIn('PRIVATE', json.dumps(diag._current.get()))
        finally:
            diag._current.reset(token)

    def test_missing_or_broken_trace_does_not_affect_validation(self):
        for state in [None, object()]:
            token = diag._current.set(state)
            try:
                writing.failure(grounding.CorrectionRelationInvalid(LABELS[0]))
                writing.observe(attempt=1, relation_category=LABELS[0])
            finally:
                diag._current.reset(token)


class RouteTests(unittest.TestCase):
    def fixture(self):
        test = harness.RouteTests()
        test.setUp()
        self.addCleanup(test.doCleanups)
        return test

    def test_all_branches_keep_safe_422_two_calls_and_no_persistence(self):
        fixture = self.fixture()
        for label in LABELS:
            response, traces, update, provider = fixture.run_case([branch_case(label)] * 2)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json(), {'detail': 'Please check the information and try again.'})
            self.assertEqual(provider.await_count, 2)
            update.assert_not_called()
            self.assertEqual(traces[0]['stage'], 'WRITING_FEEDBACK_PARSE')
            self.assertEqual([a['operation_reason'] for a in traces[0]['attempts']],
                             [dict(zip(LABELS, ['RECONSTRUCTION','QUOTE','RECONSTRUCTION','EXAMPLE']))[label]] * 2)
            for value in [ANSWER, harness.USER, harness.SESSION, MESSAGE]:
                self.assertNotIn(value, json.dumps(traces))

    def test_second_valid_still_persists_once_with_unchanged_answer(self):
        response, traces, update, provider = self.fixture().run_case([branch_case(LABELS[2]), feedback()])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider.await_count, 2)
        update.assert_called_once()
        self.assertEqual(update.call_args.kwargs['data']['writing_text'], ANSWER)
        self.assertEqual(traces[0]['stage'], 'WRITING_SUCCESS')


class ScopeTests(unittest.TestCase):
    def test_exact_production_scope(self):
        before = json.loads((ROOT / 'docs/writing-branch-baseline.json').read_text())
        now = {p.relative_to(ROOT).as_posix(): hashlib.sha256(without_speaking_repeat(p.relative_to(ROOT).as_posix(), p.read_bytes())).hexdigest()
               for part in ['backend/app', 'frontend/src', 'supabase']
               for p in (ROOT / part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before) | set(now) if before.get(n) != now.get(n)},
                         {'backend/app/services/grounding.py', 'backend/app/core/writing_evaluation_diagnostics.py'})
