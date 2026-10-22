"""Synthetic reproductions of live failure boundaries; no private captures."""
import json
import unittest

from app.services import listening_semantics as semantic
from app.services.listening_source import listening_generation_messages
from app.services.grounding import related_correction, CorrectionRelationInvalid
import test_listening_semantics as fixture


class LiveBoundaryTests(unittest.TestCase):
    def test_unknown_passage_ids_remain_rejected(self):
        data = fixture.candidates()
        for row in data['questions']:
            row['evidence']['passage_id'] = 'P999999'
        self.assertEqual(semantic.prepare(data, fixture.SCRIPT, 'B1', 'standard'), [])

    def test_single_source_reference_preserves_exact_provenance(self):
        pool = semantic.prepare(fixture.candidates(), fixture.SCRIPT, 'B1', 'standard')
        self.assertEqual(len(pool), 5)
        for candidate in pool:
            evidence = candidate.question.evidence
            self.assertEqual(evidence['source_quote'], evidence['passage_quote'])
            self.assertIn(evidence['source_quote'], fixture.SCRIPT)

    def test_top_up_uses_same_single_source_contract(self):
        for attempt, kinds in [(1, None), (2, ['main_idea'])]:
            messages = listening_generation_messages(fixture.SCRIPT, 'B1', [], [], attempt, kinds)
            payload = json.loads(messages[1]['content'])
            self.assertEqual(payload['evidence_contract']['candidate_evidence_required'], ['source_id'])
            self.assertNotIn('"passage_id":', messages[0]['content'])

    def test_unlisted_agreement_edit_exposes_writing_limit(self):
        # A plausible edit from the synthetic test's grammar pattern, NOT a
        # recovered provider correction or proof of which real row failed.
        with self.assertRaises(CorrectionRelationInvalid) as error:
            related_correction('The lesson start early.', 'The lesson starts early.',
                               'The lesson starts early.', 'Use starts with lesson.',
                               writing_auxiliary=True)
        self.assertEqual(error.exception.category, 'WRITING_CORRECTION_CONTENT_MISMATCH')


if __name__ == '__main__':
    unittest.main()
