import hashlib,unittest
from pathlib import Path
from unittest.mock import patch
import writing_correction_integrity_preservation_support as support
ROOT=Path(__file__).resolve().parents[2]
class PreservationTests(unittest.TestCase):
 def test_two_exact_endpoints_diff_and_historical_chains(self):
  support.verify(ROOT)
  from writing_feedback_safeguards_preservation_support import verify
  verify(ROOT)
  for name,(old,new) in support.PINS.items():
   data=support.before_academic(name,(ROOT/name).read_bytes());self.assertEqual(hashlib.sha256(data).hexdigest(),new)
   self.assertEqual(hashlib.sha256(support.before_correction(name,data)).hexdigest(),old)
 def test_unknown_source_paths_and_line_endings_rejected(self):
  for name in support.PINS:
   data=(ROOT/name).read_bytes()
   for changed in (data+b'UNKNOWN',data[:-1],data.replace(b'\n',b'\r\n')):
    self.assertEqual(support.before_correction(name,changed),changed)
   self.assertEqual(support.before_correction('unrelated.py',data),data)
   self.assertEqual(support.before_correction(name.replace('/','\\'),data),support.previous_bytes(name))
 def test_integrity_check_rejects_unknown_bytes_and_old_payload_corruption(self):
  read=Path.read_bytes
  for name in support.PINS:
   target=ROOT/name
   with patch.object(Path,'read_bytes',lambda p:read(p)+b'UNKNOWN' if p==target else read(p)):
    with self.assertRaises(AssertionError):support.verify(ROOT)
   with patch.dict(support.DELTA['changes'][name],before_zlib='eJwDAAAAAAE='):
    with self.assertRaises(AssertionError):support.previous_bytes(name)
 def test_inventory_matches_exact_hashes_only_and_keeps_input(self):
  values={n:new.upper() for n,(old,new) in support.PINS.items()};original=dict(values)
  expected={n:old.upper() for n,(old,new) in support.PINS.items()}
  self.assertEqual(support.inventory_before_correction(values),expected);self.assertEqual(values,original)
  self.assertEqual(support.inventory_before_correction({'unknown':'0'*64}),{'unknown':'0'*64})
if __name__=='__main__':unittest.main()
