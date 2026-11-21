"""Normalize only the exact approved observational branch-diagnostic delta."""
import hashlib
import json
from speaking_repeat_test_support import without_speaking_repeat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = {'backend/app/services/grounding.py', 'backend/app/core/writing_evaluation_diagnostics.py'}


def without_writing_branch(name, data):
    data = without_speaking_repeat(name, data)
    name = name.replace('\\', '/')
    if name not in NAMES:
        return data
    approved = json.loads((ROOT / 'docs/writing-branch-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest() == approved[name], 'Unexpected Writing branch diagnostic change'
    original = (ROOT / 'docs' / ('writing-branch-before-' + Path(name).name + '.txt')).read_bytes()
    before = json.loads((ROOT / 'docs/writing-branch-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest() == before[name]
    return original
