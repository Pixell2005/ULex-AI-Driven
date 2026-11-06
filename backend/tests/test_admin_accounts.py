"""Account-management acceptance without live mutation or email delivery."""
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.core.authorization import require_active_user
from app.services.account_management import account_write, send_account_recovery
from test_phase16_security import IDENTITY, ACTIVE, USER, OTHER, MATERIAL

PROFILE = dict(id=OTHER, role='student', name='Student', email='student@fixture.invalid', status='Active', nim='123', phone=None, cefr_level=None)
BASE = f'/api/admin/accounts/student/{OTHER}'


class AccountTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        self.auth = patch('app.core.authorization.supabase_get_one', return_value={**ACTIVE, 'role': 'admin'})
        self.auth.start(); self.addCleanup(self.auth.stop)

    def tearDown(self):
        self.client.close(); app.dependency_overrides.clear()

    def test_student_and_teacher_profile_edit_only_allowed_fields(self):
        for role in ('student', 'teacher'):
            payload = {'name': '  New name  ', 'phone': '+62 812-3456-7890'}
            if role == 'student': payload['nim'] = '456'
            with patch('app.routes.admin.supabase_get_one', return_value={**PROFILE, 'role': role}), patch('app.routes.admin.account_write', return_value=[{'id': OTHER}]) as write:
                response = self.client.patch(f'/api/admin/accounts/{role}/{OTHER}', json=payload)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(write.call_args.args[3]['name'], 'New name')
            self.assertEqual(write.call_args.args[3]['phone'], '+6281234567890')
            self.assertEqual(write.call_args.args[2]['role'], f'eq.{role}')

    def test_invalid_payload_and_privilege_fields_rejected(self):
        for payload in ({'name': '1234'}, {'name': '!!!'}, {'name': 'Name', 'phone': '0987654'}, {'name': 'Name', 'phone': '+62812'}, {'name': 'Name', 'nim': '!!!'}, {'name': ''}, {'name': '  '}, {'name': 'Name', 'role': 'admin'}, {'name': 'Name', 'status': 'Active'}, {'name': 'Name', 'email': 'other@example.invalid'}, {'name': 'Name', 'cefr_level': 'C2'}, {'name': 'Name', 'phone': 'not a phone'}, {'name': 'Name', 'nim': ''}, {'name': 'Name', 'nim': None}):
            with patch('app.routes.admin.supabase_get_one', return_value=PROFILE), patch('app.routes.admin.account_write') as write:
                response = self.client.patch(BASE, json=payload)
            self.assertEqual(response.status_code, 422, payload); write.assert_not_called()

    def test_teacher_cannot_receive_student_nim(self):
        with patch('app.routes.admin.supabase_get_one', return_value={**PROFILE, 'role': 'teacher'}), patch('app.routes.admin.account_write') as write:
            response = self.client.patch(f'/api/admin/accounts/teacher/{OTHER}', json={'name': 'Teacher', 'nim': '123'})
        self.assertEqual(response.status_code, 422); write.assert_not_called()

    def test_initial_null_to_b1_and_second_assignment_rejected(self):
        row = dict(PROFILE)
        def persist(method, table, filters, payload):
            self.assertEqual(filters['cefr_level'], 'is.null')
            self.assertEqual(filters['role'], 'eq.student')
            row.update(payload); return [row]
        with patch('app.routes.admin.supabase_get_one', side_effect=lambda *a: dict(row)), patch('app.routes.admin.account_write', side_effect=persist) as write:
            response = self.client.post(BASE + '/initial-level', json={'level': 'B1'})
            self.assertEqual(response.status_code, 200); self.assertEqual(row['cefr_level'], 'B1')
            response = self.client.post(BASE + '/initial-level', json={'level': 'B2'})
        self.assertEqual(response.status_code, 409); self.assertEqual(write.call_count, 1)

    def test_initial_concurrent_assignment_zero_match_fails_safely(self):
        with patch('app.routes.admin.supabase_get_one', return_value=PROFILE), patch('app.routes.admin.account_write', return_value=[]):
            response = self.client.post(BASE + '/initial-level', json={'level': 'B1'})
        self.assertEqual(response.status_code, 409)

    def test_initial_invalid_level_rejected(self):
        with patch('app.routes.admin.account_write') as write:
            response = self.client.post(BASE + '/initial-level', json={'level': 'B3'})
        self.assertEqual(response.status_code, 422); write.assert_not_called()

    def test_missing_and_wrong_role_targets_rejected(self):
        for row, status in ((None, 404), ({**PROFILE, 'role': 'teacher'}, 403), ({**PROFILE, 'role': 'admin'}, 403)):
            with patch('app.routes.admin.supabase_get_one', return_value=row), patch('app.routes.admin.account_write') as write:
                response = self.client.post(BASE + '/initial-level', json={'level': 'B1'})
            self.assertEqual(response.status_code, status); write.assert_not_called()

    def test_student_teacher_status_and_existing_guard(self):
        for role in ('student', 'teacher'):
            for status in ('Needs Attention', 'Active'):
                row = {**PROFILE, 'role': role}
                with patch('app.routes.admin.supabase_get_one', return_value=row), patch('app.routes.admin.account_write', return_value=[{'id': OTHER}]) as write:
                    response = self.client.post(f'/api/admin/accounts/{role}/{OTHER}/status', json={'status': status})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(write.call_args.args[3], {'status': status})
                with patch('app.core.authorization.supabase_get_one', return_value={**ACTIVE, 'role': role, 'status': status}):
                    if status == 'Active': self.assertEqual(require_active_user(IDENTITY), IDENTITY)
                    else:
                        with self.assertRaises(Exception) as denied: require_active_user(IDENTITY)
                        self.assertEqual(denied.exception.status_code, 403)

    def test_unsupported_inactive_status_rejected(self):
        self.assertEqual(self.client.post(BASE + '/status', json={'status': 'Inactive'}).status_code, 422)

    def test_all_writes_deny_non_admin_and_inactive_admin(self):
        calls = [('patch', BASE, {'name': 'Name'}), ('post', BASE + '/initial-level', {'level': 'B1'}), ('post', BASE + '/status', {'status': 'Active'}), ('post', BASE + '/password-reset', None), ('put', BASE + f'/classes/{MATERIAL}', None), ('delete', BASE + f'/classes/{MATERIAL}', None), ('patch', f'/api/admin/accounts/teacher/{OTHER}', {'name': 'Teacher'})]
        for profile in ({**ACTIVE, 'role': 'student'}, {**ACTIVE, 'role': 'teacher'}, {**ACTIVE, 'role': 'admin', 'status': 'Needs Attention'}):
            with patch('app.core.authorization.supabase_get_one', return_value=profile), patch('app.routes.admin.account_write') as write, patch('app.routes.admin.supabase_get_one') as read:
                for method, url, payload in calls:
                    response = getattr(self.client, method)(url, **({'json': payload} if payload else {}))
                    self.assertEqual(response.status_code, 403)
                write.assert_not_called(); read.assert_not_called()

    def test_anonymous_write_denied(self):
        app.dependency_overrides.clear()
        with patch('app.routes.admin.account_write') as write:
            self.assertEqual(self.client.patch(BASE, json={'name': 'Name'}).status_code, 401)
        write.assert_not_called()

    def test_password_reset_uses_canonical_auth_and_returns_no_secrets(self):
        with patch('app.routes.admin.supabase_get_one', return_value=PROFILE), patch('app.routes.admin.httpx.Client') as factory, patch('app.routes.admin.send_account_recovery') as recover:
            factory.return_value.__enter__.return_value.get.return_value = httpx.Response(200, json={'id': OTHER, 'email': PROFILE['email'], 'secret_token': 'not-to-return'})
            response = self.client.post(BASE + '/password-reset', headers={'Origin': 'http://localhost:8443'})
        self.assertEqual(response.status_code, 200)
        recover.assert_called_once_with(PROFILE['email'], 'http://localhost:8443')
        self.assertNotIn('not-to-return', response.text); self.assertNotIn('token', response.text)

    def test_password_auth_mismatch_no_email(self):
        with patch('app.routes.admin.supabase_get_one', return_value=PROFILE), patch('app.routes.admin.httpx.Client') as factory, patch('app.routes.admin.send_account_recovery') as recover:
            factory.return_value.__enter__.return_value.get.return_value = httpx.Response(200, json={'id': OTHER, 'email': 'wrong@fixture.invalid'})
            response = self.client.post(BASE + '/password-reset')
        self.assertEqual(response.status_code, 409); recover.assert_not_called()

    def test_class_assignment_and_removal_exact_membership_only(self):
        for method in ('put', 'delete'):
            with patch('app.routes.admin.supabase_get_one', side_effect=[PROFILE, {'id': MATERIAL, 'status': 'Active'}] if method == 'put' else [PROFILE]), patch('app.routes.admin.account_write', return_value=[{'student_id': OTHER, 'class_id': MATERIAL}]) as write:
                response = getattr(self.client, method)(BASE + f'/classes/{MATERIAL}')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(write.call_args.args[1], 'class_students')
            if method == 'delete': self.assertEqual(write.call_args.args[2], {'student_id': f'eq.{OTHER}', 'class_id': f'eq.{MATERIAL}'})

    def test_inactive_student_cannot_be_enrolled(self):
        with patch('app.routes.admin.supabase_get_one', return_value={**PROFILE, 'status':'Needs Attention'}), patch('app.routes.admin.account_write') as write:
            response=self.client.put(BASE + f'/classes/{MATERIAL}')
        self.assertEqual(response.status_code,409);write.assert_not_called()

    def test_wrong_role_student_target_cannot_be_enrolled(self):
        with patch('app.routes.admin.supabase_get_one', return_value={**PROFILE, 'role':'teacher'}), patch('app.routes.admin.account_write') as write:
            response=self.client.put(BASE + f'/classes/{MATERIAL}')
        self.assertEqual(response.status_code,403);write.assert_not_called()

    def test_class_nonexistent_or_inactive_no_write(self):
        for cls, status in ((None, 404), ({'id': MATERIAL, 'status': 'Archived'}, 409)):
            with patch('app.routes.admin.supabase_get_one', side_effect=[PROFILE, cls]), patch('app.routes.admin.account_write') as write:
                response = self.client.put(BASE + f'/classes/{MATERIAL}')
            self.assertEqual(response.status_code, status); write.assert_not_called()

    def test_stale_profile_write_not_success(self):
        with patch('app.routes.admin.supabase_get_one', return_value=PROFILE), patch('app.routes.admin.account_write', return_value=[]):
            self.assertEqual(self.client.patch(BASE, json={'name': 'Name'}).status_code, 409)


