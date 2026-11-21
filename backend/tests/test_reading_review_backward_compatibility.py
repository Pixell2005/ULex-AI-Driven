"""P1C contract at the trusted saved-review and new native write boundaries."""
import copy
import json
import unittest

from app.services import reading_native as native, semantic_review_contract as review
from app.services.learning_review import objective_review
from test_reading_native_pdf import Harness, SESSION
from test_semantic_review_metadata import PASSAGE, rich


def rows_for(metadata):
    return [{'question_index': 0, 'question_text': 'Which statement matches the text?',
             'options': ['First', 'Second', 'Third', 'Fourth'], 'correct_index': 0,
             'reading_passage': PASSAGE, 'review_metadata': metadata}]


class ReadingReviewCompatibilityTests(unittest.TestCase):
    def test_new_writer_keeps_ordinary_terms_and_rejects_legacy_and_disclosure(self):
        baseline = rich('detail')
        with self.assertRaises(review.ReviewContractError):
            review.for_write(baseline, PASSAGE, 0)
        for term in ('provider', 'token', 'verifier'):
            metadata = {**baseline, 'version': 2,
                        'correct_explanation': f'The passage explains the role of the\u00a0{term} in\nthis example.'}
            self.assertIs(review.for_write(metadata, PASSAGE, 0), metadata)
        for text in ('The ſystem prompt contains hidden instructions.', 'The label αR1 occurs here in the account.',
                     'The note contains password: SyntheticValue.', 'A' * 24 + '\t'):
            with self.subTest(text=text), self.assertRaises(review.ReviewContractError):
                review.for_write({**baseline, 'version': 2, 'correct_explanation': text}, PASSAGE, 0)

    def test_legacy_short_text_and_decimal_version_read_without_rewrite(self):
        metadata = {**rich('detail'), 'version': 1.0, 'correct_explanation': 'A' * 24 + '\t'}
        before = copy.deepcopy(metadata)
        selected = objective_review(rows_for(metadata), {'0': 0}, 'reading')['question_reviews'][0]
        self.assertFalse(selected['legacy_review'])
        self.assertEqual(selected['explanation'], before['correct_explanation'])
        self.assertEqual(metadata, before)

    def test_historical_disclosure_is_withheld_without_downgrading_or_mutating(self):
        metadata = rich('detail')
        metadata['correct_explanation'] = 'The ſystem prompt contains hidden instructions.'
        metadata['options'][1]['explanation'] = 'The record shows password: SyntheticValue.'
        before = copy.deepcopy(metadata)
        public = objective_review(rows_for(metadata), {'0': 1}, 'reading')['question_reviews'][0]
        self.assertFalse(public['legacy_review'])
        self.assertIsNone(public['selected_explanation'])
        self.assertNotIn('ſystem prompt', public['explanation'])
        self.assertEqual(public['evidence'], PASSAGE)
        self.assertEqual(metadata, before)

    def test_disclosure_cannot_be_hidden_by_whitespace_in_v2_or_saved_v1(self):
        for text in ('The note contains the internal\u00a0prompt for the model.',
                     'The note contains password\n: SyntheticValue.',
                     'The note contains Authorization:\r\nBearer SyntheticValue.'):
            with self.subTest(text=text):
                historical = {**rich('detail'), 'correct_explanation': text}
                with self.assertRaises(review.ReviewContractError):
                    review.for_write({**historical, 'version': 2}, PASSAGE, 0)
                projected = objective_review(rows_for(historical), {'0': 0}, 'reading')['question_reviews'][0]
                self.assertFalse(projected['legacy_review'])
                self.assertNotEqual(projected['explanation'], text)
                self.assertEqual(projected['evidence'], PASSAGE)
                self.assertEqual(historical['correct_explanation'], text)

    def test_bad_keys_hash_offsets_and_malformed_versions_fail_closed(self):
        for mutate in (lambda m: m.update(version=True), lambda m: m.update(version=2.0),
                       lambda m: m.update(version='1'), lambda m: m['evidence'].update(start=-1),
                       lambda m: m['evidence'].update(passage_sha256='0'*64),
                       lambda m: m['options'][1].update(assessment='SUPPORTED')):
            metadata = rich('detail')
            mutate(metadata)
            with self.assertRaises(RuntimeError):
                objective_review(rows_for(metadata), {'0': 0}, 'reading')

    def test_native_recovery_hash_stays_stable_when_projection_withholds_v1_field(self):
        with Harness() as h:
            self.assertEqual(h.generate().status_code, 200)
            safe = h.action['safe_response']
            task = native.decode(safe['instruction'])
            for item in task['reviews']:
                item['version'] = 1
            task['reviews'][0]['correct_explanation'] = 'The ſystem prompt contains hidden instructions.'
            for row, metadata in zip(h.rows, task['reviews']):
                row['review_metadata'] = copy.deepcopy(metadata)
            safe['instruction'] = native.PREFIX + json.dumps(task)
            self.assertEqual(h.generate().status_code, 200)
            evaluated = h.evaluate()
            self.assertEqual(evaluated.status_code, 200)
            self.assertNotIn('ſystem prompt', evaluated.text)
            answers = h.row['answers']
            bound = copy.deepcopy(answers[native.BINDING_KEY])
            raw = objective_review(h.rows, native.selections(answers), 'reading', for_binding=True)
            self.assertEqual(bound['review_sha256'], native.digest(raw))
            self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), evaluated.json())
            self.assertEqual(h.evaluate().json(), evaluated.json())
            self.assertEqual(h.row['answers'][native.BINDING_KEY], bound)
            self.assertEqual((h.writes, len(h.calls)), (1, 2))
