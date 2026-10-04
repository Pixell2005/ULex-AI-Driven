"""Standalone acceptance probes: no live database writes, credentials or paid AI.

Run from backend: .venv/Scripts/python.exe tests/phase16e1_audit.py
FAIL means acceptance requirement violated, not a failed reproducer.
"""
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app
from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import settings
from app.services.openai_service import ExerciseData, EvaluationResult
from app.services.pdf_service import PDFExtractionResult

USER = "11111111-1111-4111-8111-111111111111"
SESSION = "33333333-3333-4333-8333-333333333333"
MATERIAL = "44444444-4444-4444-8444-444444444444"
ACTIVE = {"id": USER, "role": "student", "status": "Active"}
IDENTITY = AuthenticatedUser(USER, "audit@example.invalid")
results = []


def record(check, ok, evidence):
    results.append({"check": check, "result": "PASS" if ok else "FAIL", "evidence": evidence})


def run():
    app.dependency_overrides.clear()
    # Reuse the existing persisted-state fixture to expose compensation limits.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_admin_review import AdminReviewTests
    from test_phase16e2a_security import fixture_pdf
    case = AdminReviewTests("test_rollback_failure_reports_reconciliation")
    try:
        case.setUp()
        case.failure = "before"
        case.rollback_failure = True
        response = case.post()
        status = case.rows["level_recommendations"]["status"]
        level = case.rows["profiles"]["cefr_level"]
        record("recommendation remains consistent after second-write and compensation failures", status != "Approved" or level == "A2", {"status": response.status_code, "recommendationStatus": status, "studentLevel": level, "targetLevel": "A2", "successReported": response.status_code == 200})
    finally:
        case.tearDown()
        case.doCleanups()
    with TestClient(app) as client:
        endpoints = [
            ("POST", "/api/ai/exercise", {"json": {"material_id": MATERIAL, "level": "B1", "skill": "reading"}}),
            ("POST", "/api/ai/evaluate", {"json": {"session_id": SESSION, "answer": "0"}}),
            ("POST", "/api/ai/tts", {"json": {"text": "audit", "level": "B1"}}),
            ("POST", "/api/ai/transcribe", {"files": {"audio": ("audit.webm", b"fixture", "audio/webm")}}),
            ("GET", f"/api/materials/{MATERIAL}", {}),
            ("GET", f"/api/materials/{MATERIAL}/content", {}),
            ("GET", f"/api/materials/{MATERIAL}/download-url", {}),
            ("GET", f"/api/storage/proof/{MATERIAL}", {}),
            ("POST", f"/api/admin/recommendations/{SESSION}/review", {"json": {"decision": "approve"}}),
            ("GET", "/api/auth/me", {}),
        ]
        for method, path, arguments in endpoints:
            response = client.request(method, path, **arguments)
            record(f"missing JWT {path}", response.status_code == 401, {"status": response.status_code})
            with patch("app.core.auth.httpx.AsyncClient") as factory:
                factory.return_value.__aenter__.return_value.get = AsyncMock(return_value=type("Denied", (), {"status_code": 401})())
                response = client.request(method, path, headers={"Authorization": "Bearer invalid-audit-fixture"}, **arguments)
            record(f"invalid JWT {path}", response.status_code == 401, {"status": response.status_code})

        with patch.object(settings, "APP_ENV", "production"), patch("app.routes.ai.generate_test_question", new_callable=AsyncMock, return_value="Fixture question") as ai:
            response = client.post("/api/ai/test", json={"topic": "audit", "level": "A1"})
            record("public developer AI disabled in production", response.status_code in (401, 403, 404), {"status": response.status_code, "mockedAIInvocations": ai.await_count, "APP_ENV": "production"})

        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        for skill in ("reading", "writing", "listening", "speaking"):
            for locator in ("audit-fixture.pdf", f"{settings.SUPABASE_URL}/storage/v1/object/public/materials/audit-fixture.pdf"):
                # The public URL is blocked; real pypdf extraction uses private bytes.
                public = locator.startswith("https")
                private_exercise = ExerciseData(question="Fixture question", instruction="Fixture instruction", options=["A", "B"] if skill in ("reading", "listening") else None, correct_index=1 if skill in ("reading", "listening") else None, passage="Fixture passage" if skill == "reading" else None, script="Fixture script" if skill == "listening" else None)
                with patch("app.routes.ai.supabase_get_one", return_value={"id": MATERIAL, "file_url": locator}), patch("app.routes.ai.require_material_access"), patch("app.services.supabase_service.supabase_download_object", return_value=fixture_pdf()), patch("app.services.pdf_service.httpx.get", side_effect=AssertionError("Public HTTP forbidden")), patch("app.routes.ai.generate_exercise", new_callable=AsyncMock, return_value=private_exercise) as ai, patch("app.routes.ai.supabase_insert", side_effect=[{"id": SESSION}, {"id": MATERIAL}]) as insert:
                    response = client.post("/api/ai/exercise", json={"material_id": MATERIAL, "level": "B1", "skill": skill})
                record(f"{skill} private material generation ({'legacy URL' if public else 'object path'})", response.status_code == 200, {"status": response.status_code, "mockedAIInvocations": ai.await_count, "databaseInsertInvocations": insert.call_count})

            exercise = ExerciseData(question="Fixture question", instruction="Fixture instruction", options=["A", "B"] if skill in ("reading", "listening") else None, correct_index=1 if skill in ("reading", "listening") else None, passage="Fixture passage" if skill == "reading" else None, script="Fixture script" if skill == "listening" else None)
            with patch("app.routes.ai.supabase_get_one", return_value={"id": MATERIAL, "file_url": "fixture.pdf"}), patch("app.routes.ai.require_material_access"), patch("app.routes.ai.extract_from_private_storage", return_value=PDFExtractionResult(1, "Fixture material text")), patch("app.routes.ai.generate_exercise", new_callable=AsyncMock, return_value=exercise), patch("app.routes.ai.supabase_insert", side_effect=[{"id": SESSION}, {"id": MATERIAL}]) as insert:
                response = client.post("/api/ai/exercise", json={"material_id": MATERIAL, "level": "B1", "skill": skill})
                calls = insert.call_args_list
                correct = response.status_code == 200 and "correct_index" not in response.json() and len(calls) == 2 and calls[0].args[0] == "practice_sessions" and calls[0].args[1]["student_id"] == USER and calls[1].args[0] == "exercise_questions" and calls[1].args[1]["session_id"] == SESSION
            record(f"{skill} server persistence with mocked private download/AI", correct, {"status": response.status_code, "sessionInserts": 1, "questionInserts": 1, "answerKeyInResponse": "correct_index" in response.json()})

            expected = 100 if skill in ("reading", "listening") else 75
            for answer, score in ([("1", 100), ("0", 0)] if skill in ("reading", "listening") else [("Fixture submitted text", expected)]):
                with patch("app.routes.evaluate.supabase_get_one", side_effect=[{"id": SESSION, "student_id": USER, "skill": skill, "cefr_level_at_session": "B1"}, {"question_text": "Fixture question", "correct_index": 1}]), patch("app.core.authorization.supabase_get_one", return_value=ACTIVE), patch("app.routes.evaluate.supabase_update_one", return_value={"id": SESSION}) as update, patch("app.routes.evaluate.evaluate_writing", new_callable=AsyncMock, return_value=EvaluationResult(75, "Fixture feedback", ["Content"], ["Grammar"], {"content": 75})), patch("app.routes.evaluate.evaluate_speaking", new_callable=AsyncMock, return_value=EvaluationResult(75, "Fixture feedback", ["Content"], ["Grammar"], {"content": 75})):
                    response = client.post("/api/ai/evaluate", json={"session_id": SESSION, "answer": answer, "duration_seconds": 10})
                    correct = response.status_code == 200 and response.json()["score"] == score and "correct_index" not in response.json() and update.call_count == 1 and update.call_args.kwargs["filters"] == {"id": SESSION}
                record(f"{skill} evaluation same stored session (score {score})", correct, {"status": response.status_code, "score": response.json().get("score"), "updates": update.call_count})

        with patch("app.routes.evaluate.supabase_get_one", side_effect=[{"id": SESSION, "student_id": USER, "skill": "reading"}, {"correct_index": 1}]), patch("app.core.authorization.supabase_get_one", return_value=ACTIVE), patch("app.routes.evaluate.supabase_update_one", return_value=None):
            response = client.post("/api/ai/evaluate", json={"session_id": SESSION, "answer": "1"})
        record("evaluation must reject zero-row persistence", response.status_code >= 400, {"status": response.status_code, "success": response.json().get("success"), "persistedRow": False})

        with patch("app.core.authorization.supabase_get_one", return_value=ACTIVE), patch("app.routes.tts.generate_tts", new_callable=AsyncMock, return_value=b"fixture-mp3"):
            response = client.post("/api/ai/tts", json={"text": "Fixture script", "level": "B1"})
            record("TTS authenticated binary response with mocked AI", response.status_code == 200 and response.headers["content-type"] == "audio/mpeg", {"status": response.status_code, "contentType": response.headers["content-type"]})
        with patch("app.core.authorization.supabase_get_one", return_value=ACTIVE), patch("app.routes.transcribe.transcribe_audio", new_callable=AsyncMock, return_value="Fixture transcript"):
            response = client.post("/api/ai/transcribe", files={"audio": ("fixture.webm", b"fixture", "audio/webm")})
            record("Whisper authenticated transcript with mocked AI", response.status_code == 200 and response.json().get("transcript") == "Fixture transcript", {"status": response.status_code})
    app.dependency_overrides.clear()


if __name__ == "__main__":
    try:
        run()
    finally:
        app.dependency_overrides.clear()
    print(json.dumps({"mode": "offline; no paid AI or live database writes", "results": results, "totals": {"pass": sum(r["result"] == "PASS" for r in results), "fail": sum(r["result"] == "FAIL" for r in results), "skipped": 0}}, indent=2))
