"""Phase B fault injection; no paid provider calls or live data mutations."""
import asyncio
import copy
import unittest
import uuid
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.core.authorization import require_material_access
from app.services.source_windows import select_source, source_windows
from app.services.openai_service import generate_tts, transcribe_audio, evaluate_writing
from speaking_media_test_support import wav
from app.services.learning_review import stored_review, parse_corrective_feedback
from app.services.exercise_design import parse_exercise
from test_phase16f1_generation import SOURCE, output
from test_phase16f2_review import ANSWER, feedback
from test_phase16_security import MATERIAL, USER, SESSION, IDENTITY, ACTIVE


class RemainingTests(unittest.TestCase):
    def test_short_medium_long_coverage_and_action_retry(self):
        for size in (100, 11000, 13000, 90000):
            source = ('A meaningful sentence in a paragraph.\n\n' * 3000)[:size] + 'FINAL REGION'
            windows = source_windows(source)
            chosen = [select_source(source, USER, MATERIAL, 'reading', str(uuid.UUID(int=i))) for i in range(len(windows))]
            self.assertEqual(set(chosen), set(windows))
            self.assertTrue(any('FINAL REGION' in x for x in chosen))
            self.assertTrue(all(len(x) <= 12000 for x in windows))
            if len(source) <= 12000: self.assertEqual(windows, [source])
            self.assertEqual(select_source(source, USER, MATERIAL, 'reading', SESSION), select_source(source, USER, MATERIAL, 'reading', SESSION))

    def test_independent_student_skill_scope(self):
        source = ''.join(f'Paragraph {i}. ' + 'Useful neighboring context. ' * 100 + '\n\n' for i in range(100))
        choices = [select_source(source, str(uuid.UUID(int=i)), MATERIAL, 'reading', SESSION) for i in range(20)]
        self.assertGreater(len(set(choices)), 1)
        self.assertNotEqual(select_source(source, USER, MATERIAL, 'reading', SESSION), select_source(source, USER, MATERIAL, 'speaking', SESSION))

    def test_semantic_wrong_key_unrelated_evidence_negation(self):
        for change in ('wrong_key', 'unrelated', 'negative', 'number'):
            data = output()
            row = data['questions'][0]
            if change == 'wrong_key': row['correct_index'] = 1
            elif change == 'unrelated': row['question'] = 'What does rain do to flowers?'
            elif change == 'negative': row['options'][0] = 'Not blue'
            else: row['options'][0] = '2 blue bags'
            with self.subTest(change=change), self.assertRaises(ValueError):
                parse_exercise(data, 'reading', 'B1', SOURCE, 'standard')

    def test_productive_fabrication_explanation_and_meaning(self):
        for change in ('unchanged', 'unrelated', 'explanation', 'example', 'negation'):
            data = feedback(); row = data['criteria_reviews'][1]
            if change == 'unchanged': row['correction'] = row['evidence_from_student_answer']
            elif change == 'unrelated': row['correction'] = 'I fly to Mars.'
            elif change == 'explanation': row['explanation'] = 'Your bag is blue.'
            elif change == 'example': row['improved_example'] = 'I fly to Mars.'
            else: row['correction'] = 'I do not go to campus every morning.'
            with self.subTest(change=change), self.assertRaises(ValueError): parse_corrective_feedback(data, ANSWER, False)

    def test_productive_malformed_envelopes_controlled(self):
        for response in (NS(), NS(choices=[]), NS(choices=[NS()]), NS(choices=[NS(message=NS(content=None))])):
            create = AsyncMock(return_value=response)
            with patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=create)))):
                with self.assertRaises(ValueError): asyncio.run(evaluate_writing('Prompt', ANSWER, 'B1'))
            self.assertEqual(create.await_count, 2)

    def test_media_valid_and_bad_payloads(self):
        for media, content_type, valid in [(b'ID3\x04\x00\x00\x00\x00\x00\x01payload', 'audio/mpeg', True), (b'\xff\xfb' + b'\x00' * 20, '', True), (b'', '', False), (b'{"error":"secret"}', 'application/json', False), (b'<html>secret</html>', 'text/html', False), (b'ID3' + b'x'*12, 'text/html', False), ('not bytes', '', False), (b'garbage'*4, 'audio/mpeg', False)]:
            speech = AsyncMock(return_value=NS(read=lambda: media, headers={'content-type': content_type}))
            with self.subTest(content_type=content_type, valid=valid), patch('app.services.openai_service._get_client', return_value=NS(audio=NS(speech=NS(create=speech)))):
                if valid: self.assertEqual(asyncio.run(generate_tts('Hello', 'B1')), media)
                else:
                    with self.assertRaises(RuntimeError) as exc: asyncio.run(generate_tts('Hello', 'B1'))
                    self.assertNotIn('secret', str(exc.exception))

    def test_valid_whisper_and_placeholder_denied(self):
        for raw, valid in [('  Actual spoken answer.  ', True), (NS(text='Actual spoken answer.'), True), ('(No speech detected)', False)]:
            with patch('app.services.openai_service._get_client', return_value=NS(audio=NS(transcriptions=NS(create=AsyncMock(return_value=raw))))):
                if valid: self.assertEqual(asyncio.run(transcribe_audio(wav(), 'recording.wav', 'audio/wav')), 'Actual spoken answer.')
                else:
                    with self.assertRaises(ValueError): asyncio.run(transcribe_audio(wav(), 'recording.wav', 'audio/wav'))

    def test_stored_review_shapes_preserve_aggregate(self):
        valid = parse_corrective_feedback(feedback(), ANSWER, False)
        self.assertEqual(stored_review(valid), valid)
        for bad in (None, {}, {'version': 1}, {'version': 2, 'criteria_reviews': []}, {'version': 1, 'criteria_reviews': 'bad'}, {'version': 1, 'question_reviews': [None]}):
            self.assertIsNone(stored_review(bad))
        for field in ('criterion', 'score', 'what_was_good', 'explanation', 'practice_tip'):
            bad = copy.deepcopy(valid); bad['criteria_reviews'][0][field] = None
            self.assertIsNone(stored_review(bad))


