"""Saved Listening review through synthetic ASGI, database and audio fixtures."""
from copy import deepcopy
import hashlib
import json
import unittest

from app.services import listening_native as native
from app.services.learning_review import objective_review
from test_listening_native_pdf import Harness, OTHER, SCRIPT, SESSION


def submit(harness, selections, **extra):
    return harness.browser.post('/api/ai/evaluate', json={
        'session_id': SESSION, 'answers': selections, **extra,
    })


def history(harness, owner=None):
    headers = {'x-synthetic-owner': owner} if owner else {}
    return harness.browser.get('/api/ai/review/' + SESSION, headers=headers)


def stored_task(harness):
    return native.decode(harness.rows[0]['reading_passage'])


def replace_snapshot(harness, value):
    raw = native.PREFIX + json.dumps(value, ensure_ascii=False)
    for row in harness.rows:
        row['reading_passage'] = raw


class ListeningScriptEvidenceTests(unittest.TestCase):
    def prepare(self, h):
        generated = h.generate()
        self.assertEqual(generated.status_code, 200, generated.text)
        self.assertIsNone(generated.json()['script'])
        self.assertNotIn('listening_evidence', generated.text)
        self.assertEqual(h.prepare().status_code, 200)
        self.assertEqual(h.audio.await_args.args[:2], (h.data['script'], h.level))
        h.audio.assert_awaited_once()

    def test_all_levels_and_scores_keep_keys_explanations_and_saved_review(self):
        for level in native.LEVELS:
            for count in range(6):
                with self.subTest(level=level, correct=count), Harness(level) as h:
                    self.prepare(h)
                    original_rows = deepcopy(h.rows)
                    task = stored_task(h)
                    receipt = deepcopy(h.row['answers'][native.AUDIO_KEY])
                    selections = {
                        str(i): (q['correct_index'] + (0 if i < count else 1 + i % 3)) % 4
                        for i, q in enumerate(task['questions'])
                    }
                    h.lost_ack = count % 2 == 0
                    response = submit(h, selections)
                    self.assertEqual(response.status_code, 200, response.text)
                    body = response.json()
                    self.assertEqual(body['score'], count * 20)
                    self.assertEqual(body['score_breakdown'], {'comprehension': count * 20})
                    self.assertEqual(body['listening_context']['level'], level)
                    self.assertTrue(body['listening_context']['audio_review_available'])
                    review = body['review']
                    self.assertEqual(review['transcript'], SCRIPT)
                    self.assertEqual((review['total_questions'], review['correct_count']), (5, count))
                    self.assertEqual(len(review['question_reviews']), 5)
                    for i, (row, q) in enumerate(zip(review['question_reviews'], task['questions'])):
                        chosen = selections[str(i)]
                        key = original_rows[i]['correct_index']
                        self.assertEqual((row['question_index'], row['question_id']), (i, f'Q{i+1}'))
                        self.assertEqual(row['question'], q['question'])
                        self.assertEqual((row['selected_option'], row['selected_answer']), (chosen, q['options'][chosen]))
                        self.assertEqual(row['correct_answer'], q['options'][key])
                        self.assertIs(row['is_correct'], i < count)
                        self.assertEqual(row['explanation'], q['explanation'])
                        self.assertEqual(row['selected_explanation'], None if i < count else q['option_explanations'][chosen])
                        proof = row['listening_evidence']
                        self.assertEqual(proof['script_sha256'], hashlib.sha256(SCRIPT.encode('utf-8')).hexdigest())
                        if q['type'] == 'main_idea':
                            self.assertEqual((proof['scope'], proof['status']), ('WHOLE_SCRIPT', 'GLOBAL_CONTEXT'))
                            self.assertIsNone(row['evidence'])
                            self.assertIsNone(proof['anchor'])
                        else:
                            self.assertEqual((proof['scope'], proof['status']), ('LOCAL', 'ANCHORED'))
                            self.assertEqual(row['evidence'], q['evidence'])
                    self.assertEqual(history(h).json(), body)
                    self.assertEqual(submit(h, selections).json(), body)
                    self.assertEqual(h.rows, original_rows)
                    self.assertEqual(h.row['answers'], {**selections, native.AUDIO_KEY: receipt})
                    self.assertEqual((h.row['score'], h.writes, len(h.calls), h.downloads), (count * 20, 2, 2, 1))
                    h.audio.assert_awaited_once()
                    self.assertEqual(h.tts_calls, [])
                    self.assertNotIn('correct_index', response.text)
                    self.assertNotIn('audio_sha256', response.text)

    def test_exact_unicode_code_points_preserve_script_and_whitespace(self):
        with Harness() as h:
            prefix = '  The display shows a 🌱 seedling.\r\n\r\n'
            quote = 'The sign reads Cafe\u0301 beside the plant.\r\n\tThe roots need water\u00a0from the soil.'
            h.data['script'] = prefix + quote + '\r\n  The leaves use sunlight to make food.  '
            h.data['questions'][0]['evidence'] = quote
            for q in h.data['questions'][1:]:
                q['evidence'] = 'The leaves use sunlight to make food.'
            self.prepare(h)
            result = h.evaluate()
            self.assertEqual(result.status_code, 200, result.text)
            review = result.json()['review']
            self.assertEqual(review['transcript'], h.data['script'])
            row = review['question_reviews'][0]
            self.assertEqual(row['evidence'], quote)
            self.assertEqual(row['listening_evidence'], {
                'version': 1, 'scope': 'LOCAL', 'status': 'ANCHORED',
                'script_sha256': hashlib.sha256(h.data['script'].encode('utf-8')).hexdigest(),
                'anchor': {'offset_unit': 'UNICODE_CODE_POINT', 'start': len(prefix),
                           'end': len(prefix) + len(quote), 'quote': quote},
            })

    def test_repeated_dialogue_and_overlapping_quotes_have_no_guessed_position(self):
        scenarios = (
            ('Ava: The roots need water.\r\nMilo: The leaves use sunlight.\r\n'
             'Ava: The roots need water.\r\nMilo: We can water the plant later.', 'The roots need water.'),
            ('The class repeated the roots and the roots and the roots. '
             'The roots need water from the soil. The leaves use sunlight to make food.',
             'the roots and the roots'),
        )
        for script, quote in scenarios:
            with self.subTest(quote=quote), Harness() as h:
                h.data['script'] = script
                for q in h.data['questions']:
                    q['evidence'] = quote
                self.prepare(h)
                response = h.evaluate(1)
                self.assertEqual(response.status_code, 200, response.text)
                local, global_context = response.json()['review']['question_reviews'][:2]
                self.assertEqual(local['evidence'], quote)
                self.assertEqual(local['listening_evidence']['status'], 'AMBIGUOUS')
                self.assertIsNone(local['listening_evidence']['anchor'])
                self.assertEqual(global_context['listening_evidence']['status'], 'GLOBAL_CONTEXT')
                self.assertIsNone(global_context['listening_evidence']['anchor'])
                self.assertIsNone(global_context['evidence'])
                self.assertEqual(response.json()['score'], 0)

    def test_dialogue_labels_and_cross_turn_excerpts_do_not_get_anchors(self):
        with Harness() as h:
            h.data['script'] = ('Ava: The roots need water.\r\nMilo: The leaves use sunlight.\r\n'
                                'Ava: The soil is dry.\r\nMilo: We can water the plant later.')
            for q, quote in zip(h.data['questions'], (
                'Milo: The leaves', 'The soil is dry.', 'The roots need water.\r\nMilo: The leaves',
                'The leaves use sunlight.', 'We can water the plant later.',
            )):
                q['evidence'] = quote
            self.prepare(h)
            response = h.evaluate(1)
            self.assertEqual(response.status_code, 200, response.text)
            body = response.json()
            rows = body['review']['question_reviews']
            task = stored_task(h)
            for index in (0, 2):
                row = rows[index]
                self.assertEqual(row['listening_evidence']['status'], 'UNAVAILABLE')
                self.assertIsNone(row['listening_evidence']['anchor'])
                self.assertIsNone(row['evidence'])
                self.assertEqual(row['explanation'], task['questions'][index]['explanation'])
                self.assertEqual(row['selected_explanation'], task['questions'][index]['option_explanations'][row['selected_option']])
            self.assertEqual(rows[3]['listening_evidence']['status'], 'ANCHORED')
            self.assertEqual(body['score'], 0)
            self.assertEqual(history(h).json(), body)
            h.audio.assert_awaited_once()

    def test_corrupt_receipt_source_question_and_session_fail_closed(self):
        for mismatch in ('script_hash', 'task_hash', 'session', 'owner', 'material', 'action',
                         'cefr', 'script', 'quote', 'offset', 'question', 'pdf_hash'):
            with self.subTest(mismatch=mismatch), Harness() as h:
                self.prepare(h)
                self.assertEqual(h.evaluate().status_code, 200)
                if mismatch in ('script_hash', 'task_hash', 'session'):
                    key = {'script_hash': 'script_sha256', 'task_hash': 'task_sha256', 'session': 'session_id'}[mismatch]
                    h.row['answers'][native.AUDIO_KEY][key] = OTHER
                elif mismatch in ('owner', 'material', 'action', 'cefr'):
                    key = {'owner': 'owner_id', 'material': 'material_id', 'action': 'action_id', 'cefr': 'cefr_level'}[mismatch]
                    h.action[key] = 'A1' if mismatch == 'cefr' else OTHER
                elif mismatch == 'question':
                    h.rows[1]['question_text'] = 'This question changed after audio preparation.'
                else:
                    value = stored_task(h)
                    if mismatch == 'script':
                        value['script'] += ' The class can use this later.'
                    elif mismatch == 'quote':
                        value['questions'][0]['evidence'] = 'This text is not in the saved script.'
                    elif mismatch == 'offset':
                        value['questions'][0]['anchor'] = {'start': 0, 'end': 1}
                    else:
                        value['source']['sha256'] = '0' * 64
                    replace_snapshot(h, value)
                result = history(h)
                self.assertEqual(result.status_code, 502)
                self.assertNotIn('listening_evidence', result.text)
                self.assertEqual((h.row['score'], h.writes, len(h.calls), h.downloads), (100, 2, 2, 1))
                h.audio.assert_awaited_once()

    def test_missing_or_invalid_native_option_explanations_never_get_invented(self):
        for invalid in ('missing', 'short_array', 'blank', 'null'):
            with self.subTest(invalid=invalid), Harness() as h:
                self.prepare(h)
                self.assertEqual(h.evaluate(1).status_code, 200)
                value = stored_task(h)
                question = value['questions'][0]
                index = (question['correct_index'] + 1) % 4
                if invalid == 'missing':
                    del question['option_explanations']
                elif invalid == 'short_array':
                    question['option_explanations'].pop(index)
                else:
                    question['option_explanations'][index] = None if invalid == 'null' else '  '
                replace_snapshot(h, value)
                self.assertEqual(history(h).status_code, 502)
                self.assertEqual((h.row['score'], h.writes, len(h.calls)), (0, 2, 2))

    def test_client_metadata_cannot_create_anchors_or_bypass_owner(self):
        with Harness() as h:
            self.prepare(h)
            selections = {str(i): q['correct_index'] for i, q in enumerate(h.rows)}
            forged = {'anchor': {'start': 0, 'end': 42, 'quote': 'Forged'}, 'status': 'ANCHORED'}
            self.assertEqual(submit(h, {**selections, 'listening_evidence': forged}).status_code, 400)
            self.assertEqual((h.writes, h.row['score']), (1, None))
            response = submit(h, selections, listening_evidence=forged, review=forged, score=0)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()['score'], 100)
            self.assertNotIn('Forged', response.text)
            self.assertNotIn('listening_evidence', json.dumps(h.row['answers']))
            self.assertEqual(history(h, OTHER).status_code, 403)
            self.assertEqual(history(h).json(), response.json())
            self.assertEqual((h.writes, len(h.calls)), (2, 2))

    def test_legacy_history_keeps_saved_review_without_anchor_claims(self):
        with Harness() as h:
            self.assertEqual(h.generate().status_code, 200)
            for row in h.rows:
                row['reading_passage'] = SCRIPT
            h.action = None
            selections = {str(i): (q['correct_index'] + 1) % 4 for i, q in enumerate(h.rows)}
            expected = objective_review(h.rows, selections, 'listening')
            response = submit(h, selections)
            self.assertEqual(response.status_code, 200, response.text)
            body = response.json()
            self.assertEqual(body['score'], 0)
            self.assertEqual(body['review'], expected)
            self.assertNotIn('listening_context', body)
            self.assertNotIn('listening_evidence', response.text)
            self.assertNotIn('selected_explanation', response.text)
            self.assertEqual(history(h).json(), body)
            self.assertEqual(submit(h, selections).json(), body)
            self.assertEqual((h.writes, len(h.calls)), (1, 2))
            h.audio.assert_not_awaited()
