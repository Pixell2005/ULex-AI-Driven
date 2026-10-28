"""Synthetic partial-detail regression; no provider/Storage/database network."""
import copy
import unittest
from unittest.mock import patch

from app.core import generation_diagnostics as diag
from app.services import reading_native as native
from test_reading_native_pdf import Harness, verdict


def partial_detail(h):
    h.data['questions'][0].update(type='main_idea', question='What is the passage mainly about?',
        options=['How plants use water and sunlight to grow.', 'Roots absorb water from soil.',
                 'Plants get food from stones.', 'Clouds feed leaves directly.'])
    h.decision = verdict(h.data)
    h.decision['questions'][0].update(
        correct_answer_explanation='Together, the sentences explain how plants use water and sunlight to grow.',
        option_assessments=[
            {'option_index': 0, 'assessment': 'SUPPORTED',
             'explanation': 'Water and sunlight enable plants to make food and grow.'},
            {'option_index': 1, 'assessment': 'PARTIAL_OR_TOO_NARROW',
             'explanation': 'It describes water absorption by roots but omits how leaves make food.'},
            {'option_index': 2, 'assessment': 'CONTRADICTED',
             'explanation': 'Plants make their own food; the passage does not describe eating stones.'},
            {'option_index': 3, 'assessment': 'NOT_SUPPORTED',
             'explanation': 'Clouds are not identified as a direct food supply for leaves.'},
        ])


class PartialDetailTests(unittest.TestCase):
    def test_valid_main_idea_partial_explanation_without_keywords_is_accepted(self):
        traces = []
        with Harness() as h:
            partial_detail(h)
            row = h.decision['questions'][0]
            native.review_contract.validate('main_idea', 0, row['correct_answer_explanation'], row['option_assessments'])
            with patch.object(diag, '_emit', side_effect=lambda d: traces.append(copy.deepcopy(d))):
                response = h.generate()
            self.assertEqual(response.status_code, 200,
                             traces[-1]['reading_native']['attempts'][0]['local_validation_rejection_code'])
            self.assertEqual(len(h.calls), 2)
            self.assertIsNotNone(h.row)
            attempt = traces[-1]['reading_native']['attempts'][0]
            self.assertEqual(attempt['verifier_verdict_category'], 'SUPPORTED')
            self.assertIsNone(attempt['local_validation_rejection_code'])
            self.assertTrue(attempt['accepted'])
            self.assertNotIn('PARTIAL_OR_TOO_NARROW', response.text)

    def test_partial_status_stays_forbidden_on_all_non_main_idea_types(self):
        for kind in native.review_contract.TYPES:
            if kind == 'main_idea': continue
            with self.subTest(kind=kind), Harness('C2') as h:
                partial_detail(h)
                row = h.decision['questions'][0]
                with self.assertRaises(native.review_contract.ReviewContractError) as caught:
                    native.review_contract.validate(kind, 0, row['correct_answer_explanation'], row['option_assessments'])
                self.assertEqual(caught.exception.verifier_reason, 'SEMANTIC_REVIEW_TYPE_INCOMPATIBLE')
        with Harness() as h:
            partial_detail(h)
            h.data['questions'][0]['type'] = 'detail'
            self.assertEqual(h.generate().status_code, 422)
            self.assertIsNone(h.row)
            self.assertEqual(len(h.calls), 4)

    def test_pdf_accuracy_rejection_still_fails_closed_within_four_calls(self):
        for status in ('UNSUPPORTED', 'UNCERTAIN'):
            with self.subTest(status=status), Harness() as h:
                partial_detail(h)
                h.decision.update(verdict=status, passage_accurate=False, pdf_support=False)
                traces = []
                with patch.object(diag, '_emit', side_effect=lambda d: traces.append(copy.deepcopy(d))):
                    self.assertEqual(h.generate().status_code, 422)
                self.assertIsNone(h.row)
                self.assertEqual(len(h.calls), 4)
                for attempt in traces[-1]['reading_native']['attempts']:
                    self.assertEqual(attempt['local_validation_rejection_code'], 'VERIFIER_REJECTED')
                    self.assertEqual(attempt['verifier_failed_check_category'], ['passage_accurate', 'pdf_support'])

    def test_partial_fixture_negative_controls_remain_rejected(self):
        def wrong_key(h): h.decision['questions'][0]['option_assessments'][0]['assessment'] = 'CONTRADICTED'
        def ambiguous(h): h.decision['questions'][0]['option_assessments'][1]['assessment'] = 'SUPPORTED'
        def hidden(h): h.data['questions'][0]['evidence'] = 'PRIVATE_PDF_ONLY_EVIDENCE'
        def missing(h): h.decision['questions'][0]['option_assessments'][1].pop('explanation')
        def too_long(h): h.decision['questions'][0]['option_assessments'][1]['explanation'] = 'x' * 181
        def malformed(h): h.wire_mode = 'bad_json'
        for change in (wrong_key, ambiguous, hidden, missing, too_long, malformed):
            with self.subTest(case=change.__name__), Harness() as h:
                partial_detail(h); change(h)
                self.assertEqual(h.generate().status_code, 422)
                self.assertIsNone(h.row)
                self.assertLessEqual(len(h.calls), 4)


if __name__ == '__main__': unittest.main()
