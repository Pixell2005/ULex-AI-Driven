"""Speaking HTTP and RPC protocol tests using a synthetic provider."""
import unittest
from unittest.mock import patch

from app.core.config import settings
from speaking_native_test_support import Harness


class SpeakingScopeTests(unittest.TestCase):
    def test_flag_off_and_missing_rpc_do_not_fall_back_to_legacy(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled), Harness() as fixture:
                with (patch.object(settings, 'GENERATION_SINGLE_FLIGHT_ENABLED', enabled),
                      patch('app.services.generation_singleflight.generation_rpc', return_value=None) as scope,
                      patch('app.routes.ai.generation_rpc') as legacy):
                    response = fixture.generate()
                self.assertEqual(response.status_code, 503, response.text)
                self.assertEqual(response.json()['detail']['code'], 'generation_coordination_unavailable')
                self.assertEqual(scope.call_count, int(enabled))
                if enabled:
                    self.assertEqual(scope.call_args.args[0], 'coordinate_speaking_generation')
                    self.assertEqual(scope.call_args.args[1]['p_operation'], 'claim')
                legacy.assert_not_called()
                self.assertEqual((fixture.source_downloads, len(fixture.calls), fixture.generated), (0, 0, 0))

    def test_unconfirmed_reservation_never_dispatches_and_finishes_uncertain(self):
        with Harness() as fixture:
            def rpc(name, params):
                if params['p_operation'] == 'reserve':
                    return {'version': 1, 'status': 'SCOPE_RECOVERY_REQUIRED'}
                return fixture.scoped_rpc(name, params)

            with patch('app.services.generation_singleflight.generation_rpc', side_effect=rpc) as scope:
                response = fixture.generate()
            self.assertEqual(response.status_code, 409, response.text)
            self.assertEqual(response.json()['detail']['code'], 'speaking_generation_recovery_required')
            self.assertEqual((len(fixture.calls), fixture.generated), (0, 0))
            self.assertEqual([c.args[1]['p_operation'] for c in scope.call_args_list], ['claim', 'reserve', 'finish'])
            self.assertEqual(scope.call_args.args[1]['p_outcome'], 'uncertain')

    def test_stale_persistence_is_not_mistaken_for_a_committed_result(self):
        with Harness() as fixture:
            def rpc(name, params):
                if params['p_operation'] == 'persist':
                    return {'version': 1, 'status': 'LOST'}
                return fixture.scoped_rpc(name, params)

            with patch('app.services.generation_singleflight.generation_rpc', side_effect=rpc) as scope:
                response = fixture.generate()
            self.assertEqual(response.status_code, 503, response.text)
            self.assertEqual((len(fixture.calls), fixture.generated), (2, 0))
            self.assertEqual(scope.call_args.args[1]['p_operation'], 'finish')
            self.assertEqual(scope.call_args.args[1]['p_outcome'], 'uncertain')
