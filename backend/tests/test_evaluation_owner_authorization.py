"""ASGI authorization regression tests with synthetic actors and mock storage."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from app.core import authorization
from app.core.auth import AuthenticatedUser, get_current_user
from app.main import app
from app.routes import evaluate, tts
from test_listening_native_pdf import OWNER, OTHER, SESSION
from test_reading_native_pdf import Harness


class OwnerAuthorizationTests(unittest.TestCase):
    def setUp(self):
        previous = dict(app.dependency_overrides)

        async def actor(request: Request):
            return AuthenticatedUser(request.headers.get('x-synthetic-owner', OWNER), None)

        app.dependency_overrides[get_current_user] = actor
        self.addCleanup(self.restore_overrides, previous)
        self.client = TestClient(app, raise_server_exceptions=False)
        self.addCleanup(self.client.close)

    @staticmethod
    def restore_overrides(previous):
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)

    def test_evaluation_denies_before_reading_answers_or_questions(self):
        roles = [
            ('admin', 'Active', OWNER),
            ('teacher', 'Active', OWNER),
            ('student', 'Active', OTHER),
            ('student', 'Inactive', OWNER),
        ]
        for skill in ('reading', 'listening', 'speaking', 'writing'):
            for score in (None, 0):
                for role, status, actor in roles:
                    with self.subTest(skill=skill, score=score, role=role, status=status, actor=actor):
                        row = {'id': SESSION, 'student_id': OWNER, 'skill': skill, 'score': score,
                               'writing_text': 'PRIVATE_FIXTURE', 'answers': {'sidecar': 'PRIVATE_FIXTURE'}}
                        with (
                            patch.object(authorization, 'supabase_get_one', return_value={'role': role, 'status': status}),
                            patch.object(evaluate, 'supabase_get_one', return_value=row) as read,
                            patch.object(evaluate, 'supabase_select') as select,
                            patch.object(evaluate, 'supabase_update_one') as write,
                            patch('app.services.writing_ai_first.evaluate', new_callable=AsyncMock) as writing,
                            patch.object(evaluate, 'evaluate_speaking', new_callable=AsyncMock) as speaking,
                        ):
                            response = self.client.post('/api/ai/evaluate', headers={'x-synthetic-owner': actor},
                                json={'session_id': SESSION, 'answer': 'PRIVATE_FIXTURE', 'answers': {'0': 0}})
                        self.assertEqual(response.status_code, 403)
                        self.assertEqual(set(response.json()), {'detail'})
                        self.assertNotIn('PRIVATE_FIXTURE', response.text)
                        self.assertNotIn(SESSION, response.text)
                        read.assert_called_once_with(table='practice_sessions', filters={'id': SESSION}, columns='id,student_id')
                        select.assert_not_called()
                        write.assert_not_called()
                        writing.assert_not_awaited()
                        speaking.assert_not_awaited()

    def test_session_audio_denies_before_script_synthesis_or_receipt(self):
        for role, status, actor in [('admin', 'Active', OWNER), ('teacher', 'Active', OWNER),
                                    ('student', 'Active', OTHER), ('student', 'Inactive', OWNER)]:
            for score in (None, 0):
                with self.subTest(role=role, status=status, score=score):
                    row = {'id': SESSION, 'student_id': OWNER, 'skill': 'listening', 'score': score,
                           'answers': {'receipt': 'PRIVATE_FIXTURE'}}
                    with (
                        patch.object(authorization, 'supabase_get_one', return_value={'role': role, 'status': status}),
                        patch.object(tts, 'supabase_get_one', return_value=row) as read,
                        patch.object(tts, 'supabase_select') as select,
                        patch.object(tts, 'generate_listening_audio', new_callable=AsyncMock) as synth,
                        patch.object(tts, 'supabase_update_one') as write,
                    ):
                        response = self.client.post(f'/api/ai/tts/session/{SESSION}', headers={'x-synthetic-owner': actor})
                    self.assertEqual(response.status_code, 403)
                    self.assertEqual(set(response.json()), {'detail'})
                    self.assertNotIn(SESSION, response.text)
                    self.assertNotIn('PRIVATE_FIXTURE', response.text)
                    if status == 'Active':
                        read.assert_called_once_with('practice_sessions', {'id': SESSION}, 'id,student_id')
                    else:
                        read.assert_not_called()
                    select.assert_not_called()
                    synth.assert_not_awaited()
                    write.assert_not_called()

    def test_owner_change_before_detail_lookup_cannot_reach_evaluation(self):
        identity = {'id': SESSION, 'student_id': OWNER}
        with (
            patch.object(authorization, 'supabase_get_one', return_value={'role': 'student', 'status': 'Active'}),
            patch.object(evaluate, 'supabase_get_one', side_effect=[identity, None]) as read,
            patch.object(evaluate, 'supabase_select') as select,
            patch.object(evaluate, 'supabase_update_one') as write,
        ):
            response = self.client.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': {'0': 0}})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(read.call_args.kwargs['filters'], {'id': SESSION, 'student_id': OWNER})
        select.assert_not_called()
        write.assert_not_called()

    def test_recovery_checks_readback_owner_before_projection(self):
        for skill in ('reading', 'listening', 'speaking', 'writing'):
            with (
                self.subTest(skill=skill),
                patch.object(evaluate, '_writing_projection') as writing,
                patch.object(evaluate, '_reading_projection') as reading,
                patch.object(evaluate, '_speaking_projection') as speaking,
                patch('app.services.listening_native.review') as listening,
            ):
                row = {'id': SESSION, 'student_id': OTHER, 'skill': skill, 'score': 0}
                with self.assertRaises(HTTPException) as raised:
                    evaluate._completed_response(row, evaluate.EvaluateRequest(session_id=SESSION, answer='synthetic'),
                                                 AuthenticatedUser(OWNER, None))
                self.assertEqual(raised.exception.status_code, 403)
                for projection in (writing, reading, speaking, listening):
                    projection.assert_not_called()


class OwnerRaceTests(unittest.TestCase):
    def test_owner_change_before_cas_and_lost_ack_cannot_return_other_owner_result(self):
        for lost_ack in (False, True):
            with self.subTest(lost_ack=lost_ack), Harness() as h:
                self.assertEqual(h.generate().status_code, 200)

                def moved(table, filters, data):
                    self.assertEqual(filters, {'id': SESSION, 'student_id': OWNER, 'score': None})
                    h.row.update(student_id=OTHER, score=100)
                    if lost_ack:
                        raise RuntimeError('Synthetic ambiguous acknowledgement')
                    return h.update(table, filters, data)

                with (
                    patch.object(evaluate, 'supabase_update_one', side_effect=moved) as write,
                    patch.object(evaluate, '_reading_projection') as projection,
                ):
                    result = h.evaluate()
                self.assertEqual(result.status_code, 502 if lost_ack else 409)
                self.assertEqual(set(result.json()), {'detail'})
                self.assertEqual(h.writes, 0)
                self.assertEqual(write.call_count, 1)
                projection.assert_not_called()

    def test_second_event_loop_cannot_submit_as_admin_while_owner_writes(self):
        with Harness() as h, TestClient(app, raise_server_exceptions=False) as other_loop:
            self.assertEqual(h.generate().status_code, 200)
            ready, release = Event(), Event()
            original_read = h.read

            def profile(table, filters, columns):
                if table == 'profiles' and filters['id'] == OTHER:
                    return {'role': 'admin', 'status': 'Active'}
                return original_read(table, filters, columns)

            def update(table, filters, data):
                ready.set()
                if not release.wait(5):
                    raise RuntimeError('Synthetic CAS timed out')
                return h.update(table, filters, data)

            payload = {'session_id': SESSION, 'answers': {str(i): row['correct_index'] for i, row in enumerate(h.rows)}}
            with (
                patch.object(authorization, 'supabase_get_one', side_effect=profile),
                patch.object(evaluate, 'supabase_update_one', side_effect=update) as write,
                ThreadPoolExecutor(2) as workers,
            ):
                owner = workers.submit(h.browser.post, '/api/ai/evaluate', json=payload)
                try:
                    self.assertTrue(ready.wait(5))
                    foreign = workers.submit(other_loop.post, '/api/ai/evaluate', json=payload,
                                             headers={'x-synthetic-owner': OTHER})
                    result = foreign.result(timeout=3)
                    self.assertEqual(result.status_code, 403)
                    self.assertEqual(set(result.json()), {'detail'})
                    self.assertEqual(write.call_count, 1)
                finally:
                    release.set()
                self.assertEqual(owner.result(timeout=5).status_code, 200)
            self.assertEqual((h.writes, len(h.calls)), (1, 2))
