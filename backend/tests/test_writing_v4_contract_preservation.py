"""Negative controls for exact static delta; runtime always imports current app."""
import ast
import base64
import hashlib
import inspect
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch
import writing_v4_contract_repair_test_support as support

ROOT = Path(__file__).resolve().parents[2]


class ExactDeltaTests(unittest.TestCase):
    def test_actual_current_files_match_reviewed_hashes(self):
        support.verify_current_contract_repair(ROOT)

    def test_only_exact_reviewed_bytes_can_be_normalized(self):
        for name, item in support.DELTA.items():
            with self.subTest(name=name):
                current = (ROOT / name).read_bytes()
                old = support.before_contract_repair(name, current)
                self.assertEqual(hashlib.sha256(old).hexdigest(), item['old'])
                self.assertEqual(old, zlib.decompress(base64.b64decode(item['before_zlib'])))
                self.assertEqual(support.before_contract_repair(name, old), old)
                changed = current + b'\n# unapproved edit\n'
                self.assertEqual(support.before_contract_repair(name, changed), changed)
                self.assertEqual(support.before_contract_repair('unrelated.py', current), current)

    def test_raw_pin_rejects_modified_and_missing_files(self):
        original = Path.read_bytes
        for name in support.DELTA:
            target = ROOT / name
            def changed(path):
                return original(path) + b'\n# unapproved\n' if path == target else original(path)
            with self.subTest(name=name), patch.object(Path, 'read_bytes', changed), self.assertRaises(AssertionError):
                support.verify_current_contract_repair(ROOT)
        with patch.object(Path, 'read_bytes', side_effect=FileNotFoundError), self.assertRaises(FileNotFoundError):
            support.verify_current_contract_repair(ROOT)

    def test_inventory_does_not_drop_files_or_normalize_unknown_hashes(self):
        values = {n: item['new'] for n, item in support.DELTA.items()}
        values['unrelated.py'] = 'f' * 64
        expected = {n: item['old'] for n, item in support.DELTA.items()}
        expected['unrelated.py'] = 'f' * 64
        self.assertEqual(support.inventory_before_contract_repair(values), expected)
        unknown = {n: '0' * 64 for n in support.DELTA}
        self.assertEqual(support.inventory_before_contract_repair(unknown), unknown)
        upper = {n: item['new'].upper() for n, item in support.DELTA.items()}
        self.assertEqual(support.inventory_before_contract_repair(upper), {n: item['old'].upper() for n, item in support.DELTA.items()})

    def test_old_bytes_are_only_data_not_an_active_implementation(self):
        tree = ast.parse(inspect.getsource(support))
        forbidden = {'exec', 'eval', 'compile', '__import__'}
        self.assertFalse(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in forbidden for n in ast.walk(tree)))
        from app.services import writing_v4
        self.assertEqual(Path(writing_v4.__file__).resolve(), (ROOT / 'backend/app/services/writing_v4.py').resolve())
        support.verify_current_contract_repair(ROOT)

    def test_current_raw_inventory_pins_the_repair_without_mutating_old_manifests(self):
        from writing_v3_test_support import EVIDENCE
        from writing_gpt55_preservation_support import PINS
        from writing_answerability_preservation_support import PINS as VISIBLE_PINS
        for name, item in support.DELTA.items():
            actual = EVIDENCE['added'].get(name) or EVIDENCE['changes'].get(name, {}).get('new')
            historical=support.INTERNAL.get(name, support.TYPED.get(name, support.SIMPLIFICATION.get(name, support.DIAGNOSTICS.get(name, item))))['new']
            self.assertEqual(actual,VISIBLE_PINS[name][1] if name in VISIBLE_PINS else PINS[name][1] if name in PINS else historical)


