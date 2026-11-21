import hashlib,unittest
from pathlib import Path
from unittest.mock import patch
import writing_academic_feedback_preservation_support as support
ROOT=Path(__file__).resolve().parents[2]
class PreservationTests(unittest.TestCase):
 def test_exact_delta_and_historical_chain(self):
  support.verify(ROOT)
  from writing_feedback_safeguards_preservation_support import verify
  verify(ROOT)
  current=(ROOT/support.TARGET).read_bytes()
  self.assertEqual(hashlib.sha256(support.before_academic(support.TARGET,current)).hexdigest(),support.OLD)
 def test_unknown_bytes_paths_and_line_endings_never_normalize(self):
  data=(ROOT/support.TARGET).read_bytes()
  for changed in (data+b'UNKNOWN',data[:-1],data.replace(b'\n',b'\r\n')):
   self.assertEqual(support.before_academic(support.TARGET,changed),changed)
  self.assertEqual(support.before_academic('unrelated.py',data),data)
  self.assertEqual(support.before_academic(support.TARGET.replace('/','\\'),data),support.previous_bytes())
 def test_corruption_fails_closed(self):
  read=Path.read_bytes;target=ROOT/support.TARGET
  with patch.object(Path,'read_bytes',lambda p:read(p)+b'UNKNOWN' if p==target else read(p)):
   with self.assertRaises(AssertionError):support.verify(ROOT)
  with patch.dict(support.DELTA['changes'][support.TARGET],before_zlib='eJwDAAAAAAE='):
   with self.assertRaises(AssertionError):support.previous_bytes()
 def test_inventory_exact_case_preserving_pure_mapping(self):
  data={support.TARGET:support.NEW.upper(),'unknown':'0'*64};before=dict(data)
  self.assertEqual(support.inventory_before_academic(data),{support.TARGET:support.OLD.upper(),'unknown':'0'*64})
  self.assertEqual(data,before)
if __name__=='__main__':unittest.main()
