"""Exact observational feedback-verdict delta for older preservation snapshots."""
import hashlib
import json
from feedback_calibration_test_support import without_feedback_calibration
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAMES={'backend/app/services/speaking_semantics.py','backend/app/core/evaluation_diagnostics.py'}


def without_feedback_verdict_diag(name,data):
    data=without_feedback_calibration(name,data)
    name=name.replace('\\','/')
    if name not in NAMES:return data
    approved=json.loads((ROOT/'docs/feedback-verdict-diag-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[name], 'Unexpected feedback verdict diagnostic change'
    original=(ROOT/'docs'/('feedback-verdict-diag-before-'+Path(name).name+'.txt')).read_bytes()
    before=json.loads((ROOT/'docs/feedback-verdict-diag-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==before[name]
    return original
