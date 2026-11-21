"""Synthetic offline script limits and safe Hybrid repair guidance."""
import json
import unittest
from unittest.mock import patch

import httpx

from app.services import listening_hybrid as hybrid
from app.services.listening_spoken import ScriptInvalid, script_shape
from test_listening_hybrid import HybridHarness
from test_listening_native_pdf import SCRIPT


def padded(text, length):
    # Synthetic boundary fixture only: preserve all words and punctuation.
    return text.replace(' ', ' ' * (length - len(text) + 1), 1)


class ScriptHeadroomTests(unittest.TestCase):
    def test_prompt_has_soft_headroom_without_lowering_cefr_or_schema_limit(self):
        self.assertIn('1800-2400', hybrid.SCRIPT_PROMPT)
        self.assertIn('shorter', hybrid.SCRIPT_PROMPT)
        self.assertIn('requested CEFR', hybrid.SCRIPT_PROMPT)
        self.assertEqual(hybrid.SCRIPT_SCHEMA['properties']['script']['maxLength'], 3000)
        self.assertEqual(hybrid.SCRIPT_SCHEMA['properties']['script']['minLength'], 1)

    def test_complete_boundary_scripts_are_preserved_and_over_limit_rejected(self):
        for length in (len(SCRIPT), 2400, 2999, 3000):
            script = padded(SCRIPT, length)
            with self.subTest(length=length):
                self.assertEqual(hybrid.FrozenScript.create('Understand the source.', script).script, script)
        with self.assertRaises(ValueError):
            hybrid.FrozenScript.create('Understand the source.', padded(SCRIPT, 3001))

    def test_unterminated_boundary_is_rejected_without_repairing_text(self):
        for length in (2400, 2999, 3000):
            script = padded(SCRIPT + ' The interpretation depends on', length)
            with self.subTest(length=length), self.assertRaises(ScriptInvalid) as caught:
                hybrid.FrozenScript.create('Understand the source.', script)
            self.assertEqual(caught.exception.script_parser_reason, 'TRAILING_UNTERMINATED_TEXT')
            self.assertTrue(script.endswith('depends on'))

    def test_safe_repair_packet_includes_specific_subreason_and_shape(self):
        script = padded(SCRIPT + ' The interpretation depends on', 3000)
        error = ScriptInvalid('SCRIPT_INCOMPLETE_SENTENCE', parser_reason='TRAILING_UNTERMINATED_TEXT')
        self.assertEqual(hybrid._rejected(error, script=script), {
            'code': 'SCRIPT_INVALID', 'script_validation_reason': 'SCRIPT_INCOMPLETE_SENTENCE',
            'script_parser_reason': 'TRAILING_UNTERMINATED_TEXT',
            'script_length_bucket': 'AT_LIMIT_3000', 'script_ending_category': 'WORD_OR_NUMBER'})

    def test_unknown_error_details_and_private_text_never_enter_feedback(self):
        error = ValueError('PRIVATE_SYNTHETIC_RESPONSE')
        error.script_reason = 'PRIVATE_SYNTHETIC_REASON'
        error.script_parser_reason = 'PRIVATE_SYNTHETIC_PARSER'
        feedback = hybrid._rejected(error, script=SCRIPT)
        self.assertNotIn('PRIVATE', json.dumps(feedback))
        self.assertNotIn(SCRIPT, json.dumps(feedback))
        self.assertEqual(hybrid._rejected(error), {'code': 'UNKNOWN_VALIDATION'})

    def test_script_retry_receives_metadata_all_levels_and_keeps_four_call_budget(self):
        for level in hybrid.native.LEVELS:
            with self.subTest(level=level), HybridHarness(level) as h:
                h.script_failures = 1
                self.assertEqual(h.generate().status_code, 200)
                self.assertEqual(len(h.calls), 4)
                packet = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])
                feedback = packet['previous_rejection']
                self.assertEqual(feedback['script_parser_reason'], 'TRAILING_UNTERMINATED_TEXT')
                self.assertEqual(feedback['script_validation_reason'], 'SCRIPT_INCOMPLETE_SENTENCE')
                length, ending = script_shape(SCRIPT + ' The result depends on')
                self.assertEqual(feedback['script_length_bucket'], length)
                self.assertEqual(feedback['script_ending_category'], ending)
                self.assertEqual(packet['level'], level)
                self.assertEqual(h.options[0]['max_retries'], 0)
                self.assertEqual([p['max_output_tokens'] for p in h.calls], [2000, 2000, 5000, 3000])

    def test_repeated_incomplete_scripts_stop_before_questions_and_verifier(self):
        with HybridHarness('C2') as h:
            h.data['script'] = padded(SCRIPT + ' The interpretation depends on', 3000)
            self.assertEqual(h.generate().status_code, 422)
            self.assertEqual(len(h.calls), 2)
            self.assertTrue(all(p['text']['format']['name'].endswith('script_v1') for p in h.calls))
            self.assertIsNone(h.row)

    def test_exact_limit_failure_is_explained_then_fresh_complete_script_is_frozen(self):
        with HybridHarness('C2') as h:
            original = h.respond
            def respond(request):
                response = original(request)
                if len(h.calls) == 1:
                    envelope = response.json()
                    value = json.loads(envelope['output'][0]['content'][0]['text'])
                    value['script'] = padded(SCRIPT + ' The interpretation depends on', 3000)
                    envelope['output'][0]['content'][0]['text'] = json.dumps(value)
                    return httpx.Response(200, json=envelope)
                return response
            with patch.object(h, 'respond', side_effect=respond):
                self.assertEqual(h.generate().status_code, 200)
            self.assertEqual(len(h.calls), 4)
            repair = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['previous_rejection']
            self.assertEqual(repair['script_length_bucket'], 'AT_LIMIT_3000')
            self.assertEqual(repair['script_ending_category'], 'WORD_OR_NUMBER')
            final = json.loads(h.calls[-1]['input'][0]['content'][-1]['text'])['candidate']
            self.assertEqual(final['script'], SCRIPT)
            self.assertEqual(hybrid.native.decode(h.rows[0]['reading_passage'])['script'], SCRIPT)
