"""All223 checkpoint pins and mutation controls, isolated V1 scope."""
import unittest
import reading_v1_preservation_support as preservation
class ReadingV1PreservationTests(unittest.TestCase):
    def test_all_checkpoint_pins_and_negative_mutations(self):
        preservation.assert_checkpoint_preserved(self)
