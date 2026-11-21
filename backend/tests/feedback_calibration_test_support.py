"""Exact bounded semantic-retry delta for historical preservation snapshots."""
import hashlib
import json
from feedback_faithful_test_support import without_feedback_faithful
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAMES={'backend/app/services/speaking_semantics.py','backend/app/services/speaking_feedback.py'}


def without_feedback_calibration(name,data):
    data=without_feedback_faithful(name,data)
    name=name.replace('\\','/')
    if name not in NAMES:return data
    approved=json.loads((ROOT/'docs/feedback-calibration-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[name], 'Unexpected feedback calibration change'
    original=(ROOT/'docs'/('feedback-calibration-before-'+Path(name).name+'.txt')).read_bytes()
    before=json.loads((ROOT/'docs/feedback-calibration-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==before[name]
    return original