class TransportTests(unittest.TestCase):
    def test_unique_nim_duplicate_enrollment_and_capacity_conflicts(self):
        for code in ('23505', '23514', '23503'):
            with patch('app.services.account_management.httpx.Client') as factory:
                factory.return_value.__enter__.return_value.request.return_value = httpx.Response(400, json={'code': code, 'message': 'do not disclose SQL details'})
                with self.assertRaises(Exception) as raised: account_write('POST', 'class_students', {}, {})
            self.assertEqual(raised.exception.status_code, 409)
            self.assertNotIn('SQL details', raised.exception.detail)

    def test_conditional_patch_transport_keeps_is_null_filter(self):
        with patch('app.services.account_management.httpx.Client') as factory:
            request = factory.return_value.__enter__.return_value.request
            request.return_value = httpx.Response(200, json=[{'id': OTHER}])
            account_write('PATCH', 'profiles', {'id': f'eq.{OTHER}', 'cefr_level': 'is.null'}, {'cefr_level': 'B1'})
        self.assertEqual(request.call_args.kwargs['params']['cefr_level'], 'is.null')

    def test_provider_recovery_no_token_generation(self):
        with patch('app.services.account_management.httpx.Client') as factory:
            post = factory.return_value.__enter__.return_value.post; post.return_value = httpx.Response(200, json={})
            send_account_recovery(PROFILE['email'], 'http://localhost:8443')
        self.assertTrue(post.call_args.args[0].endswith('/auth/v1/recover'))
        self.assertEqual(post.call_args.kwargs['params'], {'redirect_to': 'http://localhost:8443/reset-password'})
        self.assertEqual(post.call_args.kwargs['json'], {'email': PROFILE['email']})

    def test_reset_arbitrary_redirect_origin_denied(self):
        with patch('app.services.account_management.httpx.Client') as factory:
            with self.assertRaises(Exception) as raised: send_account_recovery(PROFILE['email'], 'https://untrusted.invalid')
        self.assertEqual(raised.exception.status_code, 400); factory.assert_not_called()
