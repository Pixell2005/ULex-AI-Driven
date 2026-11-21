"""Approved comparison adapter must recognize exact bytes, never unknown edits."""
import hashlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import writing_evidence_contract_preservation_support as support

ROOT = Path(__file__).resolve().parents[2]
FAILURES = (
    'test_writing_ai_first.PreservationTests.test_exact_delta_pins_and_unknown_edits_fail_closed',
    'test_writing_ai_first_policy.PreservationTests.test_policy_delta_is_exact_and_unknown_changes_are_not_normalized',
    'test_writing_feedback_generalization.MatrixTests.test_preservation_only_recognizes_the_exact_approved_delta',
    'test_writing_feedback_experience.FeedbackContractTests.test_only_exact_reviewed_delta_is_normalized_for_historical_comparisons',
    'test_writing_v3.PreservationTests.test_exact_current_production_and_unchanged_other_skill_functions',
)


class ApprovedDeltaTests(unittest.TestCase):
    def test_both_endpoints_diff_and_historical_anchor_are_exact(self):
        support.verify(ROOT)
        current = (ROOT / support.TARGET).read_bytes()
        previous = support.previous_bytes()
        self.assertEqual(hashlib.sha256(previous).hexdigest(), support.OLD)
        self.assertEqual(support.before_evidence_contract(support.TARGET, current), previous)
        manifest = json.loads((ROOT / 'backend/tests/writing_feedback_generalization_preservation.json').read_text())
        self.assertEqual(manifest['changes'][support.TARGET]['new'], support.OLD)
        self.assertEqual(support.before_evidence_contract(support.TARGET, previous), previous)

    def test_unrelated_paths_and_unknown_bytes_are_not_normalized(self):
        current = (ROOT / support.TARGET).read_bytes()
        changed = (current + b'\n# unapproved edit\n', current[:-1],
                   current.replace(b'MAX_CALLS = 2', b'MAX_CALLS = 3'), current.replace(b'\n', b'\r\n'))
        for data in changed:
            with self.subTest(mutated_bytes=len(data)):
                self.assertNotEqual(hashlib.sha256(data).hexdigest(), support.NEW)
                self.assertEqual(support.before_evidence_contract(support.TARGET, data), data)
        self.assertEqual(support.before_evidence_contract('unrelated.py', current), current)
        self.assertEqual(support.before_evidence_contract(support.TARGET.replace('/', '\\'), current), support.previous_bytes())

    def test_inventory_only_maps_exact_known_digest_and_preserves_case_and_input(self):
        values = {support.TARGET: support.NEW.upper(), 'unrelated.py': support.NEW}
        original = dict(values)
        converted = support.inventory_before_evidence_contract(values)
        self.assertEqual(values, original)
        self.assertEqual(converted[support.TARGET], support.OLD.upper())
        self.assertEqual(converted['unrelated.py'], support.NEW)
        for digest in (support.NEW, support.OLD, '0' * 64):
            result = support.inventory_before_evidence_contract({support.TARGET: digest})
            self.assertEqual(result[support.TARGET], support.OLD if digest == support.NEW else digest)

    def test_direct_verify_rejects_all_unknown_source_edits(self):
        target = ROOT / support.TARGET
        current = target.read_bytes()
        original_read = Path.read_bytes
        for data in (current + b'UNAPPROVED', current[:-1], current.replace(b'MAX_CALLS = 2', b'MAX_CALLS = 3')):
            def read(path):return data if path.resolve() == target.resolve() else original_read(path)
            with patch.object(Path, 'read_bytes', read), self.assertRaises(AssertionError):
                support.verify(ROOT)

    def test_tampered_static_manifest_bytes_do_not_restore_unverified_source(self):
        row = support.DELTA['changes'][support.TARGET]
        with patch.dict(row, before_zlib='eJwDAAAAAAE='):
            with self.assertRaises(AssertionError):support.previous_bytes()

    def test_original_five_assertions_still_fail_for_an_unknown_production_edit(self):
        target = ROOT / support.TARGET
        changed = target.read_bytes() + b'\n# UNAPPROVED_SOURCE_EDIT\n'
        original_read = Path.read_bytes
        def read(path):return changed if path.resolve() == target.resolve() else original_read(path)
        # Virtual read-only mutation: actual source, assertions, helpers and
        # manifests stay unchanged. Nested failures are the expected oracle.
        with patch.object(Path, 'read_bytes', read):
            for name in FAILURES:
                with self.subTest(preservation_assertion=name):
                    suite = unittest.defaultTestLoader.loadTestsFromName(name)
                    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
                    self.assertEqual(result.testsRun, 1)
                    self.assertEqual(len(result.failures), 1)
                    self.assertFalse(result.errors)

    def test_existing_comparison_chain_never_converts_unknown_edits(self):
        from writing_feedback_safeguards_preservation_support import before_safeguards
        from writing_feedback_generalization_preservation_support import before_general
        from writing_feedback_experience_test_support import before_feedback
        from writing_ai_first_policy_test_support import before_policy
        from writing_ai_first_test_support import before_ai_first
        current = (ROOT / support.TARGET).read_bytes()
        changed = current + b'\n# UNKNOWN_DELTA\n'
        for compare in (before_safeguards, before_general, before_feedback, before_policy, before_ai_first):
            with self.subTest(comparison=compare.__name__):
                self.assertEqual(compare(support.TARGET, changed), changed)
                self.assertEqual(compare('unrelated.py', current), current)


if __name__ == '__main__':unittest.main()
