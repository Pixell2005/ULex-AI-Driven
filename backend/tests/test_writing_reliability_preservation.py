"""Exact-delta normalization, unchanged historical anchors, unknown-edit rejection."""
import ast
import copy
import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch
import writing_reliability_preservation_support as support

ROOT = Path(__file__).resolve().parents[2]


class PreservationTests(unittest.TestCase):
    def test_exact_endpoints_diff_and_comparison_chain(self):
        support.verify(ROOT)
        from writing_evidence_contract_preservation_support import before_evidence_contract, previous_bytes
        current = (ROOT/support.TARGET).read_bytes()
        self.assertEqual(hashlib.sha256(support.previous_bytes()).hexdigest(),support.OLD)
        self.assertEqual(before_evidence_contract(support.TARGET,current),previous_bytes())

    def test_unrecognized_source_and_paths_are_never_normalized(self):
        current = (ROOT/support.TARGET).read_bytes()
        for data in (current+b'\n# unknown edit',current[:-1],current.replace(b'MAX_CALLS = 2',b'MAX_CALLS = 3'),current.replace(b'\n',b'\r\n')):
            self.assertEqual(support.before_reliability(support.TARGET,data),data)
        self.assertEqual(support.before_reliability('unrelated.py',current),current)
        self.assertEqual(support.before_reliability(support.TARGET.replace('/','\\'),current),support.previous_bytes())

    def test_verify_rejects_unknown_bytes_and_manifest_corruption(self):
        target=ROOT/support.TARGET;current=target.read_bytes();original=Path.read_bytes
        with patch.object(Path,'read_bytes',lambda path:current+b'UNKNOWN' if path==target else original(path)):
            with self.assertRaises(AssertionError):support.verify(ROOT)
        with patch.dict(support.DELTA['changes'][support.TARGET],before_zlib='eJwDAAAAAAE='):
            with self.assertRaises(AssertionError):support.previous_bytes()

    def test_inventory_exact_digest_only_without_input_mutation(self):
        values={support.TARGET:support.NEW.upper(),'other':support.NEW};original=dict(values)
        self.assertEqual(support.inventory_before_reliability(values),{support.TARGET:support.OLD.upper(),'other':support.NEW})
        self.assertEqual(values,original)
        self.assertEqual(support.inventory_before_reliability({support.TARGET:'0'*64}),{support.TARGET:'0'*64})

    def test_academic_schema_prompt_and_predicates_unchanged(self):
        import writing_no_issue_preservation_support as latest
        latest.verify(ROOT)
        old=ast.parse(support.previous_bytes());new=ast.parse(latest.before_no_issue(support.TARGET,(ROOT/support.TARGET).read_bytes()))
        functions=lambda t:{n.name:n for n in t.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        before,after=functions(old),functions(new)
        for name in ('schema','resolve','performance_basis','contract','span_predicate','fields','valid_saved','saved_fields'):
            self.assertEqual(ast.dump(before[name]),ast.dump(after[name]),name)
        class RemovePredicate(ast.NodeTransformer):
            def visit_Call(self,node):
                node=self.generic_visit(node)
                if isinstance(node.func,ast.Name) and node.func.id=='require':
                    node.keywords=[k for k in node.keywords if k.arg!='predicate']
                return node
        self.assertEqual(ast.dump(before['validate']),ast.dump(RemovePredicate().visit(copy.deepcopy(after['validate']))))


if __name__=='__main__':unittest.main()
