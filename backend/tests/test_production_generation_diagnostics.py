"""Exercise the production log boundary with the real Listening V3 route offline."""
from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch
from uuid import UUID

from app.core import generation_diagnostics as diagnostics
from app.core.config import Settings, settings
from app.services import listening_native
from test_listening_generation_v3 import V3Harness
from test_listening_native_pdf import ACTION, MATERIAL


RAILWAY_REQUEST_ID = 'XB_y-223SqWj2pGXmrpb1w'


class ProductionGenerationDiagnosticsTests(unittest.TestCase):
    def generate(self, harness, *, enabled=True, environment='production', request_id=RAILWAY_REQUEST_ID,
                 valid_request=True):
        body = {'material_id': MATERIAL, 'skill': 'listening', 'level': 'C2'}
        if valid_request:
            body['action_id'] = ACTION
        output = StringIO()
        with patch.multiple(settings, APP_ENV=environment, GENERATION_DIAGNOSTICS=False,
                            GENERATION_DEEP_DIAGNOSTICS=True, GENERATION_PRODUCTION_DIAGNOSTICS=enabled,
                            PANELIST_SAVED_ONLY_MODE=False, LISTENING_NEW_GENERATION_DISABLED=False), \
             patch.object(diagnostics.deep, 'start') as deep, patch.object(diagnostics, '_emit') as disk, \
             redirect_stdout(output):
            response = harness.browser.post('/api/ai/exercise', json=body, headers={
                'X-Railway-Request-Id': request_id,
                'Authorization': 'Bearer PRIVATE_JWT', 'Cookie': 'PRIVATE_COOKIE',
            })
        deep.assert_not_called()
        disk.assert_not_called()
        self.assertNotIn('x-ulex-request-id', response.headers)
        text = output.getvalue()
        entries = [json.loads(line) for line in text.splitlines() if 'ulex_generation_invalid' in line]
        for value in ('PRIVATE_', MATERIAL, harness.data['script'], harness.data['questions'][0]['question'],
                      *harness.data['questions'][0]['options']):
            self.assertNotIn(value, text)
        return response, entries

    def assert_failure(self, harness, *, stage, reason, calls, verdict=None, index=None,
                       request_id=RAILWAY_REQUEST_ID, logged_railway_id=RAILWAY_REQUEST_ID):
        response, entries = self.generate(harness, request_id=request_id)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['detail']['code'], 'generation_invalid')
        entry, = entries
        self.assertEqual(UUID(entry.pop('request_id')).version, 4)
        self.assertEqual(entry, {'event': 'ulex_generation_invalid', 'railway_request_id': logged_railway_id,
                                 'action_id': ACTION, 'skill': 'listening', 'cefr': 'B2', 'stage': stage,
                                 'reason_code': reason, 'verifier_verdict': verdict, 'question_index': index,
                                 'provider_call_count': calls})
        self.assertEqual(len(harness.calls), calls)
        self.assertIsNone(harness.row)
        self.assertNotIn('persist_claimed_practice', harness.rpc_names)

    def test_generator_response_parsing(self):
        with V3Harness('B2', 'pilot') as harness:
            harness.generation_fault = 'invalid_json'
            self.assert_failure(harness, stage='JSON_PARSE', reason='JSON_INVALID', calls=1)

    def test_local_evidence_validator(self):
        with V3Harness('B2', 'pilot') as harness:
            def invalid_evidence(value):
                value['questions'][1]['evidence'] = 'PRIVATE_INVALID_EVIDENCE'
            harness.mutate_draft = invalid_evidence
            self.assert_failure(harness, stage='EVIDENCE', reason='EVIDENCE_NOT_IN_SCRIPT', calls=1, index=1)

    def test_verifier_rejection(self):
        with V3Harness('B2', 'pilot') as harness:
            harness.mutate_verdict = lambda value: value.update(verdict='UNSUPPORTED', cefr_suitable=False,
                failure_reasons=[{'reason_code': 'CEFR_TOO_EASY', 'question_index': 1},
                                 {'reason_code': 'PRIVATE_INJECTED_REASON', 'question_index': 0}])
            self.assert_failure(harness, stage='VERIFIER_VERDICT', reason='CEFR_TOO_EASY', calls=2,
                                verdict='UNSUPPORTED', index=1)

    def test_failure_before_provider_dispatch(self):
        with V3Harness('B2', 'pilot') as harness, \
             patch.object(listening_native, 'validate_pdf', side_effect=ValueError('PRIVATE_PDF')):
            self.assert_failure(harness, stage='PROVIDER_SETUP', reason='PROVIDER_SETUP_INVALID', calls=0,
                                request_id='PRIVATE_TOKEN student@example.invalid', logged_railway_id=None)

    def test_opt_in_is_independent_and_production_only(self):
        self.assertIs(Settings.model_fields['GENERATION_PRODUCTION_DIAGNOSTICS'].default, False)
        for enabled, environment in ((False, 'production'), (True, 'development')):
            with self.subTest(enabled=enabled, environment=environment), V3Harness('B2', 'pilot') as harness:
                harness.generation_fault = 'invalid_json'
                response, entries = self.generate(harness, enabled=enabled, environment=environment)
                self.assertEqual((response.status_code, len(harness.calls), entries), (422, 1, []))

    def test_only_generation_invalid_emits(self):
        with V3Harness('B2', 'pilot') as harness:
            response, entries = self.generate(harness, valid_request=False)
            self.assertEqual((response.status_code, len(harness.calls), entries), (422, 0, []))
            response, entries = self.generate(harness)
            self.assertEqual((response.status_code, len(harness.calls), entries), (200, 2, []))
