"""Synthetic Writing-only auxiliary repairs, fail-closed routes and preservation."""
import ast
import copy
import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch

from app.services import grounding, learning_review, openai_service as service
from app.services.learning_review import parse_corrective_feedback
from app.services.writing_saved_review import UNAVAILABLE
from test_phase16f2_review import feedback, ANSWER
import test_writing_diagnostics as harness
from writing_targeted_test_support import DELTAS, without_writing_targeted

ROOT = Path(__file__).resolve().parents[2]


def review(original, corrected):
    data = feedback()
    data['criteria_reviews'][1].update(
        issue='Use the base verb after the auxiliary.',
        evidence_from_student_answer=original, correction=corrected,
        improved_example=corrected,
        explanation='Use work, cook or speak in the base form after the auxiliary.',
        practice_tip='Keep the auxiliary and use the base verb.')
    data['improved_version'] = None
    # Explicit provider fixture for the reviewed pairs, not a production repair.
    kind='AUXILIARY_BASE' if any(word in original.split() for word in ('does','can','did')) else 'PRESENT_AGREEMENT'
    if 'go campus' in original:kind='DESTINATION_TO'
    if kind=='AUXILIARY_BASE':
        import re
        match=re.search(r'\b(works|worked|working|cooks|cooked|cooking|speaks|speaking)\b',original)
        start,end=match.span() if match else (0,len(original))
        replacement={'works':'work','worked':'work','working':'work','cooks':'cook','cooked':'cook','cooking':'cook','speaks':'speak','speaking':'speak'}.get(original[start:end],'INVALID')
    elif kind=='PRESENT_AGREEMENT':
        start=original.find('study');end=start+5;replacement='studies'
    else:start=end=original.index('campus');replacement='to '
    data['criteria_reviews'][1]['correction_operation']={'original':original,'occurrence':0,'start':start,'end':end,'replacement':replacement,'kind':kind}
    data['criteria_reviews'][1]['explanation']+=' Subject agreement; use to before a destination.'
    return data


VALID = [
    ('She does works daily.', 'She does work daily.'),
    ('I can speaks English.', 'I can speak English.'),
    ('They did cooked dinner.', 'They did cook dinner.'),
    ('She does not works daily.', 'She does not work daily.'),
]
INVALID = [
    ('She does works daily.', 'She does cook daily.'),
    ('She does works today.', 'She does work tomorrow.'),
    ('She does works daily.', 'She does work daily in Paris.'),
    ('She does works daily.', 'She does not work daily.'),
    ('She does works 2 hours.', 'She does work 3 hours.'),
    ('Alice does works daily.', 'Bob does work daily.'),
    ('She does works daily.', 'She did work daily.'),
    ('I can speak English.', 'I can speaks English.'),
    ('I work daily.', 'I worked daily.'),
    ('I running daily.', 'I run daily.'),
    ('The lesson is interested.', 'The lesson is interesting.'),
    ('Can. Works daily.', 'Can. work daily.'),
    ('She does Works daily.', 'She does work daily.'),
]


class ParserTests(unittest.TestCase):
    def test_four_proven_minimal_auxiliary_edits(self):
        for original, corrected in VALID:
            with self.subTest(original=original):
                parsed = parse_corrective_feedback(review(original, corrected), original, False)
                self.assertEqual(parsed['criteria_reviews'][1]['correction'], corrected)
                self.assertEqual(len(parsed['criteria_reviews']), 4)

    def test_unsupported_ambiguous_and_invented_changes_fail_closed(self):
        for original, corrected in INVALID:
            with self.subTest(original=original, corrected=corrected):
                with self.assertRaises(ValueError):
                    parse_corrective_feedback(review(original, corrected), original, False)

    def test_exact_quote_still_required(self):
        original, corrected = VALID[0]
        with self.assertRaisesRegex(ValueError, 'exact short student fragment'):
            parse_corrective_feedback(review(original, corrected), 'A different synthetic response.', False)

    def test_acceptable_original_uses_no_issue_schema(self):
        data = feedback()
        data['criteria_reviews'][1].update(issue=None, evidence_from_student_answer=None,
            correction=None, improved_example=None)
        data['improved_version'] = None
        result = parse_corrective_feedback(data, 'I can speak English.', False)
        self.assertIsNone(result['criteria_reviews'][1]['correction'])

    def test_legacy_defaults_and_speaking_cannot_use_new_exception(self):
        original, corrected = VALID[0]
        with self.assertRaises(grounding.CorrectionRelationInvalid):
            grounding.related_correction(original, corrected, corrected, 'Use work.')
        with self.assertRaises(grounding.CorrectionRelationInvalid):
            parse_corrective_feedback(review(original, corrected), original, True)
        with patch.object(grounding, '_minimal_auxiliary_edit', side_effect=AssertionError('Writing only')):
            # Modern Speaking validates semantics separately, bypassing lexical relation checks.
            parse_corrective_feedback({**review(original, corrected), 'improved_version': corrected},
                                     original, True, semantic_speaking=True)

    def test_known_article_preposition_and_morphology_stay_valid(self):
        for original, corrected, explanation in [
            ('I read book.', 'I read a book.', 'Use a before book.'),
            ('I go campus.', 'I go to campus.', 'Use to before campus.'),
            ('She study daily.', 'She studies daily.', 'Use studies for she.'),
            ('Yesterday I play games.', 'Yesterday I played games.', 'Use played after yesterday.'),
        ]:
            grounding.related_correction(original, corrected, corrected, explanation)


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_targeted_repair_uses_same_two_attempt_budget(self):
        original, corrected = VALID[0]
        bad = review(original, 'She does travel abroad daily.')
        result, trace, calls = await harness.ServiceTests().run_evaluation(
            [bad, review(original, corrected)], answer=original)
        self.assertIsInstance(result, service.EvaluationResult)
        self.assertEqual(len(calls), 2)
        self.assertEqual(trace['attempts'][0]['operation_reason'], 'RECONSTRUCTION')
        self.assertTrue(trace['attempts'][1]['feedback_parsed'])
        for call in calls:
            self.assertEqual(call['max_completion_tokens'], 8000)
            self.assertEqual(call['extra_body'],{'reasoning_effort':'low'});self.assertNotIn('temperature',call)
        repair = calls[-1]['messages'][-1]['content']
        from app.services.writing_corrections import CONTRACT
        self.assertIn(CONTRACT, repair)
        self.assertIn('never relabel a genuine uncorrectable issue as handled well', repair)
        self.assertNotIn(original, repair)
        self.assertEqual(calls[0]['messages'][:2], calls[1]['messages'][:2])

    async def test_invalid_repair_still_exhausts_at_two(self):
        original, _ = VALID[0]
        bad = review(original, 'She does travel abroad daily.')
        result, _, calls = await harness.ServiceTests().run_evaluation([bad, bad], answer=original)
        self.assertIsInstance(result, ValueError)
        self.assertEqual(len(calls), 2)


