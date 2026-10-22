"""Exact generation-only delta for earlier historical preservation checks."""
import hashlib
import json
from feedback_verdict_diag_test_support import without_feedback_verdict_diag
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAMES={'backend/app/services/speaking_generation.py','backend/app/services/speaking_semantics.py'}


def without_speaking_repeat(name,data):
    data=without_feedback_verdict_diag(name,data)
    name=name.replace('\\','/')
    if name not in NAMES:return data
    approved=json.loads((ROOT/'docs/speaking-repeat-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[name], 'Unexpected repeat-generation change'
    original=(ROOT/'docs'/('speaking-repeat-before-'+Path(name).name+'.txt')).read_bytes()
    before=json.loads((ROOT/'docs/speaking-repeat-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==before[name]
    return original
