from final_stabilization_test_support import historical_inventory
"""Bounded correction-only verb equivalences; synthetic text and mocked I/O."""
import ast
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from app.services import grounding, learning_review, speaking_feedback
from app.services import openai_service as service
from test_phase16f2_review import feedback
import test_writing_diagnostics as harness
from writing_branch_test_support import without_writing_branch

ROOT = Path(__file__).resolve().parents[2]


def review(answer, correction, explanation):
    data = feedback()
    data['criteria_reviews'][1].update(
        issue='The verb form needs a minimal grammar correction.',
        evidence_from_student_answer=answer, correction=correction,
        improved_example=correction, explanation=explanation)
    data['improved_version'] = None
    return data


class MorphologyTests(unittest.TestCase):
    def accept(self, original, correction, explanation):
        grounding.related_correction(original, correction, correction, explanation)

    def reject(self, original, correction, *, example=None, explanation='Use the correct verb form.'):
        with self.assertRaises(ValueError):
            grounding.related_correction(original, correction, example or correction, explanation)

    def test_base_ing_minimal_corrections(self):
        for original, correction, explanation in [
            ("I don't playing games.", "I don't play games.", 'Use play after do not, rather than playing.'),
            ('I am study every night.', 'I am studying every night.', 'Use studying after am.'),
            ('I enjoy watch birds.', 'I enjoy watching birds.', 'Use watching after enjoy.'),
            ('I am wake early.', 'I am waking early.', 'Use waking after am.'),
        ]:
            with self.subTest(original=original):
                self.accept(original, correction, explanation)

    def test_third_person_forms(self):
        for original, correction, explanation in [
            ('She study every day.', 'She studies every day.', 'Use studies for she.'),
            ('She play daily.', 'She plays daily.', 'Use plays for she.'),
            ('She watch birds.', 'She watches birds.', 'Use watches for she.'),
            ('She wake early.', 'She wakes early.', 'Use wakes for she.'),
            ('She go home.', 'She goes home.', 'Use goes for she.'),
        ]:
            self.accept(original, correction, explanation)

    def test_explicit_past_forms(self):
        for original, correction, explanation in [
            ('Yesterday I play games.', 'Yesterday I played games.', 'Use played after yesterday.'),
            ('Yesterday I watch birds.', 'Yesterday I watched birds.', 'Use watched after yesterday.'),
            ('Yesterday I study English.', 'Yesterday I studied English.', 'Use studied after yesterday.'),
            ('I did played games.', 'I did play games.', 'Use play after did.'),
        ]:
            self.accept(original, correction, explanation)

    def test_synonyms_and_unrelated_pairs_are_not_equivalent(self):
        for original, correction in [
            ('I work daily.', 'I study daily.'),
            ('I watch birds.', 'I see birds.'),
            ('I go home.', 'I go campus.'),
            ('I playing games.', 'I study games.'),
        ]:
            self.reject(original, correction)

    def test_new_content_and_important_deletion_rejected(self):
        self.reject('I playing games.', 'I play games outdoors.')
        self.reject('I playing games with friends.', 'I play games.')

    def test_fallback_preserves_content_multiplicity_and_order(self):
        self.reject('I playing games games.', 'I play games.')
        self.reject('I playing games after class.', 'I play class after games.')
        self.reject('Alice watching Bob.', 'Bob watches Alice.')

    def test_multiple_inflections_and_auxiliary_deletion_not_added(self):
        self.reject('She playing and watching.', 'She plays and watches.')
        self.reject('I am studying every night.', 'I study every night.')

    def test_numbers_unchanged_in_morphology_fallback(self):
        self.accept('I playing 2 games.', 'I play 2 games.', 'Use play instead of playing.')
        self.reject('I playing 2 games.', 'I play 3 games.')
        self.reject('I playing 2 games for 3 hours.', 'I play 3 games for 2 hours.')

    def test_existing_ordered_number_fact_branch_preserved(self):
        with self.assertRaisesRegex(ValueError, '^Correction changes factual meaning$'):
            grounding.related_correction('I go campus 2 times and study 3 hours.',
                'I go to campus 3 times and study 2 hours.',
                'I go to campus 3 times and study 2 hours.', 'Use to before campus.')

    def test_explicit_and_contracted_negation_remains(self):
        self.reject('I never playing games.', 'I play games.')
        self.reject("I don't playing games.", 'I play games.')
        self.reject('I not playing games.', 'I never play games.')
        self.accept('I never playing games.', 'I never play games.', 'Use play instead of playing.')

    def test_entity_time_and_fact_changes_rejected(self):
        for original, correction in [
            ('Alice playing games.', 'Bob plays games.'),
            ('I playing Monday.', 'I play Friday.'),
            ('I playing every morning.', 'I play every evening.'),
            ('I watching birds at home.', 'I watch birds at campus.'),
        ]:
            self.reject(original, correction)

    def test_capitalized_edited_names_unknown_inflections_and_nouns_rejected(self):
        self.reject('I visit Playing.', 'I visit Played.')
        self.reject('I running daily.', 'I run daily.')
        self.reject('I see a cat.', 'I see a cats.')
        self.reject('She wake yesterday.', 'She woke yesterday.')

    def test_no_unchanged_or_case_only_correction(self):
        self.reject('I play games.', 'I play games.')
        self.reject('I play games.', 'i PLAY GAMES.')

    def test_corrected_content_required_in_example(self):
        self.reject('I playing games.', 'I play games.', example='I play.')
        self.reject('I playing games.', 'I play games.', example='I playing games.')

    def test_explanation_must_reference_actual_surface_edit(self):
        with self.assertRaisesRegex(ValueError, '^Explanation does not describe the edit$'):
            grounding.related_correction('I playing games.', 'I play games.', 'I play games.',
                                         'Keep learning every day.')

    def test_style_paraphrase_still_rejected(self):
        self.reject('I go home after class.',
                    'After finishing my university lectures, I usually return to my house.')

    def test_real_writing_parser_accepts_morphology_exact_quote_and_null_model_answer(self):
        answer = "I don't playing games."
        data = review(answer, "I don't play games.", 'Use play instead of playing after do not.')
        result = learning_review.parse_corrective_feedback(data, answer, False)
        self.assertEqual(result['criteria_reviews'][1]['correction'], "I don't play games.")
        data['criteria_reviews'][1]['evidence_from_student_answer'] = "I don't play games."
        with self.assertRaisesRegex(ValueError, 'not an exact short student fragment'):
            learning_review.parse_corrective_feedback(data, answer, False)

    def test_global_terms_and_full_answer_check_deliberately_unchanged(self):
        self.assertNotEqual(grounding.terms('playing'), grounding.terms('play'))
        data = review('I playing games.', 'I play games.', 'Use play instead of playing.')
        data['improved_version'] = 'I play games.'
        with self.assertRaisesRegex(ValueError, '^Improved version changes intended content$'):
            learning_review.parse_corrective_feedback(data, 'I playing games.', False)


