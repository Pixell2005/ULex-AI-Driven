import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch
import writing_api_consistency_preservation_support as support

ROOT=Path(__file__).resolve().parents[2]


class ClientPreservationTests(unittest.TestCase):
    def test_exact_delta_and_existing_h1_m3_b1_chain(self):
        support.verify(ROOT)
        from writing_saved_review_preservation_support import verify
        verify(ROOT)
        self.assertEqual(hashlib.sha256(support.before_c123(support.NAME,(ROOT/support.NAME).read_bytes())).hexdigest(),support.OLD)

    def test_unknown_edits_paths_line_endings_are_not_normalized(self):
        read=Path.read_bytes;raw=read(ROOT/support.NAME)
        for changed in (raw+b'UNKNOWN',raw[:-1],raw.replace(b'\r\n',b'\n')):
            self.assertEqual(support.before_c123(support.NAME,changed),changed)
            with patch.object(Path,'read_bytes',lambda p:changed if p==ROOT/support.NAME else read(p)):
                with self.assertRaises(AssertionError):support.verify(ROOT)
        self.assertEqual(support.before_c123('unrelated.tsx',raw),raw)
        values={support.NAME:support.NEW,'other':'0'*64};copy=dict(values)
        self.assertEqual(support.inventory_before_c123(values),{support.NAME:support.OLD,'other':'0'*64});self.assertEqual(copy,values)
        unknown={support.NAME:'0'*64};self.assertEqual(support.inventory_before_c123(unknown),unknown)

    def test_corrupt_historical_preimage_is_rejected(self):
        with patch.dict(support.DELTA['changes'][support.NAME],before_zlib='eJwDAAAAAAE='):
            with self.assertRaises(AssertionError):support.previous_bytes()
