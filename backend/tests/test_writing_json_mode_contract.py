"""Documented JSON-mode precondition checked on real SDK serialized requests.

The oracle is deliberately bounded: it enforces the documented JSON instruction
requirement, not an emulation or proof of all remote provider behavior.
All HTTP and persistence use the existing synthetic route harness.
"""
import json
import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch

import httpx
import test_writing_generation_transport as harness
from writing_grounding_test_support import is_verifier


class JSONModeContractTests(unittest.TestCase):
    def run_route(self, case='success', *, injected=None, remove_instruction=False):
        original = httpx.MockTransport
        observations = []

        def factory(handler):
            def guarded(request):
                body = json.loads(request.content)
                self.assertEqual(request.method, 'POST')
                self.assertEqual(request.url.path, '/v1/chat/completions')
                self.assertEqual(set(body), {'model', 'messages', 'response_format', 'max_completion_tokens', 'reasoning_effort', 'store'})
                self.assertEqual(body['max_completion_tokens'], 3000 if is_verifier(body) else 6000)
                self.assertEqual(body['reasoning_effort'],'low');self.assertNotIn('temperature',body)
                self.assertEqual(body['response_format'], {'type': 'json_object'})
                self.assertTrue(all(isinstance(m['content'], str) for m in body['messages']))
                if remove_instruction:
                    # Reproduce the precise pre-fix message, without executing
                    # a historical implementation in place of production.
                    body['messages'][0]['content'] = body['messages'][0]['content'].replace(
                        'one JSON object with ', '')
                if injected == 'unsupported_parameter':
                    body['unsupported_parameter'] = True
                if injected == 'invalid_schema':
                    body['response_format'] = {'type': 'json_schema', 'json_schema': {'strict': True, 'schema': {'type': 'array'}}}
                has_json = any('json' in m['content'].lower() for m in body['messages'])
                observations.append({'has_json': has_json, 'bytes': len(request.content)})
                if injected or not has_json:
                    # Synthetic rejection enforcing a known requirement; never
                    # represents the unrecorded historical provider error body.
                    return httpx.Response(403 if injected == 'forbidden' else 400,
                        json={'error': {'type': 'invalid_request_error', 'code': 'synthetic',
                                        'message': harness.MARKER}})
                return handler(request)
            return original(guarded)

        with patch.object(httpx, 'MockTransport', side_effect=factory):
            result = harness.TransportTests().route(case)
        return (*result, observations)

    def test_actual_wrapper_satisfies_documented_json_mode(self):
        response, trace, calls, persisted, observed = self.run_route()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(persisted), 1)
        self.assertEqual(calls, 2)
        self.assertTrue(observed[0]['has_json'])
        self.assertEqual(response.json()['writing_task']['version'], 1)
        self.assertEqual(trace['provider_call_count'], 2)

    def test_missing_json_instruction_reproduces_400_without_persistence(self):
        response, trace, _, persisted, observed = self.run_route(remove_instruction=True)
        self.assertFalse(observed[0]['has_json'])
        self.assertEqual(response.status_code, 502)
        self.assertEqual(persisted, [])
        self.assertEqual(trace['provider_call_count'], 1)
        self.assertEqual(trace['writing_provider_failures'][0]['http_status'], 400)

    def assert_failure(self, case, status, category, calls, *, injected=None):
        response, trace, _, persisted, observations = self.run_route(case, injected=injected)
        self.assertEqual(response.status_code, status)
        self.assertEqual(persisted, [])
        self.assertEqual(len(observations), calls)
        self.assertEqual(trace['writing_provider_failures'][-1]['category'], category)
        return trace

    def test_unsupported_parameter_rejection(self):
        self.assert_failure('success', 502, 'PROVIDER_HTTP', 1, injected='unsupported_parameter')

    def test_invalid_schema_rejection(self):
        self.assert_failure('success', 502, 'PROVIDER_HTTP', 1, injected='invalid_schema')

    def test_provider_400(self): self.assert_failure('provider_request', 502, 'PROVIDER_HTTP', 1)
    def test_provider_401(self): self.assert_failure('authentication', 502, 'AUTHENTICATION', 1)
    def test_provider_403(self): self.assert_failure('success', 502, 'AUTHENTICATION', 1, injected='forbidden')
    def test_rate_limit(self): self.assert_failure('rate_limit', 502, 'RATE_LIMIT', 1)
    def test_quota(self): self.assert_failure('quota', 502, 'INSUFFICIENT_QUOTA', 1)
    def test_timeout(self): self.assert_failure('timeout', 502, 'TIMEOUT', 1)
    def test_connection(self): self.assert_failure('connection', 502, 'CONNECTION', 1)
    def test_server(self): self.assert_failure('server', 502, 'PROVIDER_SERVER', 1)
    def test_sdk_response_validation(self): self.assert_failure('sdk_response_validation', 502, 'RESPONSE_INVALID', 0)
    def test_local_sdk_validation(self): self.assert_failure('local_sdk', 502, 'SDK_LOCAL', 0)
    def test_invalid_content_no_persistence(self): self.assert_failure('invalid', 422, 'RESPONSE_INVALID', 2)
    def test_invalid_envelope_no_persistence(self): self.assert_failure('invalid_envelope', 422, 'RESPONSE_INVALID', 2)

    def test_content_retry_retains_json_contract_and_budget(self):
        response, trace, calls, persisted, observed = self.run_route('repair')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, 3)
        self.assertEqual(len(persisted), 1)
        self.assertTrue(all(item['has_json'] for item in observed))
        self.assertEqual(trace['provider_call_count'], 3)

    def test_production_delta_is_only_explicit_json_instruction(self):
        from writing_v3_test_support import before_envelope
        raw = (Path(__file__).resolve().parents[1] / 'app/services/writing_task.py').read_bytes()
        # This assertion preserves the exact historical one-phrase repair;
        # the later diagnostic-only delta has its own current-source checks.
        raw = before_envelope('backend/app/services/writing_task.py', raw)
        self.assertEqual(raw.count(b'Return exactly one JSON object with objective:string'), 1)
        previous = raw.replace(b'Return exactly one JSON object with objective:string',
                               b'Return exactly objective:string')
        self.assertEqual(hashlib.sha256(previous).hexdigest(),
                         'fc03dbbca327eb13591d19c702098a5425a3e8871be11fce81a3f6b3d0b5cc72')


if __name__ == '__main__':
    unittest.main()
