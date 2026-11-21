import os
import runpy
from pathlib import Path
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import run_staging
from app.core import authorization, config
from app.core.auth import AuthenticatedUser, get_current_user
from app.core import panelist_saved_only
from app.routes import ai, evaluate
from app.services import openai_service
from app.services import supabase_service


STAGING_ENV = Path("synthetic-staging.env")
LEGACY_URL = "https://legacy-project.invalid"
STAGING_VALUES = {
    "SUPABASE_URL": "https://ykliudmkzuisbuesopel.supabase.co",
    "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_synthetic",
}
LIVE_AI_VALUES = STAGING_VALUES | {
    "STAGING_LIVE_AI_ENABLED": "true",
    "OPENAI_API_KEY": "offline-placeholder",
}


class StagingEnvironmentTests(TestCase):
    def load(self, values=STAGING_VALUES, env=None):
        with (
            patch.dict(os.environ, {"APP_ENV": "staging", **(env or {})}, clear=True),
            patch.object(config, "STAGING_ENV_FILE", STAGING_ENV),
            patch.object(Path, "is_file", return_value=True),
            patch.object(Path, "open"),
            patch.object(config, "dotenv_values", return_value=values) as dotenv,
        ):
            settings = config.load_settings()
            dotenv.assert_called_once()
            self.assertFalse(dotenv.call_args.kwargs["interpolate"])
            return settings

    def test_staging_settings_override_inherited_target_and_flags(self):
        settings = self.load(env={
            "SUPABASE_URL": LEGACY_URL,
            "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_synthetic_legacy",
            "CORS_ORIGINS_STR": "http://localhost:8443",
            "API_HOST": "0.0.0.0",
            "API_PORT": "8000",
            "PANELIST_SAVED_ONLY_MODE": "false",
            "GENERATION_SINGLE_FLIGHT_ENABLED": "true",
            "LISTENING_NEW_GENERATION_DISABLED": "false",
            "LISTENING_HYBRID_PILOT": "true",
            "GENERATION_DIAGNOSTICS": "true",
        })
        self.assertEqual(settings.APP_ENV, "staging")
        self.assertEqual(settings.SUPABASE_URL, STAGING_VALUES["SUPABASE_URL"])
        self.assertEqual(settings.SUPABASE_SERVICE_ROLE_KEY, STAGING_VALUES["SUPABASE_SERVICE_ROLE_KEY"])
        self.assertEqual((settings.API_HOST, settings.API_PORT), ("127.0.0.1", 8100))
        self.assertEqual(settings.CORS_ORIGINS, ["http://127.0.0.1:8543"])
        self.assertTrue(settings.PANELIST_SAVED_ONLY_MODE)
        self.assertFalse(settings.GENERATION_SINGLE_FLIGHT_ENABLED)
        self.assertTrue(settings.LISTENING_NEW_GENERATION_DISABLED)
        self.assertFalse(settings.LISTENING_HYBRID_PILOT)
        self.assertFalse(settings.GENERATION_DIAGNOSTICS)
        self.assertFalse(settings.GENERATION_DEEP_DIAGNOSTICS)

    def test_stage_missing_file_never_loads_regular_settings(self):
        with (
            patch.dict(os.environ, {"APP_ENV": "staging"}, clear=True),
            patch.object(Path, "is_file", return_value=False),
            patch.object(config, "Settings") as regular,
        ):
            with self.assertRaisesRegex(RuntimeError, "Missing backend"):
                config.load_settings()
            regular.assert_not_called()

    def test_wrong_url_blank_key_and_wrong_key_type_fail_closed(self):
        for values in (
            {"SUPABASE_URL": LEGACY_URL},
            {"SUPABASE_URL": STAGING_VALUES["SUPABASE_URL"] + ".invalid"},
            {"SUPABASE_SERVICE_ROLE_KEY": ""},
            {"SUPABASE_SERVICE_ROLE_KEY": "sb_publishable_synthetic"},
            {"SUPABASE_SERVICE_ROLE_KEY": "${SUPABASE_SERVICE_ROLE_KEY}"},
            {"OPENAI_API_KEY": "synthetic_do_not_echo"},
        ):
            with self.subTest(field=next(iter(values))), self.assertRaises(RuntimeError) as failure:
                self.load(STAGING_VALUES | values)
            self.assertNotIn("synthetic_do_not_echo", str(failure.exception))

    def test_stage_rejects_inherited_openai_key_without_echoing_it(self):
        with self.assertRaisesRegex(RuntimeError, "Clear OPENAI_API_KEY") as failure:
            self.load(env={"OPENAI_API_KEY": "synthetic_do_not_echo"})
        self.assertNotIn("synthetic_do_not_echo", str(failure.exception))

    def test_stage_cannot_create_openai_client(self):
        with (
            patch.object(openai_service, "settings", self.load()),
            patch.object(openai_service, "AsyncOpenAI") as provider,
            self.assertRaises(ValueError),
        ):
            openai_service._get_client()
        provider.assert_not_called()

    def test_development_keeps_original_settings_and_cannot_claim_staging(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(config, "Settings") as regular,
        ):
            regular.return_value.APP_ENV = "development"
            self.assertIs(config.load_settings(), regular.return_value)
            regular.return_value.APP_ENV = "staging"
            with self.assertRaisesRegex(RuntimeError, "Select staging"):
                config.load_settings()

    def test_launcher_selects_staging_before_binding(self):
        settings = self.load()
        with (
            patch.dict(os.environ, {"APP_ENV": "development"}, clear=True),
            patch.object(config, "settings", settings),
            patch.object(run_staging.uvicorn, "run") as run,
        ):
            run_staging.main()
            self.assertEqual(os.environ["APP_ENV"], "staging")
        run.assert_called_once_with("app.main:app", host="127.0.0.1", port=8100, workers=1)

    def test_full_staging_pins_target_profile_and_keeps_no_openai_client(self):
        settings = self.load(env={"APP_ENV": "staging-full", "SUPABASE_URL": LEGACY_URL,
                                  "GENERATION_SINGLE_FLIGHT_ENABLED": "true"})
        self.assertEqual(settings.APP_ENV, "staging-full")
        self.assertEqual(settings.SUPABASE_URL, config.STAGING_URL)
        self.assertEqual((settings.API_HOST, settings.API_PORT), ("127.0.0.1", 8101))
        self.assertEqual(settings.CORS_ORIGINS, ["http://127.0.0.1:8544"])
        self.assertFalse(settings.PANELIST_SAVED_ONLY_MODE)
        self.assertFalse(settings.STAGING_LIVE_AI_ENABLED)
        self.assertFalse(settings.GENERATION_SINGLE_FLIGHT_ENABLED)
        self.assertTrue(settings.LISTENING_NEW_GENERATION_DISABLED)
        with patch.object(openai_service, "settings", settings), patch.object(openai_service, "AsyncOpenAI") as provider:
            with self.assertRaises(ValueError):
                openai_service._get_client()
            provider.assert_not_called()
        with patch.dict(os.environ, {}, clear=True), patch.object(config, "settings", settings), patch.object(run_staging.uvicorn, "run") as run:
            run_staging.main(full=True)
            self.assertEqual(os.environ["APP_ENV"], "staging-full")
            run.assert_called_once_with("app.main:app", host="127.0.0.1", port=8101, workers=1)

    def test_live_ai_requires_a_valid_explicit_full_staging_opt_in(self):
        for extra in (
            {"STAGING_LIVE_AI_ENABLED": "yes", "OPENAI_API_KEY": "synthetic_do_not_echo"},
            {"STAGING_LIVE_AI_ENABLED": "true"},
            {"STAGING_LIVE_AI_ENABLED": "true", "OPENAI_API_KEY": "synthetic_do_not_echo key"},
        ):
            with self.subTest(values=tuple(extra)), self.assertRaises(RuntimeError) as failure:
                self.load(STAGING_VALUES | extra, env={"APP_ENV": "staging-full"})
            self.assertNotIn("synthetic_do_not_echo", str(failure.exception))
        for values, environment in (
            (LIVE_AI_VALUES, "staging"),
            (LIVE_AI_VALUES | {"STAGING_LIVE_AI_ENABLED": "false"}, "staging-full"),
            (STAGING_VALUES, "staging-full"),
        ):
            with self.subTest(environment=environment, keys=tuple(values)):
                settings = self.load(values, env={"APP_ENV": environment, "STAGING_LIVE_AI_ENABLED": "true"})
                self.assertFalse(settings.STAGING_LIVE_AI_ENABLED)
                self.assertFalse(settings.GENERATION_SINGLE_FLIGHT_ENABLED)
                self.assertTrue(settings.LISTENING_NEW_GENERATION_DISABLED)
                self.assertFalse(settings.OPENAI_API_KEY)

    def test_live_ai_uses_the_staging_settings_and_openai_endpoint(self):
        settings = self.load(LIVE_AI_VALUES, env={"APP_ENV": "staging-full", "SUPABASE_URL": LEGACY_URL,
                                                  "OPENAI_BASE_URL": "https://legacy-provider.invalid"})
        self.assertEqual(settings.SUPABASE_URL, config.STAGING_URL)
        self.assertTrue(settings.STAGING_LIVE_AI_ENABLED)
        self.assertTrue(settings.GENERATION_SINGLE_FLIGHT_ENABLED)
        self.assertFalse(settings.LISTENING_NEW_GENERATION_DISABLED)
        self.assertFalse(settings.LISTENING_HYBRID_PILOT)
        with patch.object(openai_service, "settings", settings), patch.object(openai_service, "AsyncOpenAI") as sdk:
            openai_service._get_client(max_retries=0)
        sdk.assert_called_once_with(api_key=LIVE_AI_VALUES["OPENAI_API_KEY"], max_retries=0,
                                    base_url="https://api.openai.com/v1")

    def test_generation_diagnostics_is_a_full_staging_file_opt_in_and_metadata_only(self):
        values = LIVE_AI_VALUES | {"GENERATION_DIAGNOSTICS": "true"}
        full = self.load(values, env={"APP_ENV": "staging-full", "GENERATION_DEEP_DIAGNOSTICS": "true"})
        self.assertTrue(full.GENERATION_DIAGNOSTICS)
        self.assertFalse(full.GENERATION_DEEP_DIAGNOSTICS)
        self.assertFalse(self.load(values).GENERATION_DIAGNOSTICS)
        self.assertFalse(self.load(LIVE_AI_VALUES, env={
            "APP_ENV": "staging-full", "GENERATION_DIAGNOSTICS": "true",
        }).GENERATION_DIAGNOSTICS)
        with self.assertRaisesRegex(RuntimeError, "GENERATION_DIAGNOSTICS must be true or false"):
            self.load(values | {"GENERATION_DIAGNOSTICS": "yes"}, env={"APP_ENV": "staging-full"})

    def test_live_ai_exposes_only_original_practice_routes_and_keeps_authentication(self):
        settings = self.load(LIVE_AI_VALUES, env={"APP_ENV": "staging-full"})
        identifier = "11111111-1111-4111-8111-111111111111"
        with (
            patch.object(config, "settings", settings),
            patch.object(panelist_saved_only, "settings", settings),
            patch.object(openai_service, "AsyncOpenAI") as provider,
        ):
            app = runpy.run_path(str(config.STAGING_ENV_FILE.parent / "app" / "main.py"))["app"]
            with TestClient(app) as client:
                for path in ("exercise", "transcribe", f"tts/session/{identifier}",
                             f"speaking/start-new/{identifier}", "evaluate", f"evaluate/speaking-resume/{identifier}"):
                    with self.subTest(path=path):
                        self.assertEqual(client.post(f"/api/ai/{path}", json={"session_id": identifier}).status_code, 401)
                for path in ("test", "tts", "tts/session/invalid", "future-ai-endpoint"):
                    with self.subTest(path=path):
                        response = client.post(f"/api/ai/{path}")
                        self.assertEqual(response.status_code, 503)
                        self.assertEqual(response.json()["detail"]["code"], "staging_feature_disabled")
                self.assertEqual(client.post(f"/api/admin/accounts/student/{identifier}/password-reset")
                                 .json()["detail"]["code"], "staging_email_blocked")
        provider.assert_not_called()

    def test_live_ai_rejects_non_students_and_unassigned_levels_before_claiming(self):
        settings = self.load(LIVE_AI_VALUES, env={"APP_ENV": "staging-full"})
        identifier = "11111111-1111-4111-8111-111111111111"
        with (
            patch.object(config, "settings", settings),
            patch.object(panelist_saved_only, "settings", settings),
            patch.object(ai, "settings", settings),
            patch.object(ai, "require_material_access"),
            patch.object(ai, "_generate_with_coordination", new_callable=AsyncMock) as generate,
        ):
            app = runpy.run_path(str(config.STAGING_ENV_FILE.parent / "app" / "main.py"))["app"]
            app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(identifier, None)
            with TestClient(app) as client:
                for role, level, status, expected in (
                    ("teacher", "C2", "Active", 403), ("admin", "C2", "Active", 403),
                    ("student", "A2", "Inactive", 403), ("student", None, "Active", 409),
                ):
                    with self.subTest(role=role, level=level, status=status):
                        profile = {"role": role, "cefr_level": level, "status": status}
                        with patch.object(ai, "supabase_get_one", side_effect=[{"id": identifier}, profile]):
                            response = client.post("/api/ai/exercise", json={
                                "skill": "reading", "level": "C2", "material_id": identifier, "action_id": identifier,
                            })
                        self.assertEqual(response.status_code, expected)
        generate.assert_not_awaited()

    def test_full_staging_ingress_keeps_normal_routes_and_holds_provider_and_email_requests(self):
        settings = self.load(env={"APP_ENV": "staging-full"})
        identifier = "11111111-1111-4111-8111-111111111111"
        account = f"/api/admin/accounts/student/{identifier}"
        with patch.object(config, "settings", settings), patch.object(panelist_saved_only, "settings", settings):
            app = runpy.run_path(str(config.STAGING_ENV_FILE.parent / "app" / "main.py"))["app"]
            client = TestClient(app)
            self.assertEqual(client.get("/health").status_code, 200)
            for method, path in (
                ("GET", "/api/auth/me"), ("GET", f"/api/ai/review/{identifier}"),
                ("GET", f"/api/materials/{identifier}/download-url"), ("POST", "/api/materials"),
                ("DELETE", f"/api/materials/{identifier}"), ("PATCH", account),
                ("POST", f"{account}/status"), ("PUT", f"{account}/classes/{identifier}"),
                ("DELETE", f"{account}/classes/{identifier}"), ("GET", f"/api/storage/proof/{identifier}"),
                ("POST", f"/api/admin/recommendations/{identifier}/review"),
                ("GET", f"/api/ai/evaluation-status/{identifier}"), ("GET", f"/api/ai/transcribe/session/{identifier}"),
                ("GET", f"/api/ai/speaking/pending/{identifier}"), ("POST", f"/api/ai/speaking/abandon/{identifier}"),
            ):
                with self.subTest(method=method, path=path):
                    self.assertEqual(client.request(method, path).status_code, 401)
            for method, path in (
                ("POST", "/api/ai/exercise"), ("POST", "/api/ai/test"),
                ("POST", "/api/ai/tts"), ("POST", f"/api/ai/tts/session/{identifier}"),
                ("POST", "/api/ai/transcribe"), ("POST", f"/api/ai/speaking/start-new/{identifier}"),
            ):
                with self.subTest(method=method, path=path):
                    response = client.request(method, path, headers={"Origin": "http://127.0.0.1:8544"})
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.json()["detail"]["code"], "staging_feature_disabled")
                    self.assertEqual(response.headers["Access-Control-Allow-Origin"], "http://127.0.0.1:8544")
            self.assertEqual(client.post(f"{account}/password-reset").json()["detail"]["code"], "staging_email_blocked")
            self.assertEqual(client.get("/docs").status_code, 200)
            self.assertEqual(client.get("/future-endpoint").status_code, 404)
            self.assertEqual(client.patch(f"/api/materials/{identifier}").status_code, 405)
            self.assertNotIn("Access-Control-Allow-Origin", client.get("/health", headers={"Origin": "http://127.0.0.1:8543"}).headers)

    def test_full_staging_evaluates_owned_objective_sessions_but_holds_pending_productive_sessions(self):
        settings = self.load(env={"APP_ENV": "staging-full"})
        owner = "11111111-1111-4111-8111-111111111111"
        session = "22222222-2222-4222-8222-222222222222"
        questions = [{"question_index": i, "question_text": f"Question {i}", "options": ["A", "B", "C", "D"],
                      "correct_index": 0, "reading_passage": "A is the first letter."} for i in range(5)]
        with (patch.object(config, "settings", settings), patch.object(panelist_saved_only, "settings", settings),
              patch.object(evaluate, "settings", settings),
              patch.object(authorization, "supabase_get_one", return_value={"role": "student", "status": "Active"})):
            app = runpy.run_path(str(config.STAGING_ENV_FILE.parent / "app" / "main.py"))["app"]
            app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(owner, None)
            with TestClient(app) as client:
                for skill in ("reading", "listening", "writing", "speaking"):
                    with self.subTest(skill=skill):
                        row = {"id": session, "student_id": owner, "skill": skill, "score": None, "answers": {}}

                        def persist(*, table, filters, data):
                            self.assertEqual(table, "practice_sessions")
                            self.assertEqual(filters, {"id": session, "student_id": owner, "score": None})
                            row.update(data)
                            return row.copy()

                        def read(table, *_, **__):
                            return row.copy() if table == "practice_sessions" else None

                        with (patch.object(evaluate, "supabase_get_one", side_effect=read),
                              patch.object(evaluate, "supabase_select", return_value=questions) as read_questions,
                              patch.object(evaluate, "supabase_update_one", side_effect=persist) as write,
                              patch.object(evaluate.singleflight, "acquire") as claim,
                              patch.object(evaluate, "evaluate_writing", new_callable=AsyncMock) as writing,
                              patch.object(evaluate, "evaluate_speaking", new_callable=AsyncMock) as speaking):
                            result = client.post("/api/ai/evaluate", json={"session_id": session,
                                "answer": "synthetic response", "answers": {str(i): 0 if i < 3 else 1 for i in range(5)}})
                            claim.assert_not_called()
                            writing.assert_not_awaited()
                            speaking.assert_not_awaited()
                            if skill in ("writing", "speaking"):
                                self.assertEqual(result.status_code, 503)
                                self.assertEqual(result.json()["detail"]["code"], "staging_feature_disabled")
                                read_questions.assert_not_called()
                                write.assert_not_called()
                            else:
                                self.assertEqual(result.status_code, 200, result.text)
                                self.assertEqual(result.json()["score"], 60)
                                write.assert_called_once()

    def test_opaque_service_key_is_never_sent_as_bearer_and_user_rpc_keeps_caller_jwt(self):
        with patch.object(supabase_service, "settings", self.load(env={"APP_ENV": "staging-full"})), patch.object(supabase_service.httpx, "Client") as http:
            self.assertEqual(supabase_service._headers(), {"apikey": "sb_secret_synthetic", "Content-Type": "application/json"})
            client = http.return_value.__enter__.return_value
            client.post.return_value.status_code = 200
            client.post.return_value.json.return_value = {"signedURL": "/object/sign/test"}
            self.assertTrue(supabase_service.supabase_create_signed_url("materials", "test").startswith(config.STAGING_URL))
            self.assertNotIn("Authorization", client.post.call_args.kwargs["headers"])
            client.post.return_value.json.return_value = {"success": True}
            supabase_service.supabase_user_rpc("review_level_recommendation", {}, "Bearer synthetic-user")
            self.assertEqual(client.post.call_args.kwargs["headers"]["Authorization"], "Bearer synthetic-user")

    def test_staging_cors_and_saved_only_are_wired_into_fastapi(self):
        settings = self.load()
        with (
            patch.object(config, "settings", settings),
            patch.object(panelist_saved_only, "settings", settings),
        ):
            app = runpy.run_path(str(config.STAGING_ENV_FILE.parent / "app" / "main.py"))["app"]
            client = TestClient(app)
            allowed = "http://127.0.0.1:8543"
            old = "http://localhost:8443"
            for origin, expected in ((allowed, 200), (old, 400)):
                with self.subTest(origin=origin):
                    response = client.options("/api/ai/exercise", headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "authorization,content-type",
                    })
                    self.assertEqual(response.status_code, expected)
                    self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), allowed if expected == 200 else None)
            for route in ("exercise", "evaluate", "transcribe", "tts"):
                response = client.post(f"/api/ai/{route}", headers={"Origin": allowed})
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["detail"]["code"], "panelist_saved_only")
