from collections import OrderedDict
"""Focused offline F1-F4 checks: actual PDF extraction; mocked HTTP/AI/DB.

SQL checks evaluate the migration's predicate with SQLite stand-in functions;
they are not a substitute for applying and testing PostgreSQL RLS live.
"""
import io
import re
import sqlite3
from contextlib import closing
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from app.main import app
from app.core.auth import get_current_user
from app.core.config import settings
from app.services.openai_service import ExerciseData
from app.services.exercise_design import ExerciseQuestion
from app.services.supabase_service import extract_storage_path
from test_phase16_security import USER, OTHER, MATERIAL, SESSION, IDENTITY, ACTIVE


def fixture_pdf(text=b'Private fixture describes a quiet garden. Neighbors share the work.'):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(b'BT /F1 12 Tf 20 200 Td (' + text + b') Tj ET')
    page[NameObject('/Contents')] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


class PrivateGenerationTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides.clear()
        lifecycle=patch('app.services.speaking_lifecycle.before_generation')
        lifecycle.start();self.addCleanup(lifecycle.stop)
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        from generation_test_support import safe_rpc
        rpc=patch('app.routes.ai.generation_rpc',side_effect=safe_rpc)
        self.rpc=rpc.start(); self.addCleanup(rpc.stop)
        context=patch("app.routes.ai.load_recent_context", return_value=([], []))
        passages=patch("app.routes.ai.load_recent_passages",return_value=[])
        snapshot=patch("app.services.reading_variety._snapshots",new_callable=OrderedDict)
        passages.start(); self.addCleanup(passages.stop)
        snapshot.start(); self.addCleanup(snapshot.stop)
        context.start(); self.addCleanup(context.stop)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.close()

    def test_all_four_skills_legacy_and_private_download(self):
        for skill in ('reading', 'writing', 'listening', 'speaking'):
            for legacy in (False, True):
                with self.subTest(skill=skill, legacy=legacy):
                    from test_phase16f1_generation import SOURCE
                    path = f'{OTHER}/{USER}/{MATERIAL}.pdf' if not legacy else f'{MATERIAL}.pdf'
                    locator = f'https://fixture.invalid/storage/v1/object/public/materials/{path}' if legacy else path
                    exercise = ExerciseData(question='Question', instruction='Instruction', options=['A','B','C','D'] if skill in ('reading','listening') else None, correct_index=1 if skill in ('reading','listening') else None, passage='Passage' if skill=='reading' else None, script='Script' if skill=='listening' else None, questions=[ExerciseQuestion(f'Question {i}', ['A','B','C','D'], 1, 'detail', 'standard', {}) for i in range(5)] if skill in ('reading','listening') else [])
                    if skill == 'listening': exercise.script = SOURCE
                    if skill == 'writing':
                        from writing_source_id_test_support import create_fixture as create, OFFERED_ID
                        exercise.writing_envelope=create({'objective':'Respond to the lesson.','requirements':['Describe one relevant idea.'],
                            'source_id':OFFERED_ID},'Private fixture','B1',{'owner_id':USER,'material_id':MATERIAL,'action_id':SESSION})
                        exercise.question=exercise.writing_envelope['question'];exercise.instruction=exercise.writing_envelope['instruction']
                    if skill == 'speaking':
                        from app.services.speaking_source import prepare
                        exercise.speaking_provenance=prepare({'question':exercise.question,'instruction':exercise.instruction,
                            'source_quote':'Private fixture','expected_response_context':'Fixture content.'},'Private fixture','B1')
                    if skill == 'reading':
                        from generation_test_support import attach_review
                        attach_review(exercise)
                    with patch.object(settings, 'SUPABASE_URL', 'https://fixture.invalid'), patch('app.routes.ai.supabase_get_one', return_value={'id': MATERIAL, 'class_id': OTHER, 'file_url': locator, 'status':'Active', 'role':'student', 'cefr_level':'B1'}), patch('app.core.authorization.supabase_get_one', side_effect=[ACTIVE, {'class_id': OTHER}]), patch('app.services.supabase_service.httpx.Client') as factory, patch('app.services.pdf_service.httpx.get', side_effect=AssertionError('Public HTTP forbidden')), patch('app.routes.ai.generate_exercise', new_callable=AsyncMock, return_value=exercise) as ai, patch('app.services.supabase_service.supabase_insert', side_effect=[{'id': SESSION}, {'id': MATERIAL}]) as insert, patch('app.services.supabase_service.supabase_insert_many',return_value=[]) as batch:
                        download = factory.return_value.__enter__.return_value.get
                        download.return_value = httpx.Response(200, content=fixture_pdf(SOURCE.encode()) if skill == 'listening' else fixture_pdf())
                        response = self.client.post('/api/ai/exercise', json={'action_id': SESSION, 'material_id': MATERIAL, 'level': 'B1', 'skill': skill})
                        self.assertEqual(response.status_code, 200, response.text)
                        self.assertIn(SOURCE if skill == 'listening' else 'Private fixture', ai.call_args.kwargs['material_text'])
                        self.assertEqual(download.call_args.args[0], f'https://fixture.invalid/storage/v1/object/materials/{path}')
                        self.assertIn('Authorization', download.call_args.kwargs['headers'])
                        insert.assert_not_called();batch.assert_not_called()
                        self.assertEqual(len(self.rpc.call_args.args[1]['p_questions']),5 if skill in ('reading','listening') else 1)
                        self.assertEqual(self.rpc.call_args.args[1]['p_owner'],USER)
                        self.assertEqual(response.json()['session_id'],SESSION)
                        self.assertNotIn('correct_index', response.json())

    def test_unenrolled_no_download_ai_or_persistence(self):
        for skill in ('reading','writing','listening','speaking'):
            with self.subTest(skill=skill), patch('app.routes.ai.supabase_get_one', return_value={'id': MATERIAL, 'class_id': OTHER}), patch('app.core.authorization.supabase_get_one', side_effect=[ACTIVE, None]), patch('app.routes.ai.extract_from_private_storage') as pdf, patch('app.routes.ai.generate_exercise', new_callable=AsyncMock) as ai, patch('app.services.supabase_service.supabase_insert') as insert:
                response = self.client.post('/api/ai/exercise', json={'action_id': SESSION, 'material_id': MATERIAL, 'level': 'B1', 'skill': skill})
                self.assertEqual(response.status_code, 403)
                pdf.assert_not_called(); ai.assert_not_called(); insert.assert_not_called()

    def test_new_material_write_endpoints_require_jwt(self):
        app.dependency_overrides.clear()
        with patch('app.routes.materials.supabase_upload_object') as upload, patch('app.routes.materials.supabase_delete_object') as remove:
            response=self.client.post('/api/materials',data={'class_id':OTHER,'chapter_id':MATERIAL,'title':'PDF'},files={'file':('fixture.pdf',fixture_pdf(),'application/pdf')})
            self.assertEqual(response.status_code,401)
            self.assertEqual(self.client.delete(f'/api/materials/{MATERIAL}').status_code,401)
            upload.assert_not_called(); remove.assert_not_called()

    def test_inactive_teacher_cannot_upload(self):
        with patch('app.core.authorization.supabase_get_one',return_value={**ACTIVE,'role':'teacher','status':'Inactive'}), patch('app.routes.materials.supabase_upload_object') as upload:
            response=self.client.post('/api/materials',data={'class_id':OTHER,'chapter_id':MATERIAL,'title':'PDF'},files={'file':('fixture.pdf',fixture_pdf(),'application/pdf')})
            self.assertEqual(response.status_code,403)
            upload.assert_not_called()

    def test_unsafe_locator_never_downloaded(self):
        for locator in ('https://attacker.invalid/file.pdf', '../other.pdf', '/absolute.pdf', 'a?token=x', 'a%2fb.pdf'):
            with self.subTest(locator=locator), patch('app.routes.ai.supabase_get_one', return_value={'id': MATERIAL, 'file_url': locator, 'status':'Active', 'role':'student', 'cefr_level':'B1'}), patch('app.routes.ai.require_material_access'), patch('app.routes.ai.extract_from_private_storage') as pdf:
                self.assertEqual(self.client.post('/api/ai/exercise', json={'action_id': SESSION, 'material_id': MATERIAL, 'level': 'B1', 'skill': 'reading'}).status_code, 422)
                pdf.assert_not_called()

    def test_production_test_endpoint_fails_closed_before_ai(self):
        app.dependency_overrides.clear()
        for env in ('production', 'staging', '', 'PRODUCTION'):
            with patch.object(settings, 'APP_ENV', env), patch('app.routes.ai.generate_test_question', new_callable=AsyncMock) as ai:
                self.assertEqual(self.client.post('/api/ai/test', json={'topic':'English','level':'A1'}).status_code, 404)
                ai.assert_not_called()

    def test_development_requires_active_admin(self):
        with patch.object(settings, 'APP_ENV', 'development'):
            for role, status, expected in [('student','Active',403), ('teacher','Active',403), ('admin','Inactive',403), ('admin','Active',200)]:
                with self.subTest(role=role,status=status), patch('app.core.authorization.supabase_get_one', return_value={**ACTIVE,'role':role,'status':status}), patch('app.routes.ai.generate_test_question', new_callable=AsyncMock, return_value='Question') as ai:
                    self.assertEqual(self.client.post('/api/ai/test', json={'topic':'English','level':'A1'}).status_code, expected)
                    self.assertEqual(ai.await_count, int(expected==200))
            app.dependency_overrides.clear()
            self.assertEqual(self.client.post('/api/ai/test',json={'topic':'English','level':'A1'}).status_code,401)

    def test_teacher_upload_scoped_path_and_verified_identity(self):
        with patch('app.routes.materials._get_profile', return_value={**ACTIVE,'role':'teacher'}), patch('app.routes.materials.supabase_get_one', side_effect=[{'teacher_id':USER},{'id':MATERIAL}]), patch('app.routes.materials.supabase_upload_object') as upload, patch('app.routes.materials.supabase_insert') as insert:
            insert.side_effect = lambda table, data: {'id':MATERIAL, **data}
            response=self.client.post('/api/materials', data={'class_id':OTHER,'chapter_id':MATERIAL,'title':'PDF','added_by':OTHER},files={'file':('fixture.pdf',fixture_pdf(),'application/pdf')})
            self.assertEqual(response.status_code,200,response.text)
            self.assertTrue(upload.call_args.args[1].startswith(f'{OTHER}/{USER}/'))
            self.assertEqual(insert.call_args.args[1]['added_by'],USER)
            self.assertNotIn('http',insert.call_args.args[1]['file_url'])

    def test_wrong_role_or_class_upload_denied_before_storage(self):
        for role, owner in [('student',USER),('admin',USER),('teacher',OTHER)]:
            with self.subTest(role=role), patch('app.routes.materials._get_profile', return_value={**ACTIVE,'role':role}), patch('app.routes.materials.supabase_get_one',return_value={'teacher_id':owner}), patch('app.routes.materials.supabase_upload_object') as upload, patch('app.routes.materials.supabase_insert') as insert:
                response=self.client.post('/api/materials',data={'class_id':OTHER,'chapter_id':MATERIAL,'title':'PDF'},files={'file':('fixture.pdf',fixture_pdf(),'application/pdf')})
                self.assertEqual(response.status_code,403)
                upload.assert_not_called(); insert.assert_not_called()

    def test_upload_invalid_pdf_and_failed_metadata_rollback(self):
        for content, insert_error, expected in [(b'not pdf',False,422),(fixture_pdf(),True,502)]:
            with self.subTest(expected=expected), patch('app.routes.materials._get_profile',return_value={**ACTIVE,'role':'teacher'}), patch('app.routes.materials.supabase_get_one',side_effect=[{'teacher_id':USER},{'id':MATERIAL}]), patch('app.routes.materials.supabase_upload_object') as upload, patch('app.routes.materials.supabase_insert',side_effect=RuntimeError('DB failure')) as insert, patch('app.routes.materials.supabase_delete_object') as remove:
                response=self.client.post('/api/materials',data={'class_id':OTHER,'chapter_id':MATERIAL,'title':'PDF'},files={'file':('fixture.pdf',content,'application/pdf')})
                self.assertEqual(response.status_code,expected)
                self.assertEqual(remove.call_count,int(insert_error))
                self.assertEqual(upload.call_count,int(insert_error))

    def test_delete_checks_role_class_uploader_path_and_legacy(self):
        good=f'{OTHER}/{USER}/{MATERIAL}.pdf'
        cases=[('teacher',USER,USER,good,200),('student',USER,USER,good,403),('admin',USER,USER,good,403),('teacher',SESSION,USER,good,403),('teacher',USER,SESSION,good,403),('teacher',USER,USER,f'{SESSION}/{USER}/{MATERIAL}.pdf',403),('teacher',USER,USER,'legacy.pdf',409)]
        for role, owner, uploader, path, expected in cases:
            row={'id':MATERIAL,'class_id':OTHER,'added_by':uploader,'file_url':path,'deletion_state':'pending_delete'}
            with self.subTest(role=role,path=path,owner=owner,uploader=uploader), patch('app.routes.materials._fetch_and_authorize',return_value=row), patch('app.routes.materials._get_profile',return_value={**ACTIVE,'role':role}), patch('app.routes.materials.supabase_get_one',return_value={'teacher_id':owner}), patch('app.routes.materials.supabase_delete_object') as remove, patch('app.routes.materials.supabase_delete',return_value={'id':MATERIAL}) as delete:
                response=self.client.delete(f'/api/materials/{MATERIAL}')
                self.assertEqual(response.status_code,expected,response.text)
                self.assertEqual(remove.call_count,int(expected==200)); self.assertEqual(delete.call_count,int(expected==200))

    def test_delete_storage_failure_preserves_metadata(self):
        with patch('app.routes.materials._fetch_and_authorize',return_value={'class_id':OTHER,'added_by':USER,'deletion_state':'pending_delete','file_url':f'{OTHER}/{USER}/{MATERIAL}.pdf'}), patch('app.routes.materials._require_teacher_class'), patch('app.routes.materials.supabase_delete_object',side_effect=RuntimeError('storage failure')), patch('app.routes.materials.supabase_delete') as delete:
            self.assertEqual(self.client.delete(f'/api/materials/{MATERIAL}').status_code,502)
            delete.assert_not_called()

    def test_signed_material_view_preserved(self):
        with patch('app.routes.materials._fetch_and_authorize',return_value={'deletion_state':'pending_delete','file_url':f'{OTHER}/{USER}/{MATERIAL}.pdf'}), patch('app.routes.materials.supabase_create_signed_url',return_value='https://fixture.invalid/signed') as sign:
            response=self.client.get(f'/api/materials/{MATERIAL}/download-url')
            self.assertEqual(response.status_code,200)
            self.assertEqual(sign.call_args.args,('materials',f'{OTHER}/{USER}/{MATERIAL}.pdf',300))


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.sql=(Path(__file__).resolve().parents[2]/'supabase/migrations/004_phase16e2a_storage_and_rls.sql').read_text(encoding='utf-8')

    def test_pending_insert_actual_sql_predicate(self):
        for policy in ('level_recommendations_insert_teacher','level_recommendations_insert_guard'):
            expression=re.search(rf'CREATE POLICY {policy}\b.*?WITH CHECK \((.*?)\);',self.sql,re.S).group(1)
            expression=expression.replace('public.rls_is_teacher','is_teacher').replace('public.rls_teacher_sees_student','sees_student').replace('auth.uid()','auth_uid()')
            with closing(sqlite3.connect(':memory:')) as db:
                db.create_function('auth_uid',0,lambda:USER)
                for active, related, teacher in [(True,True,USER),(False,True,USER),(True,False,USER),(True,True,OTHER)]:
                    db.create_function('is_teacher',0,lambda:int(active))
                    db.create_function('sees_student',1,lambda student:int(related))
                    for status in ('Pending','Approved','Rejected'):
                        with self.subTest(policy=policy,active=active,related=related,teacher=teacher,status=status):
                            result=db.execute(f'SELECT ({expression}) FROM (SELECT ? AS teacher_id, ? AS student_id, ? AS status)',(teacher,OTHER,status)).fetchone()[0]
                            self.assertEqual(bool(result), active and related and teacher==USER and status=='Pending')

    def test_every_migration_function_reference_matches_existing_signature(self):
        migrations=Path(__file__).resolve().parents[2]/'supabase/migrations'
        canonical=(migrations/'002_rls_security.sql').read_text(encoding='utf-8')
        functions={match.group(1):(match.group(2).strip(),match.group(3)) for match in
                   re.finditer(r'CREATE OR REPLACE FUNCTION\s+(public\.\w+)\(([^)]*)\)(.*?)\$\$;',canonical,re.S)}
        references=re.findall(r'\b((?:public|auth)\.\w+)\s*\(([^()]*)\)',self.sql)
        self.assertEqual({name for name,args in references},
                         {'public.rls_is_teacher','public.rls_teacher_sees_student','auth.uid'})
        expected={'public.rls_is_teacher':('', ''),
                  'public.rls_teacher_sees_student':('p_student_id uuid','student_id')}
        for name,args in references:
            with self.subTest(function=name,args=args):
                if name=='auth.uid':
                    # Supabase Auth supplies auth.uid(); 002 consumes rather than defines it.
                    self.assertEqual(args.strip(),'')
                    self.assertIn('auth.uid()',canonical)
                    continue
                self.assertIn(name,functions,f'{name} is not defined in migration 002')
                parameters,definition=functions[name]
                self.assertEqual((parameters,args.strip()),expected[name])
                self.assertRegex(definition,r'RETURNS\s+boolean')
                self.assertIn("SECURITY DEFINER SET search_path = ''",definition)
        # Verify the existing wrapper actually enforces Active status, rather than
        # trusting the SQLite stand-in to establish the helper's security semantics.
        self.assertIn("public.rls_is_active_role('teacher')",functions['public.rls_is_teacher'][1])
        parameters,definition=functions['public.rls_is_active_role']
        self.assertEqual(parameters,'required_role text')
        self.assertIn("SECURITY DEFINER SET search_path = ''",definition)
        self.assertIn("p.status = 'Active'",definition)
        self.assertIn('p.role = required_role',definition)
        self.assertIn('p.id = auth.uid()',definition)
        schema=(migrations/'001_initial_schema.sql').read_text(encoding='utf-8')
        recommendation=re.search(r'CREATE TABLE IF NOT EXISTS public.level_recommendations\s*\((.*?)\n\);',schema,re.S).group(1)
        self.assertRegex(recommendation,r'\bstudent_id\s+uuid\b')
        self.assertRegex(recommendation,r'\bteacher_id\s+uuid\b')

    def test_transaction_and_existing_policy_targets(self):
        migrations=Path(__file__).resolve().parents[2]/'supabase/migrations'
        prior=(migrations/'002_rls_security.sql').read_text(encoding='utf-8')+'\n'+(migrations/'003_storage_security.sql').read_text(encoding='utf-8')
        statements=re.sub(r'--[^\n]*','',self.sql).strip()
        self.assertTrue(statements.startswith('BEGIN;'))
        self.assertTrue(statements.endswith('COMMIT;'))
        self.assertEqual(len(re.findall(r'\bCOMMIT\s*;',statements)),1)
        for name,table in re.findall(r'DROP POLICY IF EXISTS\s+(\w+)\s+ON\s+([\w.]+);',self.sql):
            with self.subTest(policy=name,table=table):
                self.assertRegex(prior,rf'CREATE POLICY {name}\s+ON {re.escape(table)}\b')
        self.assertNotRegex(self.sql,r'\b(?:CREATE|ALTER|DROP)\s+FUNCTION\b')

    def test_restrictive_guards_and_deterministic_drops(self):
        for name in ('materials_select_authenticated','materials_insert_authenticated','materials_delete_own'):
            self.assertIn(f'DROP POLICY IF EXISTS {name} ON storage.objects;',self.sql)
        for command in ('SELECT','INSERT','UPDATE','DELETE'):
            self.assertRegex(self.sql,rf'ON storage.objects AS RESTRICTIVE\s+FOR {command} TO anon, authenticated')
        self.assertIn("bucket_id <> 'materials'",self.sql)
        self.assertNotIn('EXCEPTION WHEN',self.sql)
        self.assertNotIn('ON storage.objects FOR',self.sql)
        self.assertNotIn('CREATE OR REPLACE FUNCTION',self.sql)
        self.assertNotIn('DROP CONSTRAINT',self.sql)
        self.assertIn('level_recommendations_insert_guard',self.sql)


if __name__=='__main__':
    unittest.main()
