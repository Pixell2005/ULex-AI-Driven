"""Removed runtime endpoint; retain test-only loaded-code identity and zero network."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings
from speaking_runtime_identity_test_support import runtime_identity, CATEGORIES


class RuntimeIdentityTests(unittest.TestCase):
    def request(self, environment, host='127.0.0.1', headers=None):
        with patch.object(settings, 'APP_ENV', environment), \
             patch('httpx.AsyncClient.request', side_effect=AssertionError('Network forbidden')) as network, \
             patch('httpx.HTTPTransport.handle_request', side_effect=AssertionError('Network forbidden')) as sync_network, \
             patch('app.services.openai_service._get_client', side_effect=AssertionError('Provider forbidden')), \
             patch('app.core.auth.get_current_user', side_effect=AssertionError('Auth forbidden')), \
             TestClient(app, client=(host, 12345)) as client:
            response = client.get('/api/dev/speaking-runtime-identity', headers=headers)
            network.assert_not_called()
            sync_network.assert_not_called()
            return response

    def test_development_and_test_endpoint_removed(self):
        for env in ['development', 'test']:
            response = self.request(env)
            self.assertEqual(response.status_code, 404)

    def test_production_and_unknown_unavailable(self):
        for env in ['production', 'staging', '']:
            self.assertEqual(self.request(env).status_code, 404)

    def test_remote_denied_even_with_forwarded_loopback(self):
        self.assertEqual(self.request('development', '192.0.2.10', {'X-Forwarded-For': '127.0.0.1'}).status_code, 404)
        self.assertEqual(self.request('development', '::1').status_code, 404)

    def test_offline_helper_matches_loaded_test_only_identity(self):
        script = Path(__file__).resolve().parents[2]/'docs/speaking-worker-identity-expected.py'
        expected = json.loads(subprocess.check_output([sys.executable, str(script)], text=True))
        self.assertEqual(runtime_identity(), expected)

    def test_fixed_fields_categories_and_flags_only(self):
        value = runtime_identity()
        self.assertEqual(set(value), {'runtime_identity_version', 'score_location_tagging', 'score_categories',
            'speaking_score_exception_loaded', 'semantic_speaking_path_loaded', 'source_signature'})
        self.assertEqual(value['score_categories'], list(CATEGORIES))
        for key in ['score_location_tagging', 'speaking_score_exception_loaded', 'semantic_speaking_path_loaded']:
            self.assertIs(value[key], True)
        self.assertRegex(value['source_signature'], r'^[0-9a-f]{24}$')
        self.assertNotIn('/api/dev/speaking-runtime-identity', app.openapi()['paths'])

    def test_loaded_bytecode_not_disk_source_and_changes_detected(self):
        from app.services import speaking_feedback
        expected = runtime_identity()['source_signature']
        with patch('inspect.getsource', side_effect=AssertionError('Disk source forbidden')):
            self.assertEqual(runtime_identity()['source_signature'], expected)
        original = speaking_feedback.parse.__code__
        def replacement(data, transcript): return None
        try:
            speaking_feedback.parse.__code__ = replacement.__code__
            self.assertNotEqual(runtime_identity()['source_signature'], expected)
            self.assertFalse(runtime_identity()['semantic_speaking_path_loaded'])
        finally:
            speaking_feedback.parse.__code__ = original

    def test_no_debug_route_or_production_identity_modules_remain(self):
        root = Path(__file__).resolve().parents[2]
        self.assertFalse((root/'backend/app/routes/speaking_runtime_identity.py').exists())
        self.assertFalse((root/'backend/app/core/speaking_runtime_identity.py').exists())
        self.assertFalse(any(getattr(route,'path','')=='/api/dev/speaking-runtime-identity' for route in app.routes))

    def test_existing_main_behavior_changes_only_by_removing_router_hook(self):
        root = Path(__file__).resolve().parents[2]
        from speaking_pilot_preservation_support import before_pilot
        current = before_pilot('backend/app/main.py', (root/'backend/app/main.py').read_bytes()).decode().replace('\r\n', '\n')
        self.assertNotIn('speaking_runtime_identity',current)
        original = subprocess.check_output(['git', 'show', '258e73b:backend/app/main.py'], cwd=root, text=True)
        self.assertEqual(current, original)
