"""Focused upload authorization: synthetic metadata/PDF, no service calls."""
import io, unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routes import materials
from app.core.auth import AuthenticatedUser, get_current_user

TEACHER='10000000-0000-0000-0000-000000000001'
CLASS='20000000-0000-0000-0000-000000000001'
CHAPTER='30000000-0000-0000-0000-000000000001'

class UploadScopeTests(unittest.TestCase):
    def setUp(self):
        self.app=FastAPI();self.app.include_router(materials.router)
        self.app.dependency_overrides[get_current_user]=lambda: AuthenticatedUser(TEACHER,None)
        self.client=TestClient(self.app)

    def post(self):
        return self.client.post('/api/materials',data={'class_id':CLASS,'chapter_id':CHAPTER,'title':'PDF'},
                                files={'file':('test.pdf',io.BytesIO(b'%PDF-1.4 offline'), 'application/pdf')})

    def test_cross_class_chapter_is_rejected_before_storage_or_write(self):
        with patch.object(materials,'_get_profile',return_value={'role':'teacher'}), \
             patch.object(materials,'supabase_get_one',side_effect=[{'teacher_id':TEACHER},None]) as get, \
             patch.object(materials,'supabase_upload_object') as upload, \
             patch.object(materials,'supabase_insert') as insert:
            self.assertEqual(self.post().status_code,422)
            self.assertEqual(get.call_args.args,('class_chapters',{'class_id':CLASS,'chapter_id':CHAPTER},'chapter_id'))
            upload.assert_not_called();insert.assert_not_called()

    def test_other_teacher_class_is_rejected_before_chapter_or_storage(self):
        with patch.object(materials,'_get_profile',return_value={'role':'teacher'}), \
             patch.object(materials,'supabase_get_one',return_value={'teacher_id':'other'}) as get, \
             patch.object(materials,'supabase_upload_object') as upload:
            self.assertEqual(self.post().status_code,403);self.assertEqual(get.call_count,1);upload.assert_not_called()

    def test_student_cannot_upload(self):
        with patch.object(materials,'_get_profile',return_value={'role':'student'}), \
             patch.object(materials,'supabase_get_one') as get:
            self.assertEqual(self.post().status_code,403);get.assert_not_called()

    def test_missing_mapping_schema_fails_without_storage_or_write(self):
        with patch.object(materials,'_get_profile',return_value={'role':'teacher'}), \
             patch.object(materials,'supabase_get_one',side_effect=[{'teacher_id':TEACHER},RuntimeError('offline schema error')]), \
             patch.object(materials,'supabase_upload_object') as upload:
            self.assertEqual(self.post().status_code,502);upload.assert_not_called()

    def test_multiple_uploads_keep_existing_chapter_id_and_unique_paths(self):
        paths=[]
        def insert(table,row): return {'id':'40000000-0000-0000-0000-000000000001',**row}
        def get(table,filters,columns):
            return {'teacher_id':TEACHER} if table=='classes' else {'chapter_id':CHAPTER}
        with patch.object(materials,'_get_profile',return_value={'role':'teacher'}), \
             patch.object(materials,'supabase_get_one',side_effect=get), \
             patch.object(materials,'supabase_upload_object',side_effect=lambda bucket,path,body:paths.append(path)), \
             patch.object(materials,'supabase_insert',side_effect=insert):
            for _ in range(2):
                response=self.post();self.assertEqual(response.status_code,200)
                self.assertEqual(response.json()['chapter_id'],CHAPTER)
            self.assertEqual(len(set(paths)),2)
