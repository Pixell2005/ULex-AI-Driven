from final_stabilization_test_support import historical_inventory
"""Synthetic Writing correction relationships through the real parser and mocked routes."""
import ast
import hashlib
import json
from pathlib import Path
import unittest

from app.core import writing_evaluation_diagnostics as writing
from app.services import openai_service as service
from app.services.grounding import related_correction
from app.services.learning_review import parse_corrective_feedback
from test_phase16f2_review import ANSWER, feedback
import test_writing_diagnostics as harness
from writing_morphology_test_support import without_writing_morphology

ROOT = Path(__file__).resolve().parents[2]


def relation_invalid():
    data = feedback()
    data['criteria_reviews'][1].update(
        correction='I travel abroad every evening.',
        improved_example='I travel abroad every evening.')
    return data


class ParserTests(unittest.TestCase):
    def test_minimal_exact_evidence_and_matching_example_parse(self):
        parsed = parse_corrective_feedback(feedback(), ANSWER, False)
        row = parsed['criteria_reviews'][1]
        self.assertIn(row['evidence_from_student_answer'], ANSWER)
        self.assertEqual(row['correction'], 'I go to campus every morning.')
        self.assertEqual(row['improved_example'], row['correction'])

    def test_unrelated_words_new_idea_and_removed_meaning_rejected(self):
        for correction in [
            'I go to school every morning.',
            'I go to campus every morning because I enjoy science.',
            'I go to campus.',
        ]:
            with self.subTest(correction=correction):
                data = feedback()
                data['criteria_reviews'][1].update(correction=correction, improved_example=correction)
                with self.assertRaisesRegex(ValueError, '^Correction changes meaning or invents an issue$'):
                    parse_corrective_feedback(data, ANSWER, False)

    def test_unchanged_case_only_empty_terms_and_missing_example_content_rejected(self):
        for fragment, correction, example in [
            ('I go campus.', 'I go campus.', 'I go campus.'),
            ('I go campus.', 'i GO CAMPUS.', 'i GO CAMPUS.'),
            ('It is.', 'It was.', 'It was.'),
            ('I go campus.', 'I go to campus.', 'I go.'),
        ]:
            with self.assertRaisesRegex(ValueError, '^Correction changes meaning or invents an issue$'):
                related_correction(fragment, correction, example, 'Use to before campus.')

    def test_negation_number_time_and_fact_changes_rejected(self):
        for fragment, correction in [
            ('I never go campus.', 'I go to campus.'),
            ('I go campus 2 times.', 'I go to campus 3 times.'),
            ('I go campus every morning.', 'I go to campus every evening.'),
            ('I go campus with Alice.', 'I go to campus with Bob.'),
        ]:
            with self.assertRaises(ValueError):
                related_correction(fragment, correction, correction, 'Use to before campus.')

    def test_same_term_set_cannot_bypass_ordered_number_and_negation_checks(self):
        for fragment, correction in [
            ('I go campus 2 times and study 3 hours.', 'I go to campus 3 times and study 2 hours.'),
            ('I never go campus and do not study.', 'I do not go to campus and never study.'),
        ]:
            with self.assertRaisesRegex(ValueError, '^Correction changes factual meaning$'):
                related_correction(fragment, correction, correction, 'Use to before campus.')

    def test_explanation_must_refer_to_actual_edit(self):
        data = feedback()
        data['criteria_reviews'][1]['explanation'] = 'Keep learning daily.'
        with self.assertRaisesRegex(ValueError, '^Explanation does not describe the edit$'):
            parse_corrective_feedback(data, ANSWER, False)

    def test_acceptable_text_uses_no_issue_not_style_rewrite(self):
        answer = 'I go to campus every morning. I study English.'
        data = feedback()
        row = data['criteria_reviews'][1]
        row.update(issue=None, evidence_from_student_answer=None, correction=None,
                   improved_example=None, explanation='The destination construction is correct.')
        data['improved_version'] = None
        self.assertIsNone(parse_corrective_feedback(data, answer, False)['criteria_reviews'][1]['issue'])
        row.update(issue='Prefer elegant wording.', evidence_from_student_answer=answer,
                   correction='I attend university daily and pursue language studies.',
                   improved_example='I attend university daily and pursue language studies.')
        with self.assertRaises(ValueError):
            parse_corrective_feedback(data, answer, False)

    def test_authorized_single_inflection_edit_accepted_but_unknown_forms_rejected(self):
        related_correction("I don't playing video games", "I don't play video games",
                           "I don't play video games", 'Use play instead of playing.')
        with self.assertRaisesRegex(ValueError, '^Correction changes meaning or invents an issue$'):
            related_correction('I running daily.', 'I run daily.', 'I run daily.', 'Use run instead of running.')


from app.services.writing_corrections import CONTRACT as operation_contract

