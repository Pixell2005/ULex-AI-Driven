"""Exact migration delta and adversarial comparison controls, no service calls."""
import hashlib,unittest
from speaking_native_preservation_support import ROOT,DELTA,before_native,digest_before_native,inventory_before_native,verify

class PreservationTests(unittest.TestCase):
    def test_exact_known_delta_and_every_unknown_edit_remains_visible(self):
        verify()
        for name,item in DELTA['changes'].items():
            raw=(ROOT/name).read_bytes()
            self.assertEqual(hashlib.sha256(before_native(name,raw)).hexdigest(),item['old'])
            for mutant in (raw+b'\n# UNKNOWN\n',raw.replace(b' ',b'  ',1),raw[:-1]):
                self.assertEqual(before_native(name,mutant),mutant)
                h=hashlib.sha256(mutant).hexdigest();self.assertEqual(digest_before_native(name,h),h)
            self.assertEqual(before_native('unrelated/file',raw),raw)

    def test_inventory_removes_only_exact_added_endpoint(self):
        for name,h in DELTA['added'].items():
            self.assertEqual(inventory_before_native({name:h}),{})
            self.assertEqual(inventory_before_native({name:'0'*64}),{name:'0'*64})

    def test_writing_and_other_skill_modules_are_outside_change_scope(self):
        for name in (*DELTA['changes'],*DELTA['added']):
            self.assertNotIn('/writing_',name)
            self.assertNotIn('/reading_',name)
            self.assertNotIn('/listening_',name)
        self.assertEqual(set(DELTA['added']),{'backend/app/services/speaking_pdf.py','backend/app/services/speaking_models.py'})
