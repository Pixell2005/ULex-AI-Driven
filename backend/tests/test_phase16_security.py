"""Offline regressions for existing Phase 15 boundaries; no live writes or AI calls.

Run from backend: .venv/Scripts/python.exe -m unittest discover -s tests -v
The original reported 35-test Phase 15F suite is not present in this checkout.
"""
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.core.auth import AuthenticatedUser, get_current_user
from app.core.authorization import require_material_access, require_session_owner
from app.routes.ai import ExerciseResponse
from app.routes.evaluate import EvaluateResponse
from app.services.openai_service import EvaluationResult

USER = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
SESSION = "33333333-3333-4333-8333-333333333333"
MATERIAL = "44444444-4444-4444-8444-444444444444"
ACTIVE = {"id": USER, "role": "student", "status": "Active"}
IDENTITY = AuthenticatedUser(USER, "test@example.invalid")


class SecurityTests(unittest.TestCase):
    def setUp(self):
        legacy=patch('app.services.writing_task.load',return_value=None);legacy.start();self.addCleanup(legacy.stop)
        app.dependency_overrides.clear()
        self.client = TestClient(app)
        self.question_read = patch("app.routes.evaluate.supabase_select", return_value=[{"question_index": 0, "question_text": "Test question", "correct_index": 1, "options": ["A", "B", "C", "D"]}])
        self.question_read.start()
        self.addCleanup(self.question_read.stop)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.close()

    def sign_in(self):
        app.dependency_overrides[get_current_user] = lambda: IDENTITY

    def test_invalid_bearer_rejected(self):
        with patch("app.core.auth.httpx.AsyncClient") as factory:
            client = factory.return_value.__aenter__.return_value
            client.get = AsyncMock(return_value=type("Response", (), {"status_code": 401})())
            response = self.client.post("/api/ai/evaluate", headers={"Authorization": "Bearer invalid-test-token"}, json={"session_id": SESSION, "answer": "0"})
        self.assertEqual(response.status_code, 401)

    def test_student_cannot_evaluate_other_session(self):
        self.sign_in()
        with patch("app.routes.evaluate.supabase_get_one", return_value={"id": SESSION, "student_id": OTHER, "skill": "writing"}), patch("app.core.authorization.supabase_get_one", return_value=ACTIVE), patch("app.routes.evaluate.evaluate_writing", new_callable=AsyncMock) as ai:
            response = self.client.post("/api/ai/evaluate", json={"session_id": SESSION, "answer": "test"})
            ai.assert_not_called()
        self.assertEqual(response.status_code, 403)

    def test_unenrolled_student_blocked_before_pdf_or_ai(self):
        self.sign_in()
        with patch("app.routes.ai.supabase_get_one", return_value={"id": MATERIAL, "class_id": OTHER}), patch("app.core.authorization.supabase_get_one", side_effect=[ACTIVE, None]), patch("app.routes.ai.extract_from_private_storage") as pdf, patch("app.routes.ai.generate_exercise", new_callable=AsyncMock) as ai:
            response = self.client.post("/api/ai/exercise", json={"action_id": SESSION, "material_id": MATERIAL, "level": "B1", "skill": "reading"})
            pdf.assert_not_called()
            ai.assert_not_called()
        self.assertEqual(response.status_code, 403)

    def test_response_models_exclude_answer_keys(self):
        self.assertNotIn("correct_index", ExerciseResponse.model_fields)
        self.assertNotIn("correct_index", EvaluateResponse.model_fields)

    def test_admin_session_exception_preserved(self):
        with patch("app.core.authorization.supabase_get_one", return_value={**ACTIVE, "role": "admin"}):
            require_session_owner(IDENTITY, {"student_id": OTHER})

    def test_teacher_material_owner_allowed(self):
        with patch("app.core.authorization.supabase_get_one", side_effect=[{**ACTIVE, "role": "teacher"}, {"teacher_id": USER}]):
            require_material_access(IDENTITY, {"class_id": OTHER, "added_by": OTHER})

    def test_inactive_material_owner_denied(self):
        with patch("app.core.authorization.supabase_get_one", return_value={**ACTIVE, "status": "Inactive"}):
            with self.assertRaises(HTTPException) as raised:
                require_material_access(IDENTITY, {"added_by": USER})
        self.assertEqual(raised.exception.status_code, 403)


def missing_auth(path, body=None, files=None):
    def check(self):
        response = self.client.post(path, json=body, files=files)
        self.assertEqual(response.status_code, 401)
    return check

