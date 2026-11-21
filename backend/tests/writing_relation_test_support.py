"""Normalize only the exact approved Writing relation prompt delta for older audits."""
import hashlib
import json
from writing_morphology_test_support import without_writing_morphology
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVICE = 'backend/app/services/openai_service.py'


def without_writing_relation(name, data):
    data = without_writing_morphology(name, data)
    if name.replace('\\', '/') != SERVICE:
        return data
    approved = json.loads((ROOT / 'docs/writing-relation-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest() == approved[SERVICE], 'Unexpected Writing relation change'
    original = (ROOT / 'docs/writing-relation-before-openai_service.py.txt').read_bytes()
    baseline = json.loads((ROOT / 'docs/writing-relation-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest() == baseline[SERVICE]
    return original