class MaterialReconciliation(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        self.row = {'id': MATERIAL, 'class_id': MATERIAL, 'added_by': USER, 'file_url': f'{MATERIAL}/{USER}/{SESSION}.pdf', 'deletion_state': 'active'}

    def tearDown(self):
        self.client.close(); app.dependency_overrides.clear()

    def test_storage_success_db_failure_then_missing_storage_retry(self):
        events = []
        def mark(table, filters, data):
            events.append('mark'); self.row.update(data); return dict(self.row)
        objects = {self.row['file_url']}
        def remove(bucket, path):
            self.assertEqual(self.row['deletion_state'], 'pending_delete')
            events.append('storage'); objects.discard(path)  # idempotent absent object
        with patch('app.routes.materials._fetch_and_authorize', side_effect=lambda *a, **k: dict(self.row)), patch('app.routes.materials._require_teacher_class'), patch('app.routes.materials.supabase_get_one', return_value=None), patch('app.routes.materials.supabase_update_one', side_effect=mark) as update, patch('app.routes.materials.supabase_delete_object', side_effect=remove), patch('app.routes.materials.supabase_delete', side_effect=[RuntimeError('DB secret'), {'id': MATERIAL}]) as delete:
            first = self.client.delete(f'/api/materials/{MATERIAL}')
            self.assertEqual(first.status_code, 502); self.assertFalse(objects)
            self.assertEqual(self.row['deletion_state'], 'pending_delete')
            second = self.client.delete(f'/api/materials/{MATERIAL}')
            self.assertEqual(second.status_code, 200); self.assertEqual(update.call_count, 1)
            self.assertEqual(delete.call_args.args[1]['deletion_state'], 'pending_delete')
        self.assertEqual(events, ['mark', 'storage', 'storage'])

    def test_mark_failure_never_touches_storage(self):
        with patch('app.routes.materials._fetch_and_authorize', return_value=self.row), patch('app.routes.materials._require_teacher_class'), patch('app.routes.materials.supabase_get_one', return_value=None), patch('app.routes.materials.supabase_update_one', side_effect=RuntimeError('007 missing')), patch('app.routes.materials.supabase_delete_object') as storage:
            self.assertEqual(self.client.delete(f'/api/materials/{MATERIAL}').status_code, 502)
        storage.assert_not_called()

    def test_history_material_never_touches_storage(self):
        with patch('app.routes.materials._fetch_and_authorize', return_value=self.row), patch('app.routes.materials._require_teacher_class'), patch('app.routes.materials.supabase_get_one', return_value={'id': SESSION}), patch('app.routes.materials.supabase_delete_object') as storage:
            self.assertEqual(self.client.delete(f'/api/materials/{MATERIAL}').status_code, 409)
        storage.assert_not_called()

    def test_archived_scope_stops_all_skills_before_generation(self):
        states = (
            {"archived_at": "2026-11-28", "classes": {"status": "Active"}},
            {"archived_at": None, "classes": {"status": "Archived"}},
            {"archived_at": None, "classes": {"status": "Active"}, "class_chapters": {"archived_at": "2026-11-28"}},
        )
        with (
            patch("app.core.authorization._get_profile", return_value=ACTIVE),
            patch("app.core.authorization._check_student_material_access"),
            patch("app.routes.ai.supabase_get_one") as lookup,
            patch("app.routes.ai._generate_with_coordination", new_callable=AsyncMock) as generate,
        ):
            for state in states:
                lookup.return_value = {**self.row, **state}
                for skill in ("reading", "listening", "writing", "speaking"):
                    with self.subTest(state=state, skill=skill):
                        response = self.client.post("/api/ai/exercise", json={
                            "action_id": str(uuid.uuid4()),
                            "material_id": MATERIAL,
                            "level": "B1",
                            "skill": skill,
                        })
                        self.assertEqual(response.status_code, 409)
                        self.assertIn("archived", response.json()["detail"])
            generate.assert_not_awaited()

    def test_archived_material_pdf_access_is_limited_to_authorized_staff(self):
        with (
            patch("app.core.authorization._get_profile") as profile,
            patch("app.core.authorization._check_student_material_access"),
            patch("app.core.authorization._check_teacher_material_access"),
            patch("app.routes.materials.supabase_get_one") as lookup,
            patch("app.routes.materials.supabase_create_signed_url", return_value="https://storage.example.invalid/pdf") as sign,
        ):
            for state in (
                {"archived_at": "2026-11-28"},
                {"archived_at": None, "class_chapters": {"archived_at": "2026-11-28"}},
            ):
                with self.subTest(state=state):
                    lookup.return_value = {**self.row, "classes": {"status": "Active"}, **state}
                    sign.reset_mock()
                    profile.return_value = {**ACTIVE, "role": "student"}
                    response = self.client.get(f"/api/materials/{MATERIAL}/download-url")
                    self.assertEqual(response.status_code, 409)
                    sign.assert_not_called()
                    profile.return_value = {**ACTIVE, "role": "teacher"}
                    response = self.client.get(f"/api/materials/{MATERIAL}/download-url")
                    self.assertEqual(response.status_code, 200)
                    sign.assert_called_once()

    def test_archived_chapter_rejects_upload_before_storage(self):
        with (
            patch("app.routes.materials._require_teacher_class"),
            patch("app.routes.materials.supabase_get_one", return_value={
                "chapter_id": MATERIAL, "archived_at": "2026-11-28",
            }),
            patch("app.routes.materials.supabase_upload_object") as store,
        ):
            response = self.client.post(
                "/api/materials",
                data={"class_id": MATERIAL, "chapter_id": MATERIAL, "title": "Archived"},
                files={"file": ("fixture.pdf", b"%PDF-1.7", "application/pdf")},
            )
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()["detail"], "Restore the chapter before uploading materials.")
            store.assert_not_called()

    def test_pending_material_blocks_all_read_roles(self):
        self.row['deletion_state'] = 'pending_delete'
        for role in ('student', 'teacher', 'admin'):
            with patch('app.core.authorization._get_profile', return_value={**ACTIVE, 'role': role}), patch('app.core.authorization._check_student_material_access'):
                with self.assertRaises(Exception) as exc: require_material_access(IDENTITY, self.row)
                self.assertEqual(exc.exception.status_code, 409)

    def test_placeholder_never_evaluated(self):
        row = {'id': SESSION, 'student_id': USER, 'skill': 'speaking', 'score': None}
        with patch('app.core.authorization.supabase_get_one', return_value=ACTIVE), patch('app.routes.evaluate.supabase_get_one', return_value=row), patch('app.routes.evaluate.evaluate_speaking', new_callable=AsyncMock) as evaluate:
            response = self.client.post('/api/ai/evaluate', json={'session_id': SESSION, 'answer': '(No speech detected)'})
        self.assertEqual(response.status_code, 409); evaluate.assert_not_called()  # No server STT receipt.

    def test_routes_hide_upstream_diagnostics(self):
        with patch('app.routes.materials.supabase_get_one', side_effect=RuntimeError('PostgREST provider secret https://private.invalid/path')):
            response = self.client.get(f'/api/materials/{MATERIAL}')
        self.assertEqual(response.status_code, 502)
        for text in ('PostgREST', 'secret', 'https://', 'RuntimeError'): self.assertNotIn(text, response.text)

    def test_empty_whisper_route_is_friendly_not_success(self):
        client = NS(audio=NS(transcriptions=NS(create=AsyncMock(return_value='   '))))
        row={'id':SESSION,'student_id':USER,'skill':'speaking','score':None,'writing_text':None,'answers':None}
        with patch('app.core.authorization.supabase_get_one', return_value=ACTIVE), patch('app.routes.transcribe.supabase_get_one',return_value=row), patch('app.services.openai_service._get_client', return_value=client):
            response = self.client.post('/api/ai/transcribe', data={'session_id':SESSION,'request_id':SESSION}, files={'audio': ('recording.wav', wav(), 'audio/wav')})
        self.assertEqual(response.status_code, 400)
        self.assertIn('No speech was detected', response.json()['detail'])
        self.assertNotIn('transcript', response.json())

    def test_unexpected_failure_never_logs_or_returns_payload(self):
        with patch('app.routes.materials.supabase_get_one', side_effect=IndexError('SECRET private URL https://private.invalid')), self.assertLogs('ulex', level='ERROR') as logs:
            response = self.client.get(f'/api/materials/{MATERIAL}')
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('SECRET', response.text + str(logs.output))
        self.assertNotIn('https://', response.text + str(logs.output))

    def test_whisper_provider_timeout_429_500_hidden(self):
        import httpx
        from openai import APITimeoutError, RateLimitError, InternalServerError
        request = httpx.Request('POST', 'https://provider.invalid')
        for error in (APITimeoutError(request=request), RateLimitError('SECRET', response=httpx.Response(429, request=request), body={}), InternalServerError('SECRET', response=httpx.Response(500, request=request), body={})):
            create = AsyncMock(side_effect=error)
            client = NS(audio=NS(transcriptions=NS(create=create)))
            with patch('app.services.openai_service._get_client', return_value=client), self.assertLogs('ulex.provider', level='WARNING') as logs:
                with self.assertRaises(RuntimeError) as exc: asyncio.run(transcribe_audio(wav(), 'recording.wav', 'audio/wav'))
            self.assertEqual(create.await_count, 1)
            self.assertNotIn('SECRET', str(exc.exception) + str(logs.output))
            self.assertNotIn('https://', str(logs.output))

    def test_cross_class_pending_material_keeps_403_before_state(self):
        from fastapi import HTTPException
        self.row['deletion_state'] = 'pending_delete'
        with patch('app.core.authorization._get_profile', return_value=ACTIVE), patch('app.core.authorization._check_student_material_access', side_effect=HTTPException(403, 'Access denied')):
            with self.assertRaises(HTTPException) as exc: require_material_access(IDENTITY, self.row)
        self.assertEqual(exc.exception.status_code, 403)

    def test_historical_null_feedback_with_malformed_detail_keeps_zero_score(self):
        row = {'id': SESSION, 'student_id': USER, 'skill': 'writing', 'score': 0, 'feedback': None, 'answers': {'_ulex_review_v1': {'version': 1, 'criteria_reviews': 'bad'}}}
        with patch('app.core.authorization.supabase_get_one', return_value=ACTIVE), patch('app.routes.evaluate.supabase_get_one', return_value=row):
            response = self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['score'], 0)
        self.assertEqual(response.json()['feedback'], '')
        self.assertIsNone(response.json()['review'])
