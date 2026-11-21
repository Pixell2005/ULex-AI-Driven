import os
from pathlib import Path
import runpy
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core import config, panelist_saved_only
from local_mock_ai import fixture_pdf


VALUES = {
    "SUPABASE_URL": "http://127.0.0.1:54321",
    "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_synthetic",
}


class MockAIProfileTests(TestCase):
    def load(self, values=VALUES, env=None):
        with (patch.dict(os.environ, env or {}, clear=True), patch.object(Path, "open"),
              patch.object(config, "dotenv_values", return_value=values)):
            return config.load_mock_ai_settings(Path("local-fixture.env"))

    def test_only_loopback_and_no_real_provider_configuration(self):
        settings = self.load(env={"SUPABASE_URL": config.STAGING_URL, "API_HOST": "0.0.0.0"})
        self.assertEqual((settings.API_HOST, settings.API_PORT), ("127.0.0.1", 8102))
        self.assertEqual(settings.SUPABASE_URL, config.MOCK_AI_SUPABASE_URL)
        self.assertFalse(settings.OPENAI_API_KEY)
        self.assertTrue(settings.GENERATION_SINGLE_FLIGHT_ENABLED)
        self.assertFalse(settings.LISTENING_NEW_GENERATION_DISABLED)
        for values in (VALUES | {"SUPABASE_URL": config.STAGING_URL},
                       VALUES | {"SUPABASE_URL": "http://127.0.0.1:54321@elsewhere.invalid"},
                       VALUES | {"OPENAI_API_KEY": "sensitive-fixture"},
                       VALUES | {"SUPABASE_SERVICE_ROLE_KEY": "sb_publishable_synthetic"}):
            with self.assertRaises(RuntimeError) as error:
                self.load(values)
            self.assertNotIn("sensitive-fixture", str(error.exception))
        with self.assertRaisesRegex(RuntimeError, "Clear OPENAI_API_KEY"):
            self.load(env={"OPENAI_API_KEY": "sensitive-fixture"})

    def test_only_launcher_and_loopback_reach_original_auth_guard(self):
        settings = self.load()
        with patch.object(config, "settings", settings), patch.object(panelist_saved_only, "settings", settings):
            app = runpy.run_path(str(config.STAGING_ENV_FILE.parent / "app" / "main.py"))["app"]
            local = TestClient(app, base_url="http://127.0.0.1:8102", client=("127.0.0.1", 50123))
            path = "/api/ai/exercise"
            self.assertEqual(local.post(path, json={}).status_code, 503)
            app.state.mock_ai_installed = True
            self.assertEqual(local.post(path, json={}).status_code, 401)
            self.assertEqual(local.post(path, json={}, headers={"Origin": "http://elsewhere.invalid"}).status_code, 503)
            self.assertEqual(local.post(path, json={}, headers={"Host": "elsewhere.invalid"}).status_code, 503)
            remote = TestClient(app, base_url="http://127.0.0.1:8102", client=("192.0.2.1", 50123))
            self.assertEqual(remote.post(path, json={}).status_code, 503)

    def test_fixture_pdf_contains_the_synthetic_lesson(self):
        from io import BytesIO
        from pypdf import PdfReader

        text = PdfReader(BytesIO(fixture_pdf())).pages[0].extract_text()
        self.assertIn("Lina takes the bus to university.", text)
        self.assertIn("not all students", text)