class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_relation_then_valid_has_fixed_private_free_repair_and_same_input(self):
        bad = relation_invalid()
        bad['feedback'] = 'PRIVATE_PROVIDER_SENTINEL'
        result, trace, calls = await harness.ServiceTests().run_evaluation([bad, feedback()])
        self.assertIsInstance(result, service.EvaluationResult)
        self.assertEqual(len(calls), 2)
        self.assertEqual(trace['attempts'][0]['category'], 'WRITING_OPERATION_INVALID')
        self.assertTrue(trace['attempts'][1]['feedback_parsed'])
        self.assertIn(operation_contract, calls[0]['messages'][0]['content'])
        repair = calls[1]['messages'][-1]['content']
        self.assertTrue(repair.startswith(' WRITING_OPERATION_REPAIR: '))
        self.assertIn(operation_contract, repair)
        self.assertEqual(calls[0]['messages'][:2], calls[1]['messages'][:2])
        self.assertEqual(len(calls[1]['messages']), 3)
        for private in [ANSWER, 'PRIVATE_PROVIDER_SENTINEL', bad['criteria_reviews'][1]['correction'],
                        'Correction changes meaning or invents an issue', 'Describe your morning.']:
            self.assertNotIn(private, repair)
            self.assertNotIn(private, json.dumps(trace))

    async def test_two_invalid_attempts_still_stop_at_two(self):
        bad = relation_invalid()
        result, trace, calls = await harness.ServiceTests().run_evaluation([bad, bad])
        self.assertIsInstance(result, ValueError)
        self.assertEqual(len(calls), 2)
        self.assertEqual([a['category'] for a in trace['attempts']],
                         ['WRITING_OPERATION_INVALID'] * 2)

    async def test_targeted_repair_works_with_diagnostics_disabled(self):
        result, trace, calls = await harness.ServiceTests().run_evaluation(
            [relation_invalid(), feedback()], enabled=False)
        self.assertEqual(result.score, 70)
        self.assertEqual(trace, {'stages': []})
        self.assertIn(operation_contract, calls[1]['messages'][-1]['content'])

    async def test_no_style_rule_and_previous_contracts_retained(self):
        _, _, calls = await harness.ServiceTests().run_evaluation([feedback()])
        system = calls[0]['messages'][0]['content']
        for contract in [service.WRITING_CRITERIA_CONTRACT, service.WRITING_TEXT_CONTRACT,
                         service.WRITING_GROUNDING_CONTRACT, operation_contract]:
            self.assertIn(contract, system)
        self.assertIn('correction_operation, null when issue is null', system)
        for category in ['WRITING_CRITERIA_MISSING', 'WRITING_TEXT_INVALID']:
            self.assertIn(service.WRITING_CRITERIA_CONTRACT, service.WRITING_REPAIRS[category])
            self.assertIn(service.WRITING_TEXT_CONTRACT, service.WRITING_REPAIRS[category])


class RouteTests(unittest.TestCase):
    def fixture(self):
        test = harness.RouteTests()
        test.setUp()
        self.addCleanup(test.doCleanups)
        return test

    def test_two_relation_failures_safe_422_no_persistence_no_private_trace(self):
        response, traces, update, provider = self.fixture().run_case([relation_invalid()] * 2)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json(), {'detail': 'Please check the information and try again.'})
        self.assertEqual(provider.await_count, 2)
        update.assert_not_called()
        self.assertEqual(traces[0]['stage'], 'WRITING_FEEDBACK_PARSE')
        for attempt in traces[0]['attempts']:
            self.assertEqual(attempt['category'], 'WRITING_OPERATION_INVALID')
            self.assertFalse(attempt['feedback_parsed'])
        for private in [ANSWER, harness.SESSION, harness.USER,
                        relation_invalid()['criteria_reviews'][1]['correction']]:
            self.assertNotIn(private, json.dumps(traces))

    def test_second_valid_persists_same_owned_session_once(self):
        response, traces, update, provider = self.fixture().run_case([relation_invalid(), feedback()])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider.await_count, 2)
        update.assert_called_once()
        self.assertEqual(update.call_args.kwargs['data']['writing_text'], ANSWER)
        self.assertEqual(traces[0]['stage'], 'WRITING_SUCCESS')


class PreservationTests(unittest.TestCase):
    def test_production_scope_and_existing_contracts_unchanged(self):
        before = json.loads((ROOT / 'docs/writing-relation-baseline.json').read_text())
        now = {p.relative_to(ROOT).as_posix(): hashlib.sha256(without_writing_morphology(p.relative_to(ROOT).as_posix(), p.read_bytes())).hexdigest()
               for part in ['backend/app', 'frontend/src', 'supabase']
               for p in (ROOT / part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({name for name in set(before) | set(now) if before.get(name) != now.get(name)},
                         {'backend/app/services/openai_service.py'})
        old = ast.parse((ROOT / 'docs/writing-relation-before-openai_service.py.txt').read_text(encoding='utf-8'))
        from generalization_remediation_test_support import before_remediation
        name='backend/app/services/openai_service.py'
        new = ast.parse(before_remediation(name,(ROOT/name).read_bytes()))
        def declarations(tree):
            return {n.name: ast.dump(n) for n in tree.body
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name != '_evaluate_productive'}
        self.assertEqual(declarations(old), declarations(new))
        def constants(tree):
            return {n.targets[0].id: ast.dump(n.value) for n in tree.body if isinstance(n, ast.Assign)
                    and isinstance(n.targets[0], ast.Name) and n.targets[0].id.startswith('WRITING_')}
        old_constants, new_constants = constants(old), constants(new)
        for name in old_constants:
            if name != 'WRITING_REPAIRS':
                self.assertEqual(old_constants[name], new_constants[name])