class DerivedDeltaTests(unittest.TestCase):
    def test_new_layer_has_exact_bytes_and_rejects_unknown_edits(self):
        for name, item in support.SIMPLIFICATION.items():
            current = support._before_typed(name, (ROOT / name).read_bytes())
            self.assertEqual(hashlib.sha256(current).hexdigest(), item['new'])
            old = support._before_simplification(name, current)
            self.assertEqual(hashlib.sha256(old).hexdigest(), item['old'])
            changed = current + b'\n# unapproved\n'
            self.assertEqual(support._before_simplification(name, changed), changed)

    def test_saved_validation_scoring_and_provider_budget_functions_unchanged(self):
        from app.services import writing_v4 as v4
        name = 'backend/app/services/writing_v4.py'
        current = support._before_typed(name, (ROOT / name).read_bytes())
        before = ast.parse(support._before_simplification(name, current))
        after = ast.parse(current)
        functions = ('render', 'valid_saved', 'fields', 'saved_fields', 'total', 'band', 'validate_span', 'evaluate', 'observe_failure')
        for function in functions:
            left = next(n for n in before.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == function)
            right = next(n for n in after.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == function)
            self.assertEqual(ast.dump(left), ast.dump(right), function)


class TypedDeltaTests(unittest.TestCase):
    def test_typed_exact_pins_and_unknown_mutation_controls(self):
        support.verify_current_contract_repair(ROOT)
        for name, item in support.TYPED.items():
            current = support._before_internal(name, (ROOT / name).read_bytes())
            self.assertEqual(hashlib.sha256(current).hexdigest(), item['new'])
            self.assertEqual(hashlib.sha256(support._before_typed(name, current)).hexdigest(), item['old'])
            changed = current + b'\n# unapproved\n'
            self.assertEqual(support._before_typed(name, changed), changed)
        for name, digest in support.TYPED_ADDED.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest)
            with self.assertRaises(AssertionError):support.inventory_before_contract_repair({name:'0'*64})

    def test_academic_v4_functions_are_unchanged(self):
        name = 'backend/app/services/writing_v4.py'
        current = (ROOT / name).read_bytes()
        before = ast.parse(support._before_typed(name,current));after = ast.parse(current)
        for function in ('render','valid_saved','fields','saved_fields','total','band','validate_span','resolve','derived_reason','observe_failure'):
            left = next(n for n in before.body if isinstance(n,ast.FunctionDef) and n.name==function)
            right = next(n for n in after.body if isinstance(n,ast.FunctionDef) and n.name==function)
            self.assertEqual(ast.dump(left),ast.dump(right),function)


class InternalTransportDeltaTests(unittest.TestCase):
    def test_exact_current_delta_and_unknown_edits_fail_closed(self):
        from writing_gpt55_preservation_support import before_gpt55
        support.verify_current_contract_repair(ROOT)
        for name, item in support.INTERNAL.items():
            current=before_gpt55(name,(ROOT/name).read_bytes())
            self.assertEqual(hashlib.sha256(current).hexdigest(),item['new'])
            self.assertEqual(hashlib.sha256(support._before_internal(name,current)).hexdigest(),item['old'])
            changed=current+b'\n# unknown\n'
            self.assertEqual(support._before_internal(name,changed),changed)
        for name, digest in support.INTERNAL_ADDED.items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest)
            with self.assertRaises(AssertionError):support.inventory_before_contract_repair({name:'0'*64})

    def test_academic_and_durable_functions_remain_ast_identical(self):
        name='backend/app/services/writing_v4.py';raw=(ROOT/name).read_bytes()
        old=ast.parse(support._before_internal(name,raw));new=ast.parse(raw)
        for function in ('resolve','derived_reason','render','valid_saved','fields','saved_fields','total','band','validate_span','observe_failure'):
            a=next(n for n in old.body if isinstance(n,ast.FunctionDef) and n.name==function)
            b=next(n for n in new.body if isinstance(n,ast.FunctionDef) and n.name==function)
            self.assertEqual(ast.dump(a),ast.dump(b),function)
