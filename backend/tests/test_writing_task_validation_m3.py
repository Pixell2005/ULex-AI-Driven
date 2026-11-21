import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch
from app.services.writing_task import validate_public
from writing_task_casefold_generation import generated_source, TARGET
from writing_task_validation_cases import cases

ROOT=Path(__file__).resolve().parents[2]


class M3Tests(unittest.TestCase):
    def test_mapping_reproduces_authoritative_backend_for_every_codepoint(self):
        self.assertEqual(TARGET.read_bytes(),generated_source())
        mapping=json.loads(re.search(r'writingCasefoldMapping:.*?Object.freeze\((\{.*\})\);',TARGET.read_text()).group(1))
        self.assertEqual(len(mapping),1530)
        for n in range(0x110000):
            self.assertEqual(mapping.get(str(n),chr(n)),chr(n).casefold(),f'U+{n:04X}')

    def test_unicode_upgrade_fails_before_writes(self):
        original=TARGET.read_bytes()
        with patch('writing_task_casefold_generation.unicodedata.unidata_version','16.0.0'):
            with self.assertRaisesRegex(ValueError,'upgrade requires review'):generated_source()
        self.assertEqual(TARGET.read_bytes(),original)

    def test_shared_matrix_expected_decisions_come_from_production_backend(self):
        fixture=json.loads((ROOT/'frontend/tests/writing-task-validation-fixtures.json').read_text())
        self.assertEqual([{k:r[k] for k in ('name','task')} for r in fixture],cases())
        for row in fixture:
            with self.subTest(case=row['name']):
                try:validate_public(row['task']);accepted=True
                except (ValueError,TypeError,KeyError,AttributeError):accepted=False
                self.assertEqual(accepted,row['accepted'])


if __name__=='__main__':unittest.main()
