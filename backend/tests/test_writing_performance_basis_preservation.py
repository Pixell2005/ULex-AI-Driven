"""Exact-delta normalization, unchanged historical anchors, unknown-edit rejection."""
import ast
import copy
import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch
import writing_performance_basis_preservation_support as support

ROOT = Path(__file__).resolve().parents[2]


class PreservationTests(unittest.TestCase):
    def test_exact_endpoints_diff_and_comparison_chain(self):
        support.verify(ROOT)
        from writing_evidence_contract_preservation_support import before_evidence_contract, previous_bytes
        current = (ROOT/support.TARGET).read_bytes()
        self.assertEqual(hashlib.sha256(support.previous_bytes()).hexdigest(),support.OLD)
        self.assertEqual(before_evidence_contract(support.TARGET,current),previous_bytes())

    def test_unrecognized_source_and_paths_are_never_normalized(self):
        current = (ROOT/support.TARGET).read_bytes()
        for data in (current+b'\n# unknown edit',current[:-1],current.replace(b'MAX_CALLS = 2',b'MAX_CALLS = 3'),current.replace(b'\n',b'\r\n')):
            self.assertEqual(support.before_performance_basis(support.TARGET,data),data)
        self.assertEqual(support.before_performance_basis('unrelated.py',current),current)
        self.assertEqual(support.before_performance_basis(support.TARGET.replace('/','\\'),current),support.previous_bytes())

    def test_verify_rejects_unknown_bytes_and_manifest_corruption(self):
        target=ROOT/support.TARGET;current=target.read_bytes();original=Path.read_bytes
        with patch.object(Path,'read_bytes',lambda path:current+b'UNKNOWN' if path==target else original(path)):
            with self.assertRaises(AssertionError):support.verify(ROOT)
        with patch.dict(support.DELTA['changes'][support.TARGET],before_zlib='eJwDAAAAAAE='):
            with self.assertRaises(AssertionError):support.previous_bytes()

    def test_inventory_exact_digest_only_without_input_mutation(self):
        values={support.TARGET:support.NEW.upper(),'other':support.NEW};original=dict(values)
        self.assertEqual(support.inventory_before_performance_basis(values),{support.TARGET:support.OLD.upper(),'other':support.NEW})
        self.assertEqual(values,original)
        self.assertEqual(support.inventory_before_performance_basis({support.TARGET:'0'*64}),{support.TARGET:'0'*64})


if __name__=='__main__':unittest.main()
