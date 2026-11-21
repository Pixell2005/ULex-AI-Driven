"""Saved Reading evidence and scoring through synthetic ASGI fixtures."""
import copy
import hashlib
import json
import unittest

from app.services import reading_native as native
from app.services import semantic_review_contract as contract
from app.services.learning_review import objective_review
from test_reading_native_pdf import Harness, OTHER, SESSION, verdict


def complete(harness, selections, **extra):
    return harness.browser.post('/api/ai/evaluate', json={
        'session_id': SESSION, 'answers': selections, **extra,
    })


class ReadingEvidenceAnchorTests(unittest.TestCase):
    def generate(self, h):
        h.decision = verdict(h.data)
        response = h.generate()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn('reading_evidence', response.text)
        self.assertNotIn('passage_sha256', response.text)
        return response.json()['passage']

    def first_review(self, h):
        response = h.evaluate()
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()['review']['question_reviews'][0]

    def test_all_six_levels_and_scores_keep_the_existing_review_and_binding(self):
        for level in native.LEVELS:
            for correct in range(6):
                with self.subTest(level=level, correct=correct), Harness(level) as h:
                    for i, question in enumerate(h.data['questions']):
                        question['correct_index'] = i % 4
                    passage = self.generate(h)
                    selections = {
                        str(i): (row['correct_index'] + (0 if i < correct else 1 + i % 3)) % 4
                        for i, row in enumerate(h.rows)
                    }
                    expected = objective_review(h.rows, selections, 'reading')
                    h.lost_ack = True
                    response = complete(h, selections)
                    self.assertEqual(response.status_code, 200, response.text)
                    body = response.json()
                    self.assertEqual(body['score'], correct * 20)
                    self.assertEqual(body['score_breakdown'], {'comprehension': correct * 20})
                    self.assertEqual(body['reading_context']['level'], level)
                    self.assertEqual(body['reading_context']['passage'], passage)
                    review = body['review']
                    self.assertEqual((review['correct_count'], review['total_questions']), (correct, 5))
                    for i, row in enumerate(review['question_reviews']):
                        self.assertEqual(row['question_id'], f'Q{i+1}')
                        self.assertEqual({k: v for k, v in row.items() if k not in ('question_id', 'reading_evidence')},
                                         expected['question_reviews'][i])
                        proof = row['reading_evidence']
                        self.assertEqual(proof['passage_sha256'], hashlib.sha256(passage.encode()).hexdigest())
                        self.assertEqual(proof['status'], 'ANCHORED' if proof['scope'] == 'LOCAL' else 'GLOBAL_CONTEXT')
                    saved = h.row['answers']
                    self.assertEqual(native.selections(saved), selections)
                    self.assertEqual(saved[native.BINDING_KEY]['review_sha256'], native.digest(expected))
                    self.assertNotIn('reading_evidence', json.dumps(saved))
                    self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), body)
                    self.assertEqual(complete(h, selections).json(), body)
                    self.assertEqual((h.row['score'], h.writes, len(h.calls), h.downloads), (correct * 20, 1, 2, 1))
                    h.audio.assert_not_awaited()

    def test_exact_unicode_anchor_preserves_newlines_and_whitespace(self):
        with Harness() as h:
            quote = 'Cafe\u0301 leaves use sunlight.\r\n\tWater\u00a0supports growth.'
            prefix = '  😀 A garden diary.\r\n\r\n'
            h.data['passage'] = prefix + quote + '\r\n  Roots absorb water.  '
            h.data['questions'][0]['evidence'] = quote
            for question in h.data['questions'][1:]:
                question['evidence'] = h.data['passage']
            passage = self.generate(h)
            self.assertEqual(passage, h.data['passage'])
            row = self.first_review(h)
            self.assertEqual(row['evidence'], quote)
            self.assertEqual(row['reading_evidence'], {
                'version': 1, 'scope': 'LOCAL', 'status': 'ANCHORED',
                'passage_sha256': hashlib.sha256(passage.encode('utf-8')).hexdigest(),
                'anchor': {'offset_unit': 'UNICODE_CODE_POINT', 'start': len(prefix),
                           'end': len(prefix) + len(quote), 'quote': quote},
            })

    def test_repeated_and_overlapping_quotes_keep_text_without_a_position(self):
        for passage, quote in (
            ('A note: leaves use sunlight.\nA recap: leaves use sunlight.', 'leaves use sunlight'),
            ('The letters ababa appear in the note.', 'aba'),
        ):
            with self.subTest(quote=quote), Harness() as h:
                h.data['passage'] = passage
                for question in h.data['questions']:
                    question['evidence'] = quote
                self.generate(h)
                response = h.evaluate()
                self.assertEqual(response.status_code, 200, response.text)
                local, whole = response.json()['review']['question_reviews'][:2]
                self.assertEqual(local['evidence'], quote)
                self.assertEqual(local['reading_evidence']['status'], 'AMBIGUOUS')
                self.assertIsNone(local['reading_evidence']['anchor'])
                self.assertIsNone(whole['evidence'])
                self.assertEqual(whole['reading_evidence']['scope'], 'WHOLE_PASSAGE')
                self.assertEqual(whole['reading_evidence']['status'], 'GLOBAL_CONTEXT')
                self.assertIsNone(whole['reading_evidence']['anchor'])
                self.assertEqual(response.json()['score'], 100)

    def test_conflicting_question_quote_and_saved_slice_omit_optional_evidence(self):
        with Harness() as h:
            passage = self.generate(h)
            response = h.action['safe_response']
            value = native.decode(response['instruction'])
            different_quote = 'Leaves' if 'Leaves' in passage else passage[:8]
            self.assertNotEqual(different_quote, value['questions'][0]['evidence'])
            metadata = value['reviews'][0]
            metadata['evidence'] = contract.provenance(passage, different_quote, value['questions'][0]['type'])
            h.rows[0]['review_metadata'] = copy.deepcopy(metadata)
            response['instruction'] = native.encode(value)
            result = h.evaluate()
            self.assertEqual(result.status_code, 200, result.text)
            row = result.json()['review']['question_reviews'][0]
            self.assertIsNone(row['evidence'])
            self.assertIsNone(row['reading_evidence']['anchor'])
            self.assertEqual(row['reading_evidence']['status'], 'UNAVAILABLE')
            self.assertEqual(result.json()['score'], 100)
            self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), result.json())

    def test_core_binding_and_hash_mismatches_still_fail_closed(self):
        for variant in ('hash', 'passage', 'question', 'session', 'owner', 'material', 'review_hash'):
            with self.subTest(variant=variant), Harness() as h:
                self.generate(h)
                self.assertEqual(h.evaluate().status_code, 200)
                action = h.action
                if variant in ('hash', 'question'):
                    value = native.decode(action['safe_response']['instruction'])
                    if variant == 'hash':
                        value['reviews'][0]['evidence']['passage_sha256'] = '0' * 64
                        h.rows[0]['review_metadata'] = copy.deepcopy(value['reviews'][0])
                    else:
                        value['questions'][0]['id'] = 'Q2'
                    action['safe_response']['instruction'] = native.PREFIX + json.dumps(value)
                elif variant == 'passage':
                    action['safe_response']['passage'] = 'A different public passage.'
                elif variant == 'review_hash':
                    h.row['answers'][native.BINDING_KEY]['review_sha256'] = '0' * 64
                else:
                    action[variant + '_id'] = OTHER
                before = copy.deepcopy(h.row)
                response = h.browser.get('/api/ai/review/' + SESSION)
                self.assertEqual(response.status_code, 502)
                self.assertNotIn('reading_evidence', response.text)
                self.assertEqual(h.row, before)
                self.assertEqual((h.row['score'], h.writes, len(h.calls)), (100, 1, 2))

    def test_missing_or_invalid_native_distractor_explanation_is_not_invented(self):
        for invalid in (None, 'The correct choice is A.'):
            with self.subTest(invalid=invalid), Harness() as h:
                self.generate(h)
                self.assertEqual(h.evaluate(1).status_code, 200)
                value = native.decode(h.action['safe_response']['instruction'])
                options = value['reviews'][0]['options']
                chosen = next(row for row in options if row['option_index'] == 1)
                if invalid is None:
                    chosen.pop('explanation')
                else:
                    chosen['explanation'] = invalid
                h.rows[0]['review_metadata'] = copy.deepcopy(value['reviews'][0])
                h.action['safe_response']['instruction'] = native.PREFIX + json.dumps(value)
                response = h.browser.get('/api/ai/review/' + SESSION)
                self.assertEqual(response.status_code, 502)
                self.assertNotIn('selected_explanation', response.text)
                self.assertEqual((h.row['score'], h.writes, len(h.calls)), (0, 1, 2))

    def test_client_metadata_cannot_create_or_persist_an_anchor(self):
        with Harness() as h:
            self.generate(h)
            selections = {str(i): row['correct_index'] for i, row in enumerate(h.rows)}
            forged = {'status': 'ANCHORED', 'anchor': {'start': 0, 'end': 6, 'quote': 'FORGED'}}
            rejected = complete(h, {**selections, 'reading_evidence': forged})
            self.assertEqual(rejected.status_code, 400)
            self.assertEqual(h.writes, 0)
            result = complete(h, selections, reading_evidence=forged, review=forged)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertNotIn('FORGED', result.text)
            self.assertNotIn('reading_evidence', json.dumps(h.row['answers']))
            denied = h.browser.get('/api/ai/review/' + SESSION, headers={'x-synthetic-owner': OTHER})
            self.assertEqual(denied.status_code, 403)
            self.assertNotIn('reading_evidence', denied.text)
            self.assertEqual((h.writes, len(h.calls)), (1, 2))

    def test_legacy_history_has_no_claim_of_canonical_anchor_or_distractor_reason(self):
        with Harness() as h:
            self.generate(h)
            h.action = None
            for row in h.rows:
                row['review_metadata'] = None
            result = h.evaluate(1)
            self.assertEqual(result.status_code, 200, result.text)
            body = result.json()
            self.assertEqual(body['score'], 0)
            self.assertNotIn('reading_context', body)
            for row in body['review']['question_reviews']:
                self.assertTrue(row['legacy_review'])
                self.assertNotIn('reading_evidence', row)
                self.assertNotIn('selected_explanation', row)
            self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), body)
            self.assertEqual((h.writes, len(h.calls)), (1, 2))
