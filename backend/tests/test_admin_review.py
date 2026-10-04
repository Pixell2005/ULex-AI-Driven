"""Offline integration tests: persisted-state simulator, no live data mutation."""
import unittest
from copy import deepcopy
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import AuthenticatedUser, get_current_user
from app.services.supabase_service import supabase_update_one

ADMIN = "11111111-1111-4111-8111-111111111111"
STUDENT = "22222222-2222-4222-8222-222222222222"
REC = "33333333-3333-4333-8333-333333333333"


class AdminReviewTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(ADMIN, "admin@example.invalid")
        self.client = TestClient(app)
        self.rows = {"profiles": {"id": STUDENT, "role": "student", "cefr_level": "A1"},
                     "level_recommendations": {"id": REC, "student_id": STUDENT, "current_level": "A1", "recommended_level": "A2", "status": "Pending"},
                     "cefr_levels": {"code": "A2"}}
        self.calls = []
        self.failure = None
        self.rollback_failure = False
        self.role = "admin"
        self.profile_patch = patch("app.routes.admin._get_profile", side_effect=lambda _: {"role": self.role, "status": "Active"})
        self.get_patch = patch("app.routes.admin.supabase_get_one", side_effect=self.get)
        self.update_patch = patch("app.routes.admin.supabase_update_one", side_effect=self.update)
        for patcher in (self.profile_patch, self.get_patch, self.update_patch):
            patcher.start(); self.addCleanup(patcher.stop)

    def tearDown(self):
        app.dependency_overrides.clear(); self.client.close()

    def get(self, table, filters, columns="*"):
        row = self.rows.get(table)
        return deepcopy(row) if row and all(row.get(k) == v for k, v in filters.items()) else None

    def update(self, table, filters, data):
        self.calls.append((table, filters, data))
        if table == "profiles" and self.failure == "before":
            raise RuntimeError("private database response must not leak")
        if table == "profiles" and self.failure == "nomatch":
            return None
        if table == "level_recommendations" and data["status"] == "Pending" and self.rollback_failure:
            raise RuntimeError("private rollback response")
        row = self.rows.get(table)
        if not row or any(row.get(k) != v for k, v in filters.items()): return None
        row.update(data)
        if table == "profiles" and self.failure == "after":
            raise RuntimeError("timeout after committed update")
        return deepcopy(row)

    def post(self, decision="approve", **extras):
        return self.client.post(f"/api/admin/recommendations/{REC}/review", json={"decision": decision, **extras})

    def test_approval_persists_both_and_reads_back(self):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.rows["profiles"]["cefr_level"], "A2")
        self.assertEqual(self.rows["level_recommendations"]["status"], "Approved")
        self.assertEqual(self.calls[1][1]["cefr_level"], "A1")

    def test_rejection_never_writes_profile(self):
        self.assertEqual(self.post("reject").status_code, 200)
        self.assertEqual(self.rows["profiles"]["cefr_level"], "A1")
        self.assertEqual(self.rows["level_recommendations"]["status"], "Rejected")
        self.assertEqual(len(self.calls), 1)

    def test_repeat_review_denied_without_more_writes(self):
        self.post(); self.calls.clear()
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.calls, [])

    def test_profile_failure_restores_pending_no_success(self):
        self.failure = "before"
        response = self.post()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.rows["level_recommendations"]["status"], "Pending")
        self.assertEqual(self.rows["profiles"]["cefr_level"], "A1")
        self.assertNotIn("private", response.text)

    def test_zero_matched_profile_compensated(self):
        self.failure = "nomatch"
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.rows["level_recommendations"]["status"], "Pending")

    def test_rollback_failure_reports_reconciliation(self):
        self.failure = "before"; self.rollback_failure = True
        response = self.post()
        self.assertEqual(response.status_code, 502)
        self.assertIn("reconcile", response.text)
        self.assertNotIn("private", response.text)

    def test_timeout_after_commit_confirms_persisted_success(self):
        self.failure = "after"
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.rows["profiles"]["cefr_level"], "A2")

    def test_stale_level_denied_before_writes(self):
        self.rows["profiles"]["cefr_level"] = "B1"
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.calls, [])

    def test_missing_level_denied(self):
        self.rows.pop("cefr_levels")
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.calls, [])

    def test_unset_level_uses_null_compare_and_set(self):
        self.rows["profiles"]["cefr_level"] = None
        self.assertEqual(self.post().status_code, 200)
        self.assertIsNone(self.calls[1][1]["cefr_level"])

    def test_missing_student_denied(self):
        self.rows.pop("profiles")
        self.assertEqual(self.post().status_code, 409)

    def test_missing_recommendation_404(self):
        self.rows.pop("level_recommendations")
        self.assertEqual(self.post().status_code, 404)

    def test_student_and_teacher_denied_without_writes(self):
        for role in ("student", "teacher"):
            self.role = role
            self.assertEqual(self.post().status_code, 403)
        self.assertEqual(self.calls, [])

    def test_missing_auth_401(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.post().status_code, 401)

    def test_untrusted_extra_fields_forbidden(self):
        self.assertEqual(self.post(student_id=ADMIN, recommended_level="C2").status_code, 422)
        self.assertEqual(self.calls, [])

    def test_read_failure_sanitized(self):
        with patch("app.routes.admin.supabase_get_one", side_effect=RuntimeError("private secret")):
            response = self.post()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private secret", response.text)

    def test_changed_recommendation_cannot_claim_stale_target(self):
        def change_then_update(table, filters, data):
            if table == "level_recommendations":
                self.rows[table]["recommended_level"] = "B1"
            return self.update(table, filters, data)
        with patch("app.routes.admin.supabase_update_one", side_effect=change_then_update):
            self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.rows["profiles"]["cefr_level"], "A1")
        self.assertEqual(self.rows["level_recommendations"]["status"], "Pending")

    def test_changed_student_between_reads_denied(self):
        reads = 0
        def change_then_read(table, filters, columns="*"):
            nonlocal reads
            if table == "level_recommendations":
                reads += 1
                if reads == 2:
                    self.rows[table]["student_id"] = ADMIN
            return self.get(table, filters, columns)
        with patch("app.routes.admin.supabase_get_one", side_effect=change_then_read):
            self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.calls, [])


class ConditionalUpdateTests(unittest.TestCase):
    def test_null_filter_is_null_and_return_representation(self):
        with patch("app.services.supabase_service._validate_config"), patch("app.services.supabase_service.httpx.Client") as factory:
            client = factory.return_value.__enter__.return_value
            client.patch.return_value = MagicMock(status_code=200, content=b"[]", json=lambda: [])
            self.assertIsNone(supabase_update_one("profiles", {"id": STUDENT, "cefr_level": None}, {"cefr_level": "A2"}))
            self.assertEqual(client.patch.call_args.kwargs["params"]["cefr_level"], "is.null")
            self.assertEqual(client.patch.call_args.kwargs["headers"]["Prefer"], "return=representation")

    def test_unfiltered_update_denied(self):
        with patch("app.services.supabase_service._validate_config"):
            with self.assertRaises(ValueError): supabase_update_one("profiles", {}, {"cefr_level": "A2"})
