"""Frozen real-shaped failure with synthetic source; no private captures."""
import unittest
from app.services import speaking_generation as generation
from unittest.mock import patch
from test_speaking_repeat import FIRST, NEGATIVE, THIN
from test_speaking_s3 import decision
import test_speaking_s5_diagnostics as fixtures

UNITS=[('Anna studies English every morning with friends. '+('Useful practice helps learning. '*7)).rstrip() for _ in range(7)]
LONG=' '.join(UNITS)
MATERIAL='Speaking Practice\n'+THIN+'\n\nReading\n'+LONG
WIDE=FIRST|{'task_mode':'CONTEXT_EXPLANATION','context_requirement':'CONTEXT_GROUNDED',
    'context_evidence_ids':['E1','E3','E5','E7'],'question':'Explain how the student practices learning each day.'}


class ReproductionTests(unittest.IsolatedAsyncioTestCase):
    async def test_preplanning_failure_shape(self):
        # An exact task-start module is used after implementation, so this
        # remains an honest pre-fix reproduction, not a weakened final test.
        from types import ModuleType
        from architecture_repair_test_support import ROOT, before_architecture
        name='backend/app/services/speaking_generation.py'
        old=ModuleType('pre_window_generation')
        exec(compile(before_architecture(name,(ROOT/name).read_bytes()),'<task-start-speaking>','exec'),old.__dict__)
        with patch.object(fixtures,'generation',old):
            outcome,trace,calls=await fixtures.DiagnosticTests().run_case([FIRST,NEGATIVE,WIDE],material=MATERIAL)
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(calls.await_count,3)
        self.assertEqual(trace.data['attempts'][1]['speaking']['rejection_category'],'CONTEXT_TOO_LONG')


if __name__=='__main__':unittest.main()
