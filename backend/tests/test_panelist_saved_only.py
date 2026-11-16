"""ASGI checks for the saved-only boundary. Auth, rows and network are synthetic."""
from copy import deepcopy
from contextlib import ExitStack
import re
from unittest import TestCase
from unittest.mock import AsyncMock, patch
from uuid import UUID

import httpx
from fastapi.testclient import TestClient

from app.core import authorization
from app.core.config import Settings, settings
from app.main import app
from app.routes import evaluate


SKILLS = ('reading', 'listening', 'speaking', 'writing')
SESSIONS = {skill: str(UUID(int=i)) for i, skill in enumerate(SKILLS, 1)}
PENDING = str(UUID(int=5))
MATERIAL = str(UUID(int=6))
ACTORS = {
    'owner': ('student', 'Active'), 'other': ('student', 'Active'),
    'inactive': ('student', 'Inactive'), 'teacher': ('teacher', 'Active'),
    'admin': ('admin', 'Active'),
}
ACTOR_IDS = {name: str(UUID(int=i)) for i, name in enumerate(ACTORS, 10)}


class PanelistSavedOnlyTests(TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.client = stack.enter_context(TestClient(app, raise_server_exceptions=False))
        stack.enter_context(patch.object(settings, 'PANELIST_SAVED_ONLY_MODE', True))
        stack.enter_context(patch.object(settings, 'APP_ENV', 'test'))
        stack.enter_context(patch.object(settings, 'GENERATION_DIAGNOSTICS', True))
        stack.enter_context(patch('app.core.auth._AUTH_USER_URL', 'https://auth.invalid/auth/v1/user'))
        self.network = stack.enter_context(patch.object(httpx.HTTPTransport, 'handle_request',
                                                       side_effect=AssertionError('Offline fixture')))
        self.auth = stack.enter_context(patch.object(httpx.AsyncHTTPTransport, 'handle_async_request',
                                                    new_callable=AsyncMock, side_effect=self.auth_response))
        self.provider = stack.enter_context(patch('app.services.openai_service._get_client',
                                                 side_effect=AssertionError('Provider forbidden')))
        self.write = stack.enter_context(patch.object(evaluate, 'supabase_update_one',
                                                     side_effect=AssertionError('Writes forbidden')))
        self.addCleanup(self.write.assert_not_called)
        self.addCleanup(self.provider.assert_not_called)
        self.addCleanup(self.network.assert_not_called)

    @staticmethod
    def auth_response(request):
        assert request.method == 'GET' and request.url.path == '/auth/v1/user'
        actor = request.headers['authorization'].removeprefix('Bearer ')
        if actor not in ACTOR_IDS:
            return httpx.Response(401, json={})
        return httpx.Response(200, json={'id': ACTOR_IDS[actor]})

    def test_every_registered_non_allowlisted_route_stops_before_dispatch(self):
        paths = app.openapi()['paths']
        targets = [(method.upper(), path.replace('{role}', 'student'))
                   for path, methods in paths.items() for method in methods
                   if (method, path) not in {('get', '/health'), ('get', '/api/auth/me'), ('get', '/api/ai/review/{session_id}')}]
        self.assertIn(('POST', '/api/ai/evaluate/speaking-resume/{session_id}'), targets)
        self.assertIn(('GET', '/api/ai/evaluation-status/{session_id}'), targets)
        for extra in ('/docs', '/redoc', '/docs/oauth2-redirect', '/openapi.json', '/api/future',
                      '/api/ai/review/not-a-uuid', '/api/ai/review/' + PENDING + '/extra'):
            targets.append(('GET', extra))
        for verb in ('HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'):
            targets.append((verb, '/api/ai/review/' + PENDING))

        with (
            patch.object(app.router, 'middleware_stack', new_callable=AsyncMock) as dispatch,
            patch('app.core.generation_diagnostics._emit') as write_trace,
        ):
            for method, path in targets:
                path = re.sub(r'\{[^}]+\}', PENDING, path)
                with self.subTest(method=method, path=path):
                    response = self.client.request(method, path, headers={'Authorization': 'Bearer owner'})
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.headers['cache-control'], 'no-store')
                    if method != 'HEAD':
                        self.assertEqual(response.json()['detail']['code'], 'panelist_saved_only')
                        self.assertNotIn(PENDING, response.text)
            for skill in SKILLS:
                response = self.client.post('/api/ai/exercise', json={
                    'skill': skill, 'material_id': MATERIAL, 'level': 'B1', 'action_id': PENDING,
                }, headers={'Authorization': 'Bearer owner'})
                self.assertEqual(response.status_code, 503)
            dispatch.assert_not_awaited()
            write_trace.assert_not_called()
        self.auth.assert_not_awaited()

    def test_saved_review_for_four_skills_and_deep_link_authorization(self):
        profiles = {ACTOR_IDS[name]: {'id': ACTOR_IDS[name], 'role': role, 'status': status}
                    for name, (role, status) in ACTORS.items()}
        rows = {key: {'id': key, 'student_id': ACTOR_IDS['owner'], 'material_id': MATERIAL,
                      'skill': skill, 'score': 0 if skill in ('reading', 'listening') else 72,
                      'feedback': 'Saved fixture feedback', 'strengths': [], 'improvements': [],
                      'score_breakdown': None, 'writing_text': None, 'cefr_level_at_session': 'B1',
                      'answers': {'0': 1} if skill in ('reading', 'listening') else {},
                      'created_at': '2026-11-08T00:00:00Z', 'duration_seconds': 60}
                for skill, key in SESSIONS.items()}
        rows[PENDING] = {**rows[SESSIONS['speaking']], 'id': PENDING, 'score': None}
        questions = [{'question_index': 0, 'question_text': 'Which route does the bus take?',
                      'options': ['Main road', 'West road', 'East road', 'North road'], 'correct_index': 0,
                      'reading_passage': 'The bus takes the main road.', 'review_metadata': None}]
        before = deepcopy((rows, questions))

        def read(table, filters, columns):
            if table == 'practice_sessions':
                return rows.get(filters['id'])
            if table == 'materials':
                return {'id': MATERIAL, 'title': 'Saved material'}
            if table in ('practice_generation_actions', 'exercise_questions'):
                return None
            self.fail(f'Unexpected read {table}')

        def select(table, params):
            self.assertEqual(table, 'exercise_questions')
            self.assertIn(params['session_id'], [f'eq.{SESSIONS[s]}' for s in ('reading', 'listening')])
            return questions

        with (
            patch.object(authorization, 'supabase_get_one', side_effect=lambda table, filters, columns: profiles[filters['id']]),
            patch.object(evaluate, 'supabase_get_one', side_effect=read),
            patch.object(evaluate, 'supabase_select', side_effect=select) as select_questions,
        ):
            for skill, session in SESSIONS.items():
                path = '/api/ai/review/' + session
                with self.subTest(skill=skill):
                    owner = self.client.get(path, headers={'Authorization': 'Bearer owner'})
                    self.assertEqual(owner.status_code, 200, owner.text)
                    self.assertEqual(owner.headers['cache-control'], 'no-store')
                    self.assertEqual((owner.json()['skill'], owner.json()['score']), (skill, rows[session]['score']))
                    self.assertNotIn('correct_index', owner.text)
                    if skill in ('reading', 'listening'):
                        self.assertEqual(owner.json()['review']['question_reviews'][0]['correct_answer'], 'Main road')
                    allowed_reads = select_questions.call_count
                    for actor in ('other', 'inactive', 'teacher', 'admin', 'invalid', None):
                        response = self.client.get(path, headers={'Authorization': 'Bearer ' + actor} if actor else {})
                        self.assertEqual(response.status_code, 403 if actor in ACTORS else 401)
                        self.assertNotIn('Saved fixture feedback', response.text)
                        self.assertNotIn('Main road', response.text)
                    self.assertEqual(select_questions.call_count, allowed_reads)
            pending = self.client.get('/api/ai/review/' + PENDING, headers={'Authorization': 'Bearer owner'})
            self.assertEqual(pending.status_code, 409)
        self.assertEqual((rows, questions), before)

    def test_health_auth_and_cors_work_without_opening_methods(self):
        origin = settings.CORS_ORIGINS[0]
        self.assertEqual(self.client.get('/health').status_code, 200)
        auth = self.client.get('/api/auth/me', headers={'Authorization': 'Bearer owner'})
        self.assertEqual(auth.json()['user_id'], ACTOR_IDS['owner'])
        preflight = self.client.options('/api/ai/review/' + PENDING,
                                        headers={'Origin': origin, 'Access-Control-Request-Method': 'GET',
                                                 'Access-Control-Request-Headers': 'authorization'})
        self.assertEqual(preflight.status_code, 200)
        denied = self.client.post('/api/ai/evaluate', headers={'Origin': origin})
        self.assertEqual(denied.status_code, 503)
        self.assertEqual(denied.headers['access-control-allow-origin'], origin)

    def test_default_false_preserves_route_dispatch(self):
        self.assertFalse(Settings.model_fields['PANELIST_SAVED_ONLY_MODE'].default)
        with (patch.object(settings, 'PANELIST_SAVED_ONLY_MODE', False),
              patch('app.core.generation_diagnostics._emit') as write_trace):
            self.assertEqual(self.client.get('/openapi.json').status_code, 200)
            self.assertEqual(self.client.get('/api/future').status_code, 404)
            self.assertNotEqual(self.client.post('/api/ai/exercise', json={}).status_code, 503)
            write_trace.assert_called_once()
