"""Atomic review route/transport checks; real SQL transaction tests are separate."""
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import AuthenticatedUser, get_current_user
from app.services.supabase_service import RPCError, supabase_update_one, supabase_user_rpc

ADMIN = '11111111-1111-4111-8111-111111111111'
STUDENT = '22222222-2222-4222-8222-222222222222'
REC = '33333333-3333-4333-8333-333333333333'

class AdminReviewTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(ADMIN, None)
        self.client = TestClient(app)
        self.profile = patch('app.routes.admin._get_profile', return_value={'role':'admin','status':'Active'})
        self.profile.start(); self.addCleanup(self.profile.stop)
        self.rpc = patch('app.routes.admin.supabase_user_rpc', return_value={'success':True,'id':REC,'status':'Approved','cefr_level':'A2'})
        self.operation = self.rpc.start(); self.addCleanup(self.rpc.stop)
    def tearDown(self):
        app.dependency_overrides.clear(); self.client.close()
    def post(self, decision='approve', **extras):
        return self.client.post(f'/api/admin/recommendations/{REC}/review', json={'decision':decision,**extras}, headers={'Authorization':'Bearer offline-fixture'})
    def test_approval_one_rpc_stored_identity_only(self):
        self.assertEqual(self.post().status_code,200)
        self.operation.assert_called_once_with('review_level_recommendation', {'p_recommendation_id':REC,'p_decision':'approve'}, 'Bearer offline-fixture')
    def test_rejection_one_rpc(self):
        self.operation.return_value={'success':True,'id':REC,'status':'Rejected','cefr_level':'A1'}
        self.assertEqual(self.post('reject').json()['status'],'Rejected')
        self.assertEqual(self.operation.call_args.args[1]['p_decision'],'reject')
    def test_conflict_not_false_success(self):
        self.operation.side_effect=RPCError(409)
        self.assertEqual(self.post().status_code,409)
    def test_missing_recommendation(self):
        self.operation.side_effect=RPCError(404)
        self.assertEqual(self.post().status_code,404)
    def test_timeout_no_compensation_no_false_success(self):
        self.operation.side_effect=RuntimeError('secret')
        response=self.post()
        self.assertEqual(response.status_code,502); self.assertNotIn('secret',response.text)
        self.operation.assert_called_once()
    def test_db_admin_check_failure(self):
        self.operation.side_effect=RPCError(403)
        self.assertEqual(self.post().status_code,403)
    def test_wrong_roles_no_rpc(self):
        for role in ('student','teacher'):
            with patch('app.routes.admin._get_profile',return_value={'role':role}):
                self.assertEqual(self.post().status_code,403)
        self.operation.assert_not_called()
    def test_no_auth(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.client.post(f'/api/admin/recommendations/{REC}/review',json={'decision':'approve'}).status_code,401)
    def test_arbitrary_student_level_teacher_status_forbidden(self):
        for extras in ({'student_id':STUDENT},{'recommended_level':'C2'},{'teacher_id':ADMIN},{'status':'Approved'}):
            self.assertEqual(self.post(**extras).status_code,422)
        self.operation.assert_not_called()
    def test_unknown_decision(self):
        self.assertEqual(self.post('override').status_code,422)
        self.operation.assert_not_called()

class RPCTransportTests(unittest.TestCase):
    def test_postgrest_check_violation_becomes_conflict(self):
        with patch('app.services.supabase_service._validate_config'), patch('app.services.supabase_service.httpx.Client') as factory:
            client=factory.return_value.__enter__.return_value
            client.post.return_value=MagicMock(status_code=400,json=lambda:{'code':'23514','message':'private'})
            with self.assertRaises(RPCError) as caught: supabase_user_rpc('review_level_recommendation',{},'Bearer offline-fixture')
            self.assertEqual(caught.exception.status,409)
            self.assertNotIn('private',str(caught.exception))
    def test_caller_bearer_not_service_role_identity(self):
        with patch('app.services.supabase_service._validate_config'), patch('app.services.supabase_service.httpx.Client') as factory:
            client=factory.return_value.__enter__.return_value
            client.post.return_value=MagicMock(status_code=200,json=lambda:{'success':True})
            supabase_user_rpc('review_level_recommendation',{'p_decision':'reject'},'Bearer offline-fixture')
            self.assertEqual(client.post.call_args.kwargs['headers']['Authorization'],'Bearer offline-fixture')
    def test_unconfirmed_rpc_payload_denied(self):
        with patch('app.services.supabase_service._validate_config'), patch('app.services.supabase_service.httpx.Client') as factory:
            client=factory.return_value.__enter__.return_value
            client.post.return_value=MagicMock(status_code=200,json=lambda:{})
            with self.assertRaises(RPCError): supabase_user_rpc('review_level_recommendation',{},'Bearer offline-fixture')

class ConditionalUpdateTests(unittest.TestCase):
    def test_null_filter_is_null_and_return_representation(self):
        with patch('app.services.supabase_service._validate_config'), patch('app.services.supabase_service.httpx.Client') as factory:
            client=factory.return_value.__enter__.return_value
            client.patch.return_value=MagicMock(status_code=200,content=b'[]',json=lambda:[])
            self.assertIsNone(supabase_update_one('profiles',{'id':STUDENT,'cefr_level':None},{'cefr_level':'A2'}))
            self.assertEqual(client.patch.call_args.kwargs['params']['cefr_level'],'is.null')
            self.assertEqual(client.patch.call_args.kwargs['headers']['Prefer'],'return=representation')
    def test_unfiltered_update_denied(self):
        with patch('app.services.supabase_service._validate_config'):
            with self.assertRaises(ValueError): supabase_update_one('profiles',{}, {'cefr_level':'A2'})
