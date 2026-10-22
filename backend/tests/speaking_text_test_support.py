"""Approved text-contract delta for earlier hash/AST preservation checks."""
import hashlib
import json
from writing_diag_test_support import without_writing_diag
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAMES={'backend/app/services/learning_review.py','backend/app/services/speaking_feedback.py','backend/app/core/evaluation_diagnostics.py'}


def without_speaking_text(name,data):
    data=without_writing_diag(name,data)
    name=name.replace('\\','/')
    if name not in NAMES:return data
    approved=json.loads((ROOT/'docs/speaking-text-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[name], 'Unexpected Speaking text change'
    original=(ROOT/'docs'/('speaking-text-before-'+Path(name).name+'.txt')).read_bytes()
    baseline=json.loads((ROOT/'docs/speaking-text-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==baseline[name]
    return original
