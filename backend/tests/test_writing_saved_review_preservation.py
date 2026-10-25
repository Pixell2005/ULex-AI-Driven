import hashlib,unittest
from pathlib import Path
from unittest.mock import patch
import writing_saved_review_preservation_support as support
ROOT=Path(__file__).resolve().parents[2]
class PreservationTests(unittest.TestCase):
 def test_exact_changes_added_helper_and_historical_chain(self):
  support.verify(ROOT)
  from writing_feedback_experience_test_support import verify
  verify(ROOT)
  for name in support.PINS:
   self.assertEqual(hashlib.sha256(support.before_binding(name,(ROOT/name).read_bytes())).hexdigest(),support.PINS[name][0])
 def test_unknown_source_path_bytes_and_line_endings_not_normalized(self):
  for name in support.PINS:
   raw=(ROOT/name).read_bytes()
   for changed in (raw+b'UNKNOWN',raw[:-1],raw.replace(b'\n',b'\r\n')):
    self.assertEqual(support.before_binding(name,changed),changed)
   self.assertEqual(support.before_binding('unrelated.py',raw),raw)
 def test_unknown_edits_and_corrupt_old_source_fail_verification(self):
  read=Path.read_bytes
  for name in (*support.PINS,*support.ADDED):
   with patch.object(Path,'read_bytes',lambda p:read(p)+b'UNKNOWN' if p==ROOT/name else read(p)):
    with self.assertRaises(AssertionError):support.verify(ROOT)
  name=next(iter(support.PINS))
  with patch.dict(support.DELTA['changes'][name],before_zlib='eJwDAAAAAAE='):
   with self.assertRaises(AssertionError):support.previous_bytes(name)
 def test_inventory_only_exact_added_source_is_removed(self):
  values={n:p[1].upper() for n,p in support.PINS.items()};values.update(support.ADDED);original=dict(values)
  mapped=support.inventory_before_binding(values)
  self.assertEqual(values,original)
  for name,pins in support.PINS.items():self.assertEqual(mapped[name],pins[0].upper())
  for name in support.ADDED:self.assertNotIn(name,mapped)
  unknown={name:'0'*64 for name in support.ADDED};self.assertEqual(support.inventory_before_binding(unknown),unknown)
if __name__=='__main__':unittest.main()
