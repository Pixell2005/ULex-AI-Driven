"""Offline end-to-end diagnostic propagation for all four score failures."""
import unittest
import test_speaking_feedback_contract as contract
import test_speaking_score_contract as scores


class RuntimeCategoryTests(unittest.TestCase):
    def check_case(self, location, expected):
        fixture = contract.RouteTests()
        fixture.setUp()
        try:
            data = scores.example()
            if location == 'overall': data['score'] = 75.0
            elif location == 'criterion': data['criteria_reviews'][0]['score'] = '75'
            elif location == 'breakdown': data['score_breakdown']['content'] = None
            else: data['criteria_reviews'][0]['score'] = 74
            response, calls = fixture.run_case([data, data])
            self.assertEqual(response.status_code, 422)
            self.assertEqual(calls.await_count, 2)
            fixture.persist.assert_not_called()
            trace = fixture.fixture.traces[-1]
            self.assertEqual(trace['category'], expected)
            self.assertFalse(trace['persistence_reached'])
            self.assertEqual(len(trace['attempts']), 2)
            for attempt in trace['attempts']:
                self.assertEqual(attempt['category'], expected)
                self.assertEqual(attempt['stage'], 'FEEDBACK_PARSE')
                self.assertFalse(attempt['feedback_parsed'])
                self.assertFalse(attempt['verifier_started'])
        finally:
            fixture.doCleanups()

    def test_overall(self): self.check_case('overall', 'FEEDBACK_OVERALL_SCORE_INVALID')
    def test_criterion(self): self.check_case('criterion', 'FEEDBACK_CRITERION_SCORE_INVALID')
    def test_breakdown(self): self.check_case('breakdown', 'FEEDBACK_BREAKDOWN_SCORE_INVALID')
    def test_mismatch(self): self.check_case('mismatch', 'FEEDBACK_CRITERION_SCORE_MISMATCH')
