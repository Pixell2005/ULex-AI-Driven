"""Public routes must reject before provider dispatch when authorization or coordination fails."""
import unittest
from unittest.mock import patch

import httpx

from app.core.auth import get_current_user
from app.core.config import settings
from app.main import app
from test_phase16_security import ACTIVE, IDENTITY, MATERIAL, OTHER, SESSION


class RuntimeCostBoundaries(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.prior = app.dependency_overrides.copy()
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://testserver')
        self.addAsyncCleanup(self.client.aclose)
        self.addCleanup(self.restore_auth)

    def restore_auth(self):
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self.prior)

    async def test_generation_fails_closed_for_all_skills_before_claim_and_storage(self):
        material = {'id': MATERIAL, 'class_id': OTHER, 'file_url': 'private/lesson.pdf'}
        profile = {**ACTIVE, 'cefr_level': 'C1'}
        for skill in ('reading', 'listening', 'speaking', 'writing'):
            with (
                self.subTest(skill=skill),
                patch.object(settings, 'GENERATION_SINGLE_FLIGHT_ENABLED', False),
                patch.object(settings, 'LISTENING_NEW_GENERATION_DISABLED', False),
                patch('app.routes.ai.supabase_get_one', side_effect=[material, profile]),
                patch('app.core.authorization.supabase_get_one', side_effect=[profile, {'class_id': OTHER}]),
                patch('app.services.generation_singleflight.guard') as claim,
                patch('app.routes.ai._generate_authorized') as dispatch,
            ):
                result = await self.client.post('/api/ai/exercise', json={
                    'action_id': SESSION, 'material_id': MATERIAL, 'skill': skill, 'level': 'B1',
                })
                self.assertEqual(result.status_code, 503)
                self.assertEqual(result.json()['detail']['code'], 'generation_coordination_unavailable')
                claim.assert_not_called()
                dispatch.assert_not_called()

    async def test_unbound_audio_is_development_admin_only(self):
        for environment, role, status, expected in (
            ('production', 'student', 'Active', 403),
            ('development', 'teacher', 'Active', 403),
            ('production', 'admin', 'Active', 404),
            ('development', 'admin', 'Inactive', 403),
            ('development', 'admin', 'Active', 200),
        ):
            with (
                self.subTest(environment=environment, role=role, status=status),
                patch.object(settings, 'APP_ENV', environment),
                patch('app.core.authorization.supabase_get_one', return_value={**ACTIVE, 'role': role, 'status': status}),
                patch('app.routes.tts.generate_tts', return_value=b'synthetic audio') as provider,
            ):
                result = await self.client.post('/api/ai/tts', json={'text': 'Offline audio sample.', 'level': 'B1'})
                self.assertEqual(result.status_code, expected)
                self.assertNotIn('access-control-allow-origin', result.headers)
                self.assertEqual(provider.await_count, int(expected == 200))
                if expected == 200:
                    self.assertEqual(result.headers['cache-control'], 'no-store')

    async def test_development_audio_provider_failure_does_not_disclose_details(self):
        with (
            patch.object(settings, 'APP_ENV', 'development'),
            patch('app.core.authorization.supabase_get_one', return_value={**ACTIVE, 'role': 'admin'}),
            patch('app.routes.tts.generate_tts', side_effect=RuntimeError('PRIVATE_PROVIDER_RESPONSE')) as provider,
        ):
            result = await self.client.post('/api/ai/tts', json={'text': 'Offline audio sample.', 'level': 'B1'})
        self.assertEqual(result.status_code, 502)
        self.assertEqual(result.json()['detail'], 'Listening audio could not be generated.')
        provider.assert_awaited_once()

    async def test_former_teacher_cannot_sign_a_pdf_they_uploaded(self):
        material = {'id': MATERIAL, 'class_id': SESSION, 'added_by': IDENTITY.user_id,
                    'file_url': 'private/lesson.pdf'}
        with (
            patch('app.routes.materials.supabase_get_one', return_value=material),
            patch('app.core.authorization.supabase_get_one',
                  side_effect=[{**ACTIVE, 'role': 'teacher'}, {'teacher_id': OTHER}]),
            patch('app.routes.materials.supabase_create_signed_url') as sign,
        ):
            result = await self.client.get(f'/api/materials/{MATERIAL}/download-url')
        self.assertEqual(result.status_code, 403)
        sign.assert_not_called()

    async def test_auth_outage_and_invalid_shape_do_not_look_like_expired_credentials(self):
        app.dependency_overrides.pop(get_current_user)
        for status, payload, expected in (
            (401, {'message': 'PRIVATE_AUTH_RESPONSE'}, 401),
            (503, {'message': 'PRIVATE_AUTH_RESPONSE'}, 502),
            (200, ['PRIVATE_AUTH_RESPONSE'], 502),
        ):
            with (
                self.subTest(status=status),
                patch('httpx.AsyncClient.get', return_value=httpx.Response(status, json=payload)),
                patch('app.routes.materials.supabase_get_one') as metadata,
            ):
                result = await self.client.request('GET', f'/api/materials/{MATERIAL}/download-url',
                                                   headers={'Authorization': 'Bearer synthetic-user'})
                self.assertEqual(result.status_code, expected)
                self.assertNotIn('PRIVATE_AUTH_RESPONSE', result.text)
                metadata.assert_not_called()
