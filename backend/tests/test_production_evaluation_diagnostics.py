"""Verify the opt-in Railway Evaluation summary through isolated real routes."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from types import SimpleNamespace
import json
import unittest
from unittest.mock import patch

from app.core import evaluation_diagnostics as diag
from app.core.config import Settings, settings
from app.services.writing_policy import word_count
from speaking_native_test_support import SESSION
from test_speaking_s3 import decision
from test_speaking_structured_routes import StructuredHarness
from test_writing_saved_review import SavedReviewTests


RAILWAY_ID = 'evaluation_test_id_001'


@contextmanager
def capture_production(*, enabled=True):
    output = StringIO()
    with patch.multiple(settings, APP_ENV='production', GENERATION_DIAGNOSTICS=True,
                        GENERATION_DEEP_DIAGNOSTICS=True, EVALUATION_PRODUCTION_DIAGNOSTICS=enabled), \
         patch.object(diag, '_emit') as local_file, redirect_stdout(output):
        yield output
    local_file.assert_not_called()


class ProductionSpeakingTests(unittest.TestCase):
    def test_failure_stage_and_authoritative_transcript_length(self):
        for mode, status, stage, reason, calls in (
            ('parse', 422, 'FEEDBACK_PARSE', 'FEEDBACK_CORRECTION_SPAN', 2),
            ('verifier', 422, 'FEEDBACK_VERIFY', 'FEEDBACK_VERIFIER_REJECTED', 4),
            ('write', 503, 'PERSISTENCE', 'evaluation_coordination_unavailable', 2),
        ):
            with self.subTest(mode=mode), StructuredHarness('C1') as h:
                h.stt_text += ' ' + 'Synthetic speech has additional words. ' * 30 + 'Last point.'
                self.assertEqual(h.generate().status_code, 200)
                self.assertEqual(h.stt().status_code, 200)
                transcript = h.row['writing_text']
                if mode == 'parse':
                    h.invalid = True
                elif mode == 'verifier':
                    h.rejected = [decision('feedback', 'corrections_real', 'INVALID_CORRECTION')] * 2
                else:
                    h.write_mode = 'fail'
                h.browser.headers.update({'X-Railway-Request-Id': RAILWAY_ID, 'Authorization': 'Bearer PRIVATE_JWT'})
                with capture_production() as output:
                    response = h.evaluate()
                self.assertEqual(response.status_code, status)
                line, = output.getvalue().splitlines()
                entry = json.loads(line)
                self.assertEqual(entry['event'], 'ulex_evaluation_failed')
                self.assertEqual((entry['session_id'], entry['railway_request_id'], entry['skill'], entry['cefr']),
                                 (SESSION, RAILWAY_ID, 'speaking', 'C1'))
                self.assertEqual((entry['http_status'], entry['stage'], entry['reason_code']), (status, stage, reason))
                self.assertEqual((entry['input_chars'], entry['input_words']), (len(transcript), word_count(transcript)))
                observed = h.snapshot()['calls']
                self.assertEqual(entry['provider_call_count'], calls)
                self.assertEqual(calls, observed['evaluation'] + observed['feedback_verifier'])
                self.assertEqual(entry['provider_finish_reason'], 'stop')
                if mode == 'verifier':
                    self.assertEqual(entry['verifier_reason_code'], 'INVALID_CORRECTION')
                    self.assertEqual(entry['failed_checks'], ['corrections_real'])
                else:
                    self.assertIsNone(entry['verifier_reason_code'])
                    self.assertIsNone(entry['failed_checks'])
                self.assertIsNone(h.row['score'])
                for private in ('PRIVATE_JWT', 'Synthetic speech', 'client-invented',
                                h.candidate['objective'], h.stt_text):
                    self.assertNotIn(private, line)

    def test_opt_in_default_and_success_does_not_emit(self):
        self.assertIs(Settings.model_fields['EVALUATION_PRODUCTION_DIAGNOSTICS'].default, False)
        for enabled, invalid in ((False, True), (True, False)):
            with self.subTest(enabled=enabled, invalid=invalid), StructuredHarness() as h:
                self.assertEqual(h.generate().status_code, 200)
                self.assertEqual(h.stt().status_code, 200)
                h.invalid = invalid
                with capture_production(enabled=enabled) as output:
                    response = h.evaluate()
                self.assertEqual(response.status_code, 422 if invalid else 200)
                self.assertEqual(output.getvalue(), '')


class ProductionWritingTests(SavedReviewTests):
    async def test_short_answer_logs_zero_dispatched_calls(self):
        sid, _ = self.make('railway-short', complete=False)
        answer = 'Too few words here.'
        with capture_production() as output:
            response = await self.post(sid, answer, headers={'X-Railway-Request-Id': 'PRIVATE_LOG_INJECTION'})
        self.assertEqual(response.status_code, 422)
        line, = output.getvalue().splitlines()
        entry = json.loads(line)
        self.assertEqual((entry['skill'], entry['http_status'], entry['stage'], entry['reason_code']),
                         ('writing', 422, 'EVALUATION_INPUT_VALIDATE', 'WRITING_ANSWER_TOO_SHORT'))
        self.assertEqual((entry['input_chars'], entry['input_words'], entry['provider_call_count']), (len(answer), 4, 0))
        self.assertIsNone(entry['railway_request_id'])
        self.assertNotIn(answer, line)
        self.assertNotIn('PRIVATE_', line)
        self.assertEqual((self.provider_calls, self.writes), (0, 0))

    async def test_bad_provider_output_logs_parsing_and_dispatched_calls(self):
        sid, _ = self.make('railway-parse', complete=False)
        answer = ('I review notes before class and compare examples with my classmates afterward. ' * 24).strip()
        malformed = SimpleNamespace(choices=[SimpleNamespace(
            finish_reason='stop', message=SimpleNamespace(content='PRIVATE_PROVIDER_TEXT'))])
        with patch('app.services.writing_models.complete', return_value=malformed) as complete, \
             capture_production() as output:
            response = await self.post(sid, answer)
        self.assertEqual(response.status_code, 422)
        line, = output.getvalue().splitlines()
        entry = json.loads(line)
        self.assertEqual((entry['skill'], entry['stage'], entry['reason_code']),
                         ('writing', 'WRITING_FEEDBACK_PARSE', 'WRITING_PROVIDER_JSON_INVALID'))
        self.assertEqual((entry['provider_call_count'], complete.await_count, self.writes), (2, 2, 0))
        self.assertEqual((entry['input_chars'], entry['input_words']), (len(answer), word_count(answer)))
        self.assertEqual(entry['provider_finish_reason'], 'stop')
        self.assertNotIn('PRIVATE_PROVIDER_TEXT', line)
        self.assertNotIn(answer, line)