for name, path, body, files in [
    ("exercise", "/api/ai/exercise", {"action_id": SESSION, "material_id": MATERIAL, "level": "B1", "skill": "reading"}, None),
    ("evaluate", "/api/ai/evaluate", {"session_id": SESSION, "answer": "0"}, None),
    ("tts", "/api/ai/tts", {"text": "Hello", "level": "B1"}, None),
    ("transcribe", "/api/ai/transcribe", None, {"audio": ("test.webm", b"test", "audio/webm")}),
]:
    setattr(SecurityTests, f"test_missing_auth_{name}", missing_auth(path, body, files))


def inactive_audio(path, files=None):
    def check(self):
        self.sign_in()
        with patch("app.core.authorization.supabase_get_one", return_value={**ACTIVE, "status": "Inactive"}):
            response = self.client.post(path, files=files, json=None if files else {"text": "Hello", "level": "B1"})
        self.assertEqual(response.status_code, 403)
    return check

SecurityTests.test_inactive_tts = inactive_audio("/api/ai/tts")
SecurityTests.test_inactive_transcribe = inactive_audio("/api/ai/transcribe", {"audio": ("test.webm", b"test", "audio/webm")})


def evaluate_skill(skill):
    def check(self):
        self.sign_in()
        answer = "1" if skill in ("reading", "listening") else "An English response."
        if skill == 'writing':
            answer = 'This synthetic response describes a study routine and explains how practice and careful review help a learner understand the lesson.'
        result = EvaluationResult(score=75, feedback="Test feedback", strengths=["Content"], improvements=["Grammar"], score_breakdown={"content": 75})
        from speaking_test_support import established, RECEIPT
        from app.services.speaking_state import FILTER
        row={"id": SESSION, "student_id": USER, "skill": skill, "cefr_level_at_session": "B1"}
        if skill=='writing':row.update(material_id=MATERIAL,score=None,writing_text=None,score_breakdown=None,answers={})
        if skill=='speaking': row=established(row,answer)
        def commit(table,filters,data):
            if skill not in ('writing','speaking'):return {'id':SESSION}
            if skill=='speaking':
                row.update(data);return dict(row)
            self.assertEqual(table,'practice_sessions')
            self.assertEqual(filters,{'id':SESSION,'student_id':USER,'score':None})
            self.assertIsNone(row['score'])
            row.update(data)
            return dict(row)
        with patch("app.routes.evaluate.supabase_get_one", side_effect=lambda table,*a,**k: {"id": OTHER,"question_text":"Test question","correct_index":1} if table=='exercise_questions' else row), patch("app.core.authorization.supabase_get_one", return_value=ACTIVE), patch("app.routes.evaluate.supabase_update_one", side_effect=commit) as update, patch("app.routes.evaluate.evaluate_writing", new_callable=AsyncMock, return_value=result) as writing, patch("app.routes.evaluate.evaluate_speaking", new_callable=AsyncMock, return_value=result) as speaking, patch('app.routes.evaluate.load_speaking_source',return_value=None):
            response = self.client.post("/api/ai/evaluate", json={"session_id": SESSION, "answer": answer, **({'transcription_receipt':RECEIPT} if skill=='speaking' else {}), "duration_seconds": 10, "answers": {"0": 1}})
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("correct_index", response.json())
            self.assertEqual(response.json()["score"], 100 if skill in ("reading", "listening") else 75)
            from app.services.speaking_lifecycle import FILTER as lifecycle_filter
            self.assertEqual(update.call_args.kwargs["filters"], {"id": SESSION, "student_id": USER, "score": None, **({FILTER:RECEIPT,'skill':'speaking',lifecycle_filter:None} if skill=='speaking' else {})})
            if skill=='speaking': self.assertNotIn('duration_seconds',update.call_args.kwargs['data'])
            else: self.assertEqual(update.call_args.kwargs["data"]["duration_seconds"], 10)
            if skill == "speaking":
                speaking.assert_awaited_once_with(question="Test question", transcript=answer, level="B1",source=None)
            elif skill == "writing":
                writing.assert_awaited_once()
            else:
                speaking.assert_not_called()
                writing.assert_not_called()
    return check

for skill in ("reading", "writing", "listening", "speaking"):
    setattr(SecurityTests, f"test_evaluate_{skill}_persists_same_session", evaluate_skill(skill))

if __name__ == "__main__":
    unittest.main()
