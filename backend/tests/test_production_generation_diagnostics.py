"""Exercise the production log boundary through the real generation route offline."""
from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch
from uuid import UUID

from app.core import generation_diagnostics as diagnostics
from app.core.config import Settings, settings
from app.services import listening_native
from speaking_native_test_support import Harness as SpeakingHarness, verdict as speaking_verdict
from test_listening_generation_v3 import V3Harness
from test_listening_native_pdf import ACTION, MATERIAL
from test_reading_native_pdf import Harness as ReadingHarness
from test_writing_native_pdf import route as writing_route, supported as writing_verdict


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

    def assert_failure(self, harness, *, stage, reason, calls, verdict=None, index=None, failed_checks=None,
                       request_id=RAILWAY_REQUEST_ID, logged_railway_id=RAILWAY_REQUEST_ID):
        response, entries = self.generate(harness, request_id=request_id)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['detail']['code'], 'generation_invalid')
        entry, = entries
        self.assertEqual(UUID(entry.pop('request_id')).version, 4)
        self.assertEqual(entry.pop('failed_checks', None), failed_checks)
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
                                verdict='UNSUPPORTED', index=1, failed_checks=['cefr_suitable'])

    def test_failure_before_provider_dispatch(self):
        with V3Harness('B2', 'pilot') as harness, \
             patch.object(listening_native, 'validate_pdf', side_effect=ValueError('PRIVATE_PDF')):
            self.assert_failure(harness, stage='PROVIDER_SETUP', reason='PROVIDER_SETUP_INVALID', calls=0,
                                request_id='PRIVATE_TOKEN student@example.invalid', logged_railway_id=None)

    def capture_failure(self, send):
        output = StringIO()
        with patch.multiple(settings, APP_ENV='production', GENERATION_DIAGNOSTICS=False,
                            GENERATION_PRODUCTION_DIAGNOSTICS=True, PANELIST_SAVED_ONLY_MODE=False), \
             redirect_stdout(output):
            response = send()
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['detail']['code'], 'generation_invalid')
        line, = output.getvalue().splitlines()
        entry = json.loads(line)
        self.assertEqual(entry['event'], 'ulex_generation_invalid')
        return entry, line

    def test_reading_verifier_exposes_failed_checks_and_first_question(self):
        with ReadingHarness('C1') as harness:
            harness.decision.update(verdict='UNSUPPORTED', cefr_suitable=False)
            harness.decision['questions'][1]['visible_answerable'] = False
            entry, line = self.capture_failure(harness.generate)
            self.assertEqual((entry['skill'], entry['cefr']), ('reading', 'C1'))
            self.assertEqual((entry['stage'], entry['reason_code'], entry['verifier_verdict']),
                             ('VERIFIER_VERDICT', 'CEFR_MISMATCH', 'UNSUPPORTED'))
            self.assertEqual(entry['failed_checks'], ['QUESTION_UNANSWERABLE', 'cefr_suitable'])
            self.assertEqual(entry['question_index'], 1)
            self.assertEqual((entry['provider_call_count'], len(harness.calls)), (2, 2))
            self.assertIsNone(harness.row)
            for private in (harness.data['passage'], harness.data['questions'][1]['question'],
                            *harness.data['questions'][1]['options']):
                self.assertNotIn(private, line)

    def test_level_diagnostics_identify_a_whole_set_without_repair(self):
        with ReadingHarness('C1') as harness:
            harness.decision.update(verdict='UNSUPPORTED', cefr_suitable=False, failure_report={
                'scope': 'SET', 'level_reason': 'CEFR_TOO_EASY', 'items': [], 'reserve_usable': False,
            })
            entry, _ = self.capture_failure(harness.generate)
            self.assertEqual((entry['stage'], entry['failure_scope'], entry['reason_code']),
                             ('VERIFIER_VERDICT', 'SET', 'CEFR_TOO_EASY'))
            self.assertEqual(entry['provider_call_count'], 2)

    def test_reading_parse_is_distinct_from_local_evidence(self):
        cases = (
            ('C1', 'bad_json', 'JSON_PARSE', 'JSON_INVALID'),
            ('B1', None, 'CANDIDATE_VALIDATION', 'EVIDENCE_NOT_IN_PASSAGE'),
            ('C1', None, 'CANDIDATE_VALIDATION', 'EVIDENCE_NOT_IN_PASSAGE'),
        )
        for level, wire_mode, stage, reason in cases:
            with self.subTest(level=level, reason=reason), ReadingHarness(level) as harness:
                harness.wire_mode = wire_mode
                harness.data['questions'][0]['evidence'] = 'PRIVATE_READING_EVIDENCE'
                entry, line = self.capture_failure(harness.generate)
                self.assertEqual((entry['stage'], entry['reason_code']), (stage, reason))
                self.assertEqual((entry['provider_call_count'], len(harness.calls)), (1, 1))
                self.assertIsNone(entry['question_index'])
                self.assertIsNone(harness.row)
                self.assertNotIn('PRIVATE_', line)

    def test_writing_parse_is_distinct_from_malformed_verifier_contract(self):
        malformed = {**writing_verdict(), 'cefr_suitable': 'PRIVATE_INVALID_FLAG'}
        for options, stage, reason, count in (
            ({'invalid': 1}, 'JSON_PARSE', 'JSON_INVALID', 1),
            ({'verdict': malformed}, 'VERIFIER_CONTRACT', 'VERIFIER_SCHEMA_INVALID', 2),
        ):
            with self.subTest(stage=stage):
                def send():
                    response, _, calls, saved, _ = writing_route(production=True, **options)
                    self.assertEqual((len(calls), saved), (count, []))
                    return response
                entry, line = self.capture_failure(send)
                self.assertEqual((entry['stage'], entry['reason_code']), (stage, reason))
                self.assertEqual(entry['provider_call_count'], count)
                self.assertIsNone(entry['failed_checks'])
                self.assertIsNone(entry['verifier_verdict'])
                self.assertNotIn('PRIVATE_', line)

    def test_speaking_verifier_exposes_failed_checks_and_requirements(self):
        with SpeakingHarness('B2') as harness:
            decision = speaking_verdict(len(harness.candidate['requirements']))
            decision.update(verdict='UNSUPPORTED', reason='CONTEXT_INCOMPLETE', context_complete=False)
            decision['requirements'][0]['student_answerable'] = False
            harness.verdicts = [decision, decision]
            entry, line = self.capture_failure(harness.generate)
            self.assertEqual((entry['stage'], entry['reason_code'], entry['verifier_verdict']),
                             ('VERIFIER_VERDICT', 'CONTEXT_INCOMPLETE', 'UNSUPPORTED'))
            self.assertEqual(entry['failed_checks'], ['context_complete'])
            self.assertEqual(entry['failed_requirement_indexes'], [1])
            self.assertIsNone(entry['question_index'])
            self.assertEqual((entry['provider_call_count'], len(harness.calls)), (4, 4))
            self.assertIsNone(harness.row)
            self.assertNotIn(harness.candidate['objective'], line)

    def test_speaking_rejected_task_is_distinct_from_malformed_verifier_contract(self):
        for stage, reason in (('CANDIDATE_VALIDATION', 'TASK_INVALID'),
                              ('VERIFIER_CONTRACT', 'VERIFIER_SCHEMA_INVALID')):
            with self.subTest(stage=stage), SpeakingHarness('B2') as harness:
                if stage == 'CANDIDATE_VALIDATION':
                    harness.generator_invalid = 2
                else:
                    harness.verdicts = [{'verdict': 'PRIVATE_INVALID_VERDICT'}]
                entry, line = self.capture_failure(harness.generate)
                self.assertEqual((entry['stage'], entry['reason_code']), (stage, reason))
                self.assertEqual((entry['provider_call_count'], len(harness.calls)), (2, 2))
                self.assertIsNone(harness.row)
                self.assertNotIn('PRIVATE_', line)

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
