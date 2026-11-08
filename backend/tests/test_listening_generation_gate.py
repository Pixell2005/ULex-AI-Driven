"""Opt-in server gate; all exercises, providers and persistence are synthetic."""
import copy
import unittest
from unittest.mock import patch

from app.core.config import Settings, settings
from test_listening_hybrid import HybridHarness
from test_listening_native_pdf import ACTION, MATERIAL, OTHER
from test_listening_script_evidence import history


class ListeningGenerationGateTests(unittest.TestCase):
    def test_gate_defaults_off(self):
        with patch.dict('os.environ', {'LISTENING_NEW_GENERATION_DISABLED': 'false'}):
            self.assertFalse(Settings(_env_file=None).LISTENING_NEW_GENERATION_DISABLED)
        self.assertIs(Settings.model_fields['LISTENING_NEW_GENERATION_DISABLED'].default, False)

    def test_joint_and_hybrid_stop_before_claim_rpc_pdf_and_provider(self):
        for hybrid in (False, True):
            for singleflight in (False, True):
                with self.subTest(hybrid=hybrid, singleflight=singleflight), HybridHarness('B1', hybrid) as h, \
                     patch.object(settings, 'LISTENING_NEW_GENERATION_DISABLED', True), \
                     patch.object(settings, 'GENERATION_SINGLE_FLIGHT_ENABLED', singleflight), \
                     patch('app.services.generation_singleflight.guard') as claim, \
                     patch('app.routes.ai.generation_rpc') as rpc, \
                     patch('app.routes.ai.load_recent_context') as history_load:
                    for _ in range(2):
                        result = h.generate()
                        self.assertEqual(result.status_code, 503)
                        self.assertEqual(result.json()['detail']['code'], 'generation_unavailable')
                    nonowner = h.browser.post('/api/ai/exercise', headers={'x-synthetic-owner': OTHER},
                                               json={'material_id': MATERIAL, 'action_id': ACTION,
                                                     'skill': 'listening', 'level': 'B1'})
                    self.assertEqual(nonowner.status_code, 403)
                    claim.assert_not_called()
                    rpc.assert_not_called()
                    history_load.assert_not_called()
                    self.assertEqual((h.downloads, h.calls, h.options, h.writes), (0, [], [], 0))
                    self.assertIsNone(h.row)

    def test_existing_session_audio_evaluation_and_history_continue_without_regeneration(self):
        for hybrid in (False, True):
            with self.subTest(hybrid=hybrid), HybridHarness('B1', hybrid) as h, \
                 patch.object(settings, 'LISTENING_NEW_GENERATION_DISABLED', False), \
                 patch.object(settings, 'GENERATION_SINGLE_FLIGHT_ENABLED', False):
                self.assertEqual(h.generate().status_code, 200)
                original = copy.deepcopy(h.rows)
                saved_action = copy.deepcopy(h.action)
                with patch.object(settings, 'LISTENING_NEW_GENERATION_DISABLED', True), \
                     patch('app.routes.ai.generation_rpc') as rpc:
                    self.assertEqual(h.generate().status_code, 503)
                    self.assertEqual(h.prepare(OTHER).status_code, 403)
                    self.assertEqual(h.prepare().status_code, 200)
                    self.assertEqual(h.evaluate(owner=OTHER).status_code, 403)
                    result = h.evaluate()
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(result.json()['score'], 100)
                    self.assertEqual(history(h).json(), result.json())
                    self.assertEqual(history(h, OTHER).status_code, 403)
                    self.assertEqual(h.evaluate().json(), result.json())
                    rpc.assert_not_called()
                self.assertEqual(h.rows, original)
                self.assertEqual(h.action, saved_action)
                self.assertEqual(len(h.calls), 3 if hybrid else 2)
                self.assertEqual(h.writes, 2)  # The existing audio receipt and evaluation only.
                h.audio.assert_awaited_once()

    def test_gate_enabled_does_not_block_other_skills(self):
        from test_cefr_native_generation_matrix import MatrixTests

        with patch.object(settings, 'LISTENING_NEW_GENERATION_DISABLED', True), \
             patch.object(settings, 'GENERATION_SINGLE_FLIGHT_ENABLED', False):
            for skill in ('reading', 'speaking', 'writing'):
                with self.subTest(skill=skill):
                    MatrixTests().run_combination('B1', skill, 'pilot', 'valid')
