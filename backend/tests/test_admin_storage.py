"""Existing private Storage route regression; no live credentials or objects."""
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import AuthenticatedUser, get_current_user

USER = "11111111-1111-4111-8111-111111111111"
RESOURCE = "22222222-2222-4222-8222-222222222222"


class AdminStorageTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(USER, "test@example.invalid")

    def tearDown(self):
        app.dependency_overrides.clear(); self.client.close()

    def test_student_and_teacher_cannot_sign_proofs(self):
        for role in ("student", "teacher"):
            with patch("app.core.authorization.supabase_get_one", return_value={"id": USER, "role": role, "status": "Active"}), patch("app.routes.storage.supabase_create_signed_url") as sign:
                self.assertEqual(self.client.get(f"/api/storage/proof/{RESOURCE}").status_code, 403)
                sign.assert_not_called()

    def test_admin_authorized_proof_is_short_lived(self):
        with patch("app.core.authorization.supabase_get_one", return_value={"id": USER, "role": "admin", "status": "Active"}), patch("app.routes.storage.supabase_get_one", return_value={"payment_proof_url": "proof.png"}), patch("app.routes.storage.supabase_create_signed_url", return_value="test-signed-url") as sign:
            response = self.client.get(f"/api/storage/proof/{RESOURCE}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["expires_in"], 300)
            sign.assert_called_once_with("payment-proofs", "proof.png", 300)

    def test_inactive_admin_proof_denied(self):
        with patch("app.core.authorization.supabase_get_one", return_value={"id": USER, "role": "admin", "status": "Needs Attention"}), patch("app.routes.storage.supabase_create_signed_url") as sign:
            self.assertEqual(self.client.get(f"/api/storage/proof/{RESOURCE}").status_code, 403)
            sign.assert_not_called()

    def test_missing_auth_proof_denied(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.client.get(f"/api/storage/proof/{RESOURCE}").status_code, 401)
