"""Exact Writing contract delta for earlier diagnostic/preservation audits."""
import hashlib
import json
from writing_relation_test_support import without_writing_relation
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SERVICE='backend/app/services/openai_service.py'


def without_writing_contract(name,data):
    data=without_writing_relation(name,data)
    if name.replace('\\','/')!=SERVICE:return data
    approved=json.loads((ROOT/'docs/writing-contract-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[SERVICE], 'Unexpected Writing contract change'
    original=(ROOT/'docs/writing-contract-before-openai_service.py.txt').read_bytes()
    baseline=json.loads((ROOT/'docs/writing-contract-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==baseline[SERVICE]
    return original