class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_mocked_writing_evaluator_accepts_single_response(self):
        answer = "I don't playing games."
        from test_writing_operations import case
        result, trace, calls = await harness.ServiceTests().run_evaluation(
            [case(answer, "I don't play games.", 'AUXILIARY_BASE', 'playing', 'play')], answer=answer)
        self.assertIsInstance(result, service.EvaluationResult)
        self.assertEqual(len(calls), 1)
        self.assertEqual(trace['stage'], 'WRITING_SUCCESS')
        self.assertNotIn(answer, json.dumps(trace))


class PreservationTests(unittest.TestCase):
    def test_only_grounding_production_delta_and_shared_exports_identical(self):
        before = json.loads((ROOT / 'docs/writing-morphology-baseline.json').read_text())
        now = {p.relative_to(ROOT).as_posix(): hashlib.sha256(without_writing_branch(p.relative_to(ROOT).as_posix(), p.read_bytes())).hexdigest()
               for part in ['backend/app', 'frontend/src', 'supabase']
               for p in (ROOT / part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before) | set(now) if before.get(n) != now.get(n)},
                         {'backend/app/services/grounding.py'})
        original = (ROOT / 'docs/writing-morphology-before-grounding.py.txt').read_text(encoding='utf-8')
        old = {}
        exec(compile(original, 'before-morphology', 'exec'), old)
        self.assertIs(grounding.supported_answer, old['supported_answer'])
        self.assertEqual(grounding.IGNORED, old['IGNORED'])
        self.assertEqual(grounding.ALIASES, old['ALIASES'])
        for sample in ['playing plays played play', 'studying studies studied study',
                       'Alice never watches 2 birds on Monday.', 'morning evening home campus', '']:
            self.assertEqual(grounding.terms(sample), old['terms'](sample))
        def terms_ast(source):
            return ast.dump(next(n for n in ast.parse(source).body
                                 if isinstance(n, ast.FunctionDef) and n.name == 'terms'))
        self.assertEqual(terms_ast(original), terms_ast((ROOT / 'backend/app/services/grounding.py').read_text()))

    def test_current_speaking_semantic_parser_bypasses_shared_correction_check(self):
        from test_speaking_feedback_contract import good, LEARNER
        with patch('app.services.learning_review.related_correction', side_effect=AssertionError('Must not be called')) as check:
            parsed = speaking_feedback.parse(good(issue=True), LEARNER)
            self.assertEqual(len(parsed['criteria_reviews']), 4)
            invalid = good(issue=True)
            invalid['criteria_reviews'][1]['evidence_from_student_answer'] = 'Not in the transcript.'
            with self.assertRaises(ValueError):
                speaking_feedback.parse(invalid, LEARNER)
            check.assert_not_called()