class RouteTests(unittest.TestCase):
    def fixture(self):
        case = harness.RouteTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        return case

    def test_valid_repair_persists_only_after_full_parse(self):
        bad = feedback()
        bad['criteria_reviews'][1].update(correction='I travel abroad.', improved_example='I travel abroad.')
        response, _, update, provider = self.fixture().run_case([bad, feedback()])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider.await_count, 2)
        update.assert_called_once()
        self.assertEqual(update.call_args.kwargs['data']['writing_text'], ANSWER)
        self.assertEqual(update.call_args.kwargs['data']['score'], 70)

    def test_new_auxiliary_repair_passes_real_route_and_persists(self):
        original, corrected = VALID[0]
        quoted = original
        suffix = ' I review my notes and practice with my classmates before the lesson begins each morning at school.'
        original += suffix
        case = self.fixture()
        with patch.object(harness, 'ANSWER', original):
            response, _, update, provider = case.run_case([review(quoted, corrected)])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider.await_count, 1)
        self.assertEqual(update.call_args.kwargs['data']['writing_text'], original)
        payload=update.call_args.kwargs['data'];saved=payload['answers'][learning_review.REVIEW_KEY]
        self.assertIs(learning_review.stored_review(saved),saved)
        self.assertEqual(saved['version'],1);self.assertEqual(len(saved['criteria_reviews']),4)
        grammar=next(r for r in saved['criteria_reviews'] if r['criterion']=='grammar')
        self.assertEqual(grammar['evidence_from_student_answer'],quoted)
        self.assertEqual(grammar['correction'],corrected);self.assertEqual(grammar['improved_example'],corrected)
        self.assertIn(quoted,original);self.assertEqual(payload['score'],70)
        self.assertEqual(response.json()['score'],70);self.assertIsNone(response.json()['review'])
        self.assertIsNone(response.json()['score_breakdown']);self.assertEqual(response.json()['feedback'],UNAVAILABLE)
        self.assertEqual(response.json()['strengths'],[]);self.assertEqual(response.json()['improvements'],[])
        update.assert_called_once();self.assertEqual(provider.await_count,1)

    def test_invalid_repair_never_persists(self):
        bad = feedback()
        bad['criteria_reviews'][1].update(correction='I travel abroad.', improved_example='I travel abroad.')
        response, _, update, provider = self.fixture().run_case([bad, bad])
        self.assertEqual(response.status_code, 422)
        self.assertEqual(provider.await_count, 2)
        update.assert_not_called()

    def test_completed_different_submission_never_calls_provider_or_overwrites(self):
        case = self.fixture()
        row = {'id': harness.SESSION, 'student_id': harness.USER, 'skill': 'writing',
               'cefr_level_at_session': 'B1', 'score': 70, 'writing_text': 'Already completed.', 'answers': {}}
        with patch('app.core.authorization.supabase_get_one', return_value=harness.ACTIVE), \
             patch('app.routes.evaluate.supabase_get_one', side_effect=[row, {'question_text': 'Synthetic task.'}]), \
             patch('app.routes.evaluate.supabase_update_one') as update, \
             patch.object(service, '_get_client') as provider:
            response = case.client.post('/api/ai/evaluate', json={'session_id': harness.SESSION, 'answer': ANSWER})
        self.assertEqual(response.status_code, 409)
        update.assert_not_called()
        provider.assert_not_called()


class PreservationTests(unittest.TestCase):
    def test_exact_deltas_and_all_non_writing_functions_unchanged(self):
        for name, item in DELTAS.items():
            from architecture_repair_test_support import before_architecture
            current = before_architecture(name, (ROOT / name).read_bytes())
            self.assertEqual(hashlib.sha256(current).hexdigest(), item['before'], name)
            original = without_writing_targeted(name, current)
            self.assertEqual(hashlib.sha256(original).hexdigest(), item['old_hash'])
            if name.endswith('openai_service.py'):
                def functions(raw):
                    return [ast.dump(n) for n in ast.parse(raw).body
                            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
                self.assertEqual(functions(original), functions(current))
            if name.endswith('grounding.py'):
                old, new = ast.parse(original), ast.parse(current)
                for node in old.body:
                    if isinstance(node, ast.FunctionDef) and node.name != 'related_correction':
                        self.assertEqual(ast.dump(node), ast.dump(next(n for n in new.body
                            if isinstance(n, ast.FunctionDef) and n.name == node.name)))
