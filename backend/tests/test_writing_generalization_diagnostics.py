"""Only fixed Writing verifier metadata; academic decisions remain unchanged."""
import ast,hashlib,inspect,unittest
from pathlib import Path
from unittest.mock import patch
from app.services import writing_pdf as native
from test_writing_native_pdf import supported,route,CANDIDATE


class DiagnosticTests(unittest.TestCase):
    def test_supported_reason_cannot_mask_observed_rejection(self):
        verdict=supported();verdict['student_answerable']=False
        response,trace,calls,writes,_=route(verdict=verdict)
        self.assertEqual((response.status_code,len(calls),len(writes)),(422,2,0))
        note=trace['writing_native_pdf']
        self.assertEqual(note['reason'],'VERIFIER_CHECKS_FAILED')
        self.assertEqual(note['reported_reason'],'SUPPORTED')
        self.assertEqual(note['reported_verdict'],'SUPPORTED')
        self.assertEqual(note['failed_checks'],['student_answerable'])
        self.assertEqual(note['failed_requirement_indexes'],[])

    def test_per_requirement_indexes_and_privacy_are_bounded(self):
        verdict=supported(4);verdict['requirements'][2]['student_answerable']=False
        response,trace,_,writes,_=route(candidate={**CANDIDATE,'requirements':[f'Describe plant point {i+1}.' for i in range(4)]},verdict=verdict)
        note=trace['writing_native_pdf']
        self.assertEqual((response.status_code,len(writes)),(422,0))
        self.assertEqual(note['failed_requirement_indexes'],[3]);self.assertEqual(note['failed_checks'],[])
        self.assertEqual(set(note),{'version','checkpoint','reason','reported_reason','reported_verdict','failed_checks','failed_requirement_indexes'})
        for value in note['failed_checks']:self.assertIn(value,native.VERIFIER_FLAGS)

    def test_sink_failure_does_not_change_rejection_or_acceptance(self):
        bad=supported();bad['context_complete']=False
        class Broken:
            @property
            def data(self):raise OSError('SYNTHETIC_PRIVATE_EXCEPTION')
        token=native.diag._current.set(Broken())
        try:
            with self.assertRaises(native.NativeInvalid):native.require_supported(bad,1)
            native.require_supported(supported(),1)
        finally:native.diag._current.reset(token)

    def test_exact_delta_unknown_edits_and_unchanged_decision_ast(self):
        import writing_generalization_preservation_support as support
        root=Path(__file__).resolve().parents[2];support.verify(root)
        data=(root/support.NAME).read_bytes()
        self.assertEqual(hashlib.sha256(support.before_generalization(support.NAME,data)).hexdigest(),support.OLD)
        self.assertEqual(support.before_generalization(support.NAME,data+b'\nUNKNOWN'),data+b'\nUNKNOWN')
        original=Path.read_bytes
        with patch.object(Path,'read_bytes',lambda p:data+b'\nUNKNOWN' if p==root/support.NAME else original(p)),self.assertRaises(AssertionError):support.verify(root)
        old=ast.parse(support.previous());new=ast.parse(data)
        def decisions(tree):
            fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='require_supported')
            return ([ast.dump(n.test) for n in fn.body if isinstance(n,ast.If)],
                    [ast.dump(n.exc) for n in ast.walk(fn) if isinstance(n,ast.Raise)])
        self.assertEqual(decisions(old),decisions(new))
