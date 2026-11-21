"""Outcome/rubric feedback contracts with mocked providers and persistence."""
import copy
import json
import unittest
from app.services import speaking_feedback, writing_ai_first, writing_v3
from app.services.objective_feedback import feedback, saved_projection, OLD_STRENGTH, OLD_IMPROVEMENT
from test_reading_native_pdf import Harness as ReadingHarness
from test_listening_native_pdf import Harness as ListeningHarness, SESSION
from test_speaking_feedback_contract import good, LEARNER
from test_writing_ai_first import candidate, GOOD, basis


class ObjectiveFeedbackTests(unittest.TestCase):
    def test_existing_canned_feedback_is_projected_without_writes_or_reassessment(self):
        for Harness, skill in ((ReadingHarness, 'reading'), (ListeningHarness, 'listening')):
            with self.subTest(skill=skill), Harness('C2') as h:
                self.assertEqual(h.generate().status_code, 200)
                if skill == 'listening': self.assertEqual(h.prepare().status_code, 200)
                answers = {str(i): (q['correct_index'] + (0 if i == 0 else 1)) % 4 for i,q in enumerate(h.rows)}
                self.assertEqual(h.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': answers}).status_code, 200)
                h.row.update(feedback='You answered 1 of 5 questions correctly.', strengths=[OLD_STRENGTH], improvements=[OLD_IMPROVEMENT])
                before = copy.deepcopy(h.row)
                writes = h.writes
                data = h.browser.get('/api/ai/review/' + SESSION).json()
                self.assertEqual(data['score'], 20)
                self.assertIn('1 of 5', data['feedback'])
                self.assertNotIn(OLD_STRENGTH, data['strengths'])
                self.assertIn('Question 1', ' '.join(data['strengths']))
                self.assertEqual(h.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': answers}).json(), data)
                self.assertEqual(h.row, before)
                self.assertEqual(h.writes, writes)
                self.assertEqual(len(h.calls), 2)

    def test_legacy_projection_never_invents_missing_outcomes_or_changes_other_feedback(self):
        row = {'skill': 'reading', 'score': 20, 'strengths': [OLD_STRENGTH], 'improvements': [OLD_IMPROVEMENT]}
        result = saved_projection(row, None)
        self.assertFalse(result['strengths'])
        self.assertFalse(result['improvements'])
        self.assertIn('20%', result['feedback'])
        self.assertNotRegex(json.dumps(result).lower(), r'audio|replay|inference|grammar')
        self.assertEqual(saved_projection({**row, 'strengths': ['Original specific strength'], 'improvements': ['Original specific advice']}, None), {})

    def test_legacy_unknown_types_and_feature_availability_are_not_invented(self):
        outcomes = [{'correct': True, 'type': None}, {'correct': False, 'type': 'unknown'}]
        for transcript in (False, True):
            result = feedback('listening', outcomes, transcript_available=transcript)
            text = json.dumps(result)
            self.assertNotIn('Replay', text)
            self.assertEqual('transcript' in text, transcript)
            self.assertNotRegex(text, r'Inference|Vocabulary|Main idea')
            self.assertIn('Question 1', result['strengths'][0])
            self.assertIn('Question 2', result['improvements'][0])

    def test_all_six_scores_preserve_grading_saved_review_and_same_submission(self):
        for Harness, skill in ((ReadingHarness, 'reading'), (ListeningHarness, 'listening')):
            for correct in range(6):
                with self.subTest(skill=skill, correct=correct), Harness('C2') as h:
                    self.assertEqual(h.generate().status_code, 200)
                    if skill == 'listening': self.assertEqual(h.prepare().status_code, 200)
                    writes_before_evaluation = h.writes
                    answers = {str(i): (q['correct_index'] + (0 if i < correct else 1)) % 4 for i,q in enumerate(h.rows)}
                    response = h.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': answers})
                    self.assertEqual(response.status_code, 200)
                    data = response.json()
                    self.assertEqual(data['score'], correct * 20)
                    self.assertEqual(data['score_breakdown'], {'comprehension': correct * 20})
                    self.assertEqual(data['review']['correct_count'], correct)
                    self.assertEqual(len(h.calls), 2)
                    self.assertEqual(h.writes, writes_before_evaluation + 1)
                    text = json.dumps({k: data[k] for k in ('feedback', 'strengths', 'improvements')})
                    self.assertNotIn('Good comprehension', text)
                    self.assertIn(f'{correct} of 5', data['feedback'])
                    if skill == 'reading':
                        self.assertNotRegex(text.lower(), r'audio|replay|transcript|speaking|writing')
                    if correct == 0: self.assertFalse(data['strengths'])
                    if correct == 1:
                        self.assertIn('Question 1', ' '.join(data['strengths']))
                        self.assertNotRegex(text.lower(), r'excellent|mastery|strong comprehension')
                    if correct == 5: self.assertFalse(data['improvements'])
                    else:
                        self.assertTrue(data['improvements'])
                        self.assertIn(f'Question {correct + 1}', ' '.join(data['improvements']))
                    saved = h.browser.get('/api/ai/review/' + SESSION)
                    retry = h.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': answers})
                    self.assertEqual(saved.json(), data)
                    self.assertEqual(retry.json(), data)
                    self.assertEqual(h.writes, writes_before_evaluation + 1)
                    self.assertEqual(len(h.calls), 2)


class ProductiveFeedbackTests(unittest.TestCase):
    def test_speaking_low_medium_high_preserve_actual_criterion_feedback(self):
        for score in (20, 60, 90):
            with self.subTest(score=score):
                data = good(issue=True)
                data['score'] = score
                data['feedback'] = 'Your response describes watering plants. Check the verb after I.'
                for name in data['score_breakdown']: data['score_breakdown'][name] = score
                for row in data['criteria_reviews']: row['score'] = score
                review = speaking_feedback.parse(data, LEARNER)
                self.assertEqual([r['score'] for r in review['criteria_reviews']], [score] * 4)
                self.assertEqual(data['strengths'], ['You give a daily action and a place.'])
                self.assertNotRegex(json.dumps(data).lower(), r'replay|passage|pronunciation|accent')
                self.assertEqual(review['criteria_reviews'][1]['evidence_from_student_answer'], 'I waters my plants every morning.')

    def test_writing_low_medium_high_fields_come_from_validated_rubric(self):
        for mode in ('low', 'medium', 'high'):
            with self.subTest(mode=mode):
                env, catalog, packet = candidate(weak=mode == 'low')
                if mode == 'medium':
                    for name, row in packet['criteria'].items():
                        row.update(score=60, performance_basis=basis(name, env, 'LIMITED_DEMONSTRATION'),
                                   guidance='Develop the task-relevant point identified in this criterion.')
                review = writing_ai_first.resolve(packet, catalog, GOOD, writing_v3.task.public(env))
                fields = writing_ai_first.fields(review)
                self.assertEqual(fields['score_breakdown'], {k: v['score'] for k, v in packet['criteria'].items()})
                self.assertEqual(fields['strengths'], [k.capitalize() + ': ' + v['strength'] for k, v in packet['criteria'].items() if v['strength']])
                self.assertEqual(fields['improvements'], [k.capitalize() + ': ' + v['guidance'] for k, v in packet['criteria'].items() if v['guidance']])
                self.assertNotRegex(json.dumps(fields).lower(), r'replay|audio|pronunciation')
                self.assertEqual(writing_ai_first.fields(copy.deepcopy(review)), fields)


if __name__ == '__main__': unittest.main()
