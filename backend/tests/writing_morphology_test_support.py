"""Only the exact approved correction-only morphology delta in historical scopes."""
import hashlib
import json
from writing_branch_test_support import without_writing_branch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = 'backend/app/services/grounding.py'


def without_writing_morphology(name, data):
    data = without_writing_branch(name, data)
    if name.replace('\\', '/') != NAME:
        return data
    approved = json.loads((ROOT / 'docs/writing-morphology-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest() == approved[NAME], 'Unexpected morphology change'
    original = (ROOT / 'docs/writing-morphology-before-grounding.py.txt').read_bytes()
    baseline = json.loads((ROOT / 'docs/writing-morphology-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest() == baseline[NAME]
    return original
