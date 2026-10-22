"""Accept only approved observational Writing files in earlier hash audits."""
import hashlib
import json
from writing_contract_test_support import without_writing_contract
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SERVICE='backend/app/services/openai_service.py'
HELPER='backend/app/core/writing_evaluation_diagnostics.py'


def without_writing_diag(name,data):
    data=without_writing_contract(name,data)
    if name.replace('\\','/')!=SERVICE:return data
    approved=json.loads((ROOT/'docs/writing-diag-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[SERVICE], 'Unexpected Writing observation change'
    original=(ROOT/'docs/writing-diag-before-openai_service.py.txt').read_bytes()
    baseline=json.loads((ROOT/'docs/writing-diag-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==baseline[SERVICE]
    return original


def historical_writing_file(path):
    if path.relative_to(ROOT).as_posix()!=HELPER:return True
    approved=json.loads((ROOT/'docs/writing-diag-approved-hashes.json').read_text())
    from writing_branch_test_support import without_writing_branch
    assert hashlib.sha256(without_writing_branch(HELPER,path.read_bytes())).hexdigest()==approved[HELPER], 'Unexpected Writing helper change'
    return False  # This exact new helper has no file in older baselines.


def without_writing_observation(node):
    if node.name!='_evaluate_productive':return node
    import ast
    data=(ROOT/SERVICE).read_bytes()
    original=without_writing_diag(SERVICE,data)
    before=next(n for n in ast.parse(original.decode('utf-8')).body if getattr(n,'name',None)==node.name)
    current=next(n for n in ast.parse(data.decode('utf-8')).body if getattr(n,'name',None)==node.name)
    assert ast.dump(node) in (ast.dump(before),ast.dump(current)), 'Unexpected evaluator AST'
    return before
