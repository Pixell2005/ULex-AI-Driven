"""F7/F9 persistence failures, isolated HTTP tests without live mutations."""
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from test_phase16_security import USER, OTHER, MATERIAL, SESSION, IDENTITY, ACTIVE
from app.services.supabase_service import supabase_delete

class PersistenceTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.client=TestClient(app)
        question_read=patch("app.routes.evaluate.supabase_select",return_value=[{"question_index":0,"correct_index":1,"options":["A","B","C","D"]}])
        question_read.start(); self.addCleanup(question_read.stop)
    def tearDown(self): app.dependency_overrides.clear(); self.client.close()
    def test_zero_or_wrong_session_update_never_success(self):
        for row in (None, {}, {'id':OTHER}):
            with self.subTest(row=row), patch('app.core.authorization.supabase_get_one',return_value=ACTIVE), patch('app.routes.evaluate.supabase_get_one',side_effect=[{'id':SESSION,'student_id':USER,'skill':'reading'}, {'correct_index':1}]), patch('app.routes.evaluate.supabase_update_one',return_value=row):
                response=self.client.post('/api/ai/evaluate',json={'session_id':SESSION,'answer':'1'})
                self.assertEqual(response.status_code,409)
                self.assertNotIn('success',response.json())
    def delete(self, metadata=None, failure=None, storage_failure=False):
        row={'id':MATERIAL,'class_id':OTHER,'added_by':USER,'deletion_state':'pending_delete','file_url':f'{OTHER}/{USER}/{MATERIAL}.pdf'}
        with patch('app.routes.materials._fetch_and_authorize',return_value=row), patch('app.routes.materials._require_teacher_class'), patch('app.routes.materials.supabase_delete_object',side_effect=RuntimeError('secret') if storage_failure else None) as storage, patch('app.routes.materials.supabase_delete',return_value=metadata,side_effect=failure) as delete:
            return self.client.delete(f'/api/materials/{MATERIAL}'), storage, delete
    def test_delete_success_confirms_metadata(self):
        response, storage, delete=self.delete({'id':MATERIAL})
        self.assertEqual(response.status_code,200)
        storage.assert_called_once_with('materials',f'{OTHER}/{USER}/{MATERIAL}.pdf')
        self.assertEqual(delete.call_args.args[1]['file_url'],f'{OTHER}/{USER}/{MATERIAL}.pdf')
    def test_delete_zero_metadata_reports_cleanup_gap(self):
        response, _, _=self.delete()
        self.assertEqual(response.status_code,409)
        self.assertIn('not confirmed',response.json()['detail'])
    def test_metadata_error_after_storage_no_false_success(self):
        response, _, _=self.delete(failure=RuntimeError('secret'))
        self.assertEqual(response.status_code,502); self.assertNotIn('secret',response.text)
        self.assertIn('cleanup is pending',response.text)
    def test_storage_failure_no_metadata_delete(self):
        response, _, delete=self.delete(storage_failure=True)
        self.assertEqual(response.status_code,502); delete.assert_not_called()
    def test_missing_material_honest_404(self):
        with patch('app.routes.materials.supabase_get_one',return_value=None):
            self.assertEqual(self.client.delete(f'/api/materials/{MATERIAL}').status_code,404)
    def test_rest_delete_requires_row(self):
        for rows in ([], [{'id':MATERIAL}]):
            with patch('app.services.supabase_service._validate_config'), patch('app.services.supabase_service.httpx.Client') as factory:
                client=factory.return_value.__enter__.return_value
                client.delete.return_value=MagicMock(status_code=200,content=b'json',json=lambda:rows)
                self.assertEqual(supabase_delete('materials',{'id':MATERIAL}), rows[0] if rows else None)
                self.assertEqual(client.delete.call_args.kwargs['headers']['Prefer'],'return=representation')
