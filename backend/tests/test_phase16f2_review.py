"""Offline review acceptance: real routes, mocked persistence and AI transport."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.services.learning_review import objective_review, parse_corrective_feedback, REVIEW_KEY, CRITERIA
from app.services.openai_service import evaluate_writing, evaluate_speaking, EvaluationResult
from test_phase16_security import USER, OTHER, SESSION, IDENTITY, ACTIVE

# Valid HTTP Writing fixture under the approved 20-word submit minimum. The
# quoted grammar fragment is unchanged; this remains entirely synthetic.
ANSWER = 'I go campus every morning. I study English. I read my notes and practice with my classmates before the lesson begins.'
PASSAGE = 'Maria wakes at 5:30 AM. She carries a blue bag.'
ROWS = [{'question_index': i, 'question_text': f'Question {i}', 'options': ['5:30 AM', '6:00 AM', '7:00 AM', '8:00 AM'], 'correct_index': 0, 'reading_passage': PASSAGE} for i in range(5)]


def feedback():
    details = [{'criterion': c, 'score': 70, 'what_was_good': 'The ideas are clear.', 'issue': None,
                'evidence_from_student_answer': None, 'correction': None, 'explanation': 'This was handled well.',
                'improved_example': None, 'practice_tip': 'Keep expressing one idea per sentence.'} for c in CRITERIA]
    details[1].update(issue='Missing to before the destination.', evidence_from_student_answer='I go campus every morning.',
                      correction='I go to campus every morning.', explanation='Use to before the destination: go to + place.',
                      improved_example='I go to campus every morning.', practice_tip='Practice go to + place.')
    for row in details: row['correction_operation'] = None
    details[1]['correction_operation'] = {'original': 'I go campus every morning.', 'occurrence': 0,
        'start': 5, 'end': 5, 'replacement': 'to ', 'kind': 'DESTINATION_TO'}
    return {'score': 70, 'feedback': 'Your ideas are clear. Add to after go.', 'strengths': ['Clear ideas.'],
            'improvements': ['Practice go to + place.'], 'score_breakdown': {c: 70 for c in CRITERIA},
            'criteria_reviews': details, 'improved_version': ANSWER.replace('go campus', 'go to campus')}


class QualityTests(unittest.TestCase):
    def test_three_correct_all_five_reviews_exact_evidence(self):
        review = objective_review(ROWS, {str(i): 0 if i < 3 else 1 for i in range(5)}, 'reading')
        self.assertEqual(review['correct_count'], 3)
        self.assertEqual(len(review['question_reviews']), 5)
        for q in review['question_reviews']:
            self.assertIn(q['evidence'], PASSAGE)
            self.assertTrue(q['explanation'])
            self.assertEqual(q['correct_answer'], '5:30 AM')
            self.assertNotIn('correct_index', q)

    def test_inference_does_not_invent_quote(self):
        rows = copy.deepcopy(ROWS); rows[0]['options'][0] = 'She likes mornings'
        review = objective_review(rows, {str(i): 0 for i in range(5)}, 'reading')
        self.assertIsNone(review['question_reviews'][0]['evidence'])
        self.assertIn('No exact supporting sentence', review['question_reviews'][0]['explanation'])

    def test_writing_exact_fragment_and_no_manufactured_good_criterion_issue(self):
        result = parse_corrective_feedback(feedback(), ANSWER, False)
        self.assertIn(result['criteria_reviews'][1]['evidence_from_student_answer'], ANSWER)
        self.assertEqual(result['criteria_reviews'][1]['correction'], 'I go to campus every morning.')
        self.assertIsNone(result['criteria_reviews'][0]['issue'])
        self.assertIsNone(result['criteria_reviews'][0]['correction'])

    def test_invented_quote_rejected(self):
        data = feedback(); data['criteria_reviews'][1]['evidence_from_student_answer'] = 'I never said this.'
        with self.assertRaises(ValueError): parse_corrective_feedback(data, ANSWER, False)

    def test_fake_correction_for_good_criterion_rejected(self):
        data = feedback(); data['criteria_reviews'][0]['correction'] = 'An invented correction'
        with self.assertRaises(ValueError): parse_corrective_feedback(data, ANSWER, False)

    def test_speaking_prohibited_claims_rejected_in_all_generated_fields(self):
        for claim in ('pronunciation accuracy', 'Your accent', 'better intonation', 'speech rate', 'audio quality', 'You spoke too quickly', 'fluency timing', 'microphone quality', 'You talk too fast', 'Your speaking speed is high'):
            for field in ('feedback', 'improved_version'):
                with self.subTest(claim=claim, field=field):
                    data = feedback(); data[field] = claim
                    with self.assertRaises(ValueError): parse_corrective_feedback(data, ANSWER, True)
            for field in ('strengths', 'improvements'):
                data = feedback(); data[field] = [claim]
                with self.assertRaises(ValueError): parse_corrective_feedback(data, ANSWER, True)
            data = feedback(); data['criteria_reviews'][1]['explanation'] = claim
            with self.assertRaises(ValueError): parse_corrective_feedback(data, ANSWER, True)
        data = feedback(); data['criteria_reviews'][1]['practice_tip'] = 'Speak slowly.'
        with self.assertRaises(ValueError): parse_corrective_feedback(data, ANSWER, True)

    def test_speaking_valid_transcript_correction(self):
        self.assertIn('transcript text only', parse_corrective_feedback(feedback(), ANSWER, True)['basis'])

    def test_one_call_scores_and_review_cefr_prompt(self):
        for speaking in (False, True):
            create = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(feedback())))]))
            client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
            with patch('app.services.openai_service._get_client', return_value=client), patch('app.services.speaking_feedback.verify',new_callable=AsyncMock,return_value=True):
                fn = evaluate_speaking if speaking else evaluate_writing
                result = asyncio.run(fn('Describe your morning.', ANSWER, 'A2'))
            self.assertEqual(result.score, 70); self.assertEqual(create.await_count, 1)
            self.assertEqual(len(result.review['criteria_reviews']), 4)
            if speaking:
                self.assertEqual(json.loads(create.call_args.kwargs['messages'][1]['content'])['level'],'A2')
            else:
                self.assertIn('short simple sentences', create.call_args.kwargs['messages'][0]['content'])

    def test_invalid_model_output_only_one_retry(self):
        create = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{}'))]))
        with patch('app.services.openai_service._get_client', return_value=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))):
            with self.assertRaises(ValueError): asyncio.run(evaluate_writing('Prompt', ANSWER, 'B2'))
        self.assertEqual(create.await_count, 2)


class RouteTests(unittest.TestCase):
    def setUp(self):
        legacy=patch('app.services.writing_task.load',return_value=None);legacy.start();self.addCleanup(legacy.stop)
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        self.profile = patch('app.core.authorization.supabase_get_one', return_value=ACTIVE)
        self.profile.start(); self.addCleanup(self.profile.stop)

    def tearDown(self):
        app.dependency_overrides.clear(); self.client.close()

    def session(self, score=0, skill='listening', **extra):
        return dict(id=SESSION, student_id=USER, skill=skill, score=score, answers={str(i): 1 for i in range(5)}, **extra)

    def test_reading_evaluation_60_persisted_before_review_no_stored_keys(self):
        with patch('app.routes.evaluate.supabase_get_one', return_value=self.session(None, 'reading')), patch('app.routes.evaluate.supabase_select', return_value=ROWS), patch('app.routes.evaluate.supabase_update_one', return_value={'id': SESSION}) as update:
            response = self.client.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': {str(i): 0 if i < 3 else 1 for i in range(5)}})
        self.assertEqual(response.status_code, 200); self.assertEqual(response.json()['score'], 60)
        self.assertEqual(len(response.json()['review']['question_reviews']), 5)
        self.assertNotIn('correct_index', response.text)
        self.assertNotIn('correct_answer', json.dumps(update.call_args.kwargs['data']))
        self.assertNotIn(REVIEW_KEY, update.call_args.kwargs['data']['answers'])

    def test_failed_persistence_returns_no_review(self):
        with patch('app.routes.evaluate.supabase_get_one', return_value=self.session(None, 'reading')), patch('app.routes.evaluate.supabase_select', return_value=ROWS), patch('app.routes.evaluate.supabase_update_one', return_value=None):
            response = self.client.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': {str(i): 0 for i in range(5)}})
        self.assertEqual(response.status_code, 409); self.assertNotIn(PASSAGE, response.text); self.assertNotIn('correct_answer', response.text)

    def test_zero_completed_listening_review_allowed(self):
        with patch('app.routes.evaluate.supabase_get_one', return_value=self.session()), patch('app.routes.evaluate.supabase_select', return_value=ROWS):
            response = self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(response.status_code, 200); self.assertEqual(response.json()['score'], 0)
        self.assertEqual(response.json()['review']['transcript'], PASSAGE)
        self.assertNotIn('correct_index', response.text)

    def test_null_denied_before_questions_read(self):
        with patch('app.routes.evaluate.supabase_get_one', return_value=self.session(None)), patch('app.routes.evaluate.supabase_select') as questions:
            response = self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(response.status_code, 409); questions.assert_not_called(); self.assertNotIn(PASSAGE, response.text)

    def test_wrong_owner_denied_before_questions(self):
        row = self.session(); row['student_id'] = OTHER
        with patch('app.routes.evaluate.supabase_get_one', return_value=row), patch('app.routes.evaluate.supabase_select') as questions:
            response = self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(response.status_code, 403); questions.assert_not_called()

    def test_teacher_admin_and_inactive_denied(self):
        for profile in ({**ACTIVE, 'role': 'teacher'}, {**ACTIVE, 'role': 'admin'}, {**ACTIVE, 'status': 'Inactive'}):
            with patch('app.core.authorization.supabase_get_one', return_value=profile), patch('app.routes.evaluate.supabase_get_one') as read:
                response = self.client.get(f'/api/ai/review/{SESSION}')
            self.assertEqual(response.status_code, 403); read.assert_not_called()

    def test_anonymous_denied(self):
        app.dependency_overrides.clear()
        with patch('app.routes.evaluate.supabase_get_one') as read:
            response = self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(response.status_code, 401); read.assert_not_called()

    def test_historical_missing_answers_no_fabricated_review(self):
        row = self.session(60, 'reading'); row['answers'] = None; row['feedback'] = 'Historical feedback'
        with patch('app.routes.evaluate.supabase_get_one', return_value=row), patch('app.routes.evaluate.supabase_select', return_value=ROWS):
            response = self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(response.status_code, 200); self.assertIsNone(response.json()['review'])
        self.assertEqual(response.json()['feedback'], 'Historical feedback')

    def test_productive_feedback_persisted_recovered_and_client_metadata_ignored(self):
        for skill in ('writing', 'speaking'):
            review = parse_corrective_feedback(feedback(), ANSWER, skill == 'speaking')
            result = EvaluationResult(70, 'Feedback', [], [], {c: 70 for c in CRITERIA}, review)
            from speaking_test_support import established, RECEIPT
            pending = self.session(None, skill)
            if skill == 'speaking': pending = established(pending, ANSWER)
            with patch('app.routes.evaluate.supabase_get_one', side_effect=lambda table,*a,**k: {'question_text':'Prompt'} if table=='exercise_questions' else pending), patch(f'app.routes.evaluate.evaluate_{skill}', new_callable=AsyncMock, return_value=result), patch('app.routes.evaluate.supabase_update_one', return_value={'id': SESSION}) as update, patch('app.routes.evaluate.load_speaking_source',return_value=None):
                response = self.client.post('/api/ai/evaluate', json={'session_id': SESSION, 'answer': ANSWER, **({'transcription_receipt': RECEIPT} if skill=='speaking' else {}), 'answers': {REVIEW_KEY: {'forged': True}}})
            self.assertEqual(response.status_code, 200)
            saved = update.call_args.kwargs['data']; self.assertEqual(saved['answers'][REVIEW_KEY], review)
            row = self.session(70, skill); row['answers'] = saved['answers']
            if skill == 'speaking':
                # Reconstruct the complete durable row, including the server
                # transcript and four scores now required for trusted details.
                row.update(writing_text=saved['writing_text'],score_breakdown=saved['score_breakdown'])
            with patch('app.routes.evaluate.supabase_get_one', return_value=row):
                response = self.client.get(f'/api/ai/review/{SESSION}')
            self.assertEqual(response.json()['review'], review)

if __name__ == '__main__': unittest.main()
