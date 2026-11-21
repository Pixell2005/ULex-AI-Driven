import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch
import writing_task_validation_preservation_support as support

ROOT=Path(__file__).resolve().parents[2]


class PreservationTests(unittest.TestCase):
    def test_exact_delta_and_historical_b1_chain(self):
        support.verify(ROOT)
        from writing_saved_review_preservation_support import verify
        verify(ROOT)
        for name,pins in support.PINS.items():
            self.assertEqual(hashlib.sha256(support.before_m3(name,(ROOT/name).read_bytes())).hexdigest(),pins[0])

    def test_unknown_source_edits_never_normalized_or_accepted(self):
        read=Path.read_bytes
        for name in (*support.PINS,*support.ADDED):
            raw=read(ROOT/name)
            for changed in (raw+b'UNKNOWN',raw[:-1],raw.replace(b'\n',b'\r\n')):
                self.assertEqual(support.before_m3(name,changed),changed)
                with patch.object(Path,'read_bytes',lambda p:changed if p==ROOT/name else read(p)):
                    with self.assertRaises(AssertionError):support.verify(ROOT)
            self.assertEqual(support.before_m3('unrelated.ts',raw),raw)

    def test_inventory_is_exact_nonmutating_and_unknown_added_files_stay(self):
        values={n:p[1].upper() for n,p in support.PINS.items()};values.update(support.ADDED);original=dict(values)
        mapped=support.inventory_before_m3(values);self.assertEqual(values,original)
        for name,pins in support.PINS.items():self.assertEqual(mapped[name],pins[0].upper())
        for name in support.ADDED:self.assertNotIn(name,mapped)
        unknown={name:'0'*64 for name in support.ADDED}
        self.assertEqual(support.inventory_before_m3(unknown),unknown)

    def test_corrupt_archived_before_source_is_rejected(self):
        name=next(iter(support.PINS))
        with patch.dict(support.DELTA['changes'][name],before_zlib='eJwDAAAAAAE='):
            with self.assertRaises(AssertionError):support.previous_bytes(name)
