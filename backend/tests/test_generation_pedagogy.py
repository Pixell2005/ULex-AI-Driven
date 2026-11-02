"""Prompt delivery and semantic-oracle control flow, not CEFR certification."""
import json
import copy
import unittest
from unittest.mock import patch
from test_reading_native_pdf import Harness
from test_listening_native_pdf import Harness as ListeningHarness
from app.core import generation_diagnostics as diagnostics
from app.services.generation_pedagogy import policy, LEVEL_DEMAND
from app.services.exercise_design import LEVELS
from fixtures.pedagogical_reading_examples import SOURCE, EXAMPLES, BEFORE


class PacketTests(unittest.TestCase):
    def test_c2_quality_contract_reaches_both_roles(self):
        with Harness('C2') as h:
            self.assertEqual(h.generate().status_code, 200)
            packets = [json.loads(p['input'][0]['content'][1]['text']) for p in h.calls]
            self.assertIn('pedagogy', packets[0])
            self.assertEqual(packets[0]['pedagogy'], packets[1]['pedagogy'])

    def test_easy_distractors_shallow_tasks_ambiguity_and_unsupported_implications_fail_closed(self):
        for flag in ('distractors_valid', 'cefr_suitable', 'unique_keys', 'visible_answerability', 'pdf_support'):
            with self.subTest(flag=flag), Harness('C2') as h:
                h.decision[flag] = False
                traces = []
                with patch.object(diagnostics, '_emit', side_effect=lambda d: traces.append(copy.deepcopy(d))):
                    self.assertEqual(h.generate().status_code, 422)
                self.assertIsNone(h.row)
                self.assertEqual(len(h.calls), 4)
                record = traces[-1]['reading_native']
                self.assertTrue(all(flag in a['verifier_failed_check_category'] for a in record['attempts']))
                self.assertFalse(record['persistence_reached'])

    def test_absolutes_short_text_and_accessible_wording_are_not_new_local_vetoes(self):
        with Harness('C2') as h:
            # The scope is what this passage describes, not a claim about every
            # plant in the world. This oracle tests no lexical veto, not C2 quality.
            h.data['questions'][0]['options'][0] = 'Only leaves are described as using sunlight to make food.'
            self.assertEqual(h.generate().status_code, 200)
            self.assertEqual(len(h.calls), 2)

    def test_long_technical_wording_does_not_override_negative_cefr_judgment(self):
        with Harness('C2') as h:
            h.data['objective'] = 'Comprehend photosynthesis and transpiration in chloroplast-dependent systems.'
            h.data['passage'] = (h.data['passage'] + ' ') * 4
            h.decision['cefr_suitable'] = False
            self.assertEqual(h.generate().status_code, 422)
            self.assertIsNone(h.row)
            self.assertEqual(len(h.calls), 4)

    def test_listening_quality_and_cefr_rejections_keep_existing_budget(self):
        for flag in ('distractors_distinct', 'no_ambiguity', 'cefr_suitable'):
            with self.subTest(flag=flag), ListeningHarness('C1') as h:
                h.decision[flag] = False
                self.assertEqual(h.generate().status_code, 422)
                self.assertIsNone(h.row)
                self.assertEqual(len(h.calls), 4)

    def test_policy_distinguishes_levels_without_changing_types_or_requiring_jargon(self):
        self.assertEqual(tuple(LEVEL_DEMAND), tuple(LEVELS))
        self.assertEqual(len(set(d for d, _ in LEVEL_DEMAND.values())), 6)
        for skill in ('reading', 'listening', 'speaking', 'writing'):
            for level in LEVELS:
                p = policy(skill, level)
                self.assertEqual((p['skill'], p['level']), (skill, level))
                self.assertEqual('option_design' in p, skill in ('reading', 'listening'))
                if skill in ('speaking', 'writing'):
                    self.assertNotIn('distractor', p['vocabulary_demand'])
                    self.assertIn('Elicit', p['vocabulary_demand'])
        with self.assertRaises(KeyError): policy('reading', 'C3')
        with self.assertRaises(KeyError): policy('unknown', 'B1')

    def test_authored_examples_are_well_formed_not_a_cefr_certification(self):
        for level, (kind, question, options, key, rationale) in EXAMPLES.items():
            with self.subTest(level=level):
                self.assertIn(kind, LEVELS[level][1])
                self.assertEqual(len(set(options)), 4)
                self.assertIn(key, range(4))
                self.assertTrue(question and rationale and SOURCE)
        self.assertNotEqual(EXAMPLES['C1'][1], BEFORE['C1'][0])
        self.assertNotEqual(EXAMPLES['C2'][1], BEFORE['C2'][0])
        options, key = EXAMPLES['C2'][2:4]
        self.assertLess(len(options[key]), max(map(len, options)))  # This example's key is not the longest option.


if __name__ == '__main__': unittest.main()
