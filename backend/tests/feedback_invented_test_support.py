"""Exact authorized invented-error delta for historical preservation snapshots."""
from tts_reuse_test_support import without_tts_reuse
import copy
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAME='backend/app/services/speaking_feedback.py'


def without_feedback_invented(name,data):
    data=without_tts_reuse(name,data)
    if name.replace('\\','/')!=NAME:return data
    approved=json.loads((ROOT/'docs/feedback-invented-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[NAME], 'Unexpected invented-error source change'
    original=(ROOT/'docs/feedback-invented-before-speaking_feedback.py.txt').read_bytes()
    baseline=json.loads((ROOT/'docs/feedback-invented-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==baseline[NAME]
    return original


def without_invented_prompt(request):
    """Compare every request field except the exact approved evaluator policy suffix."""
    from app.services.speaking_feedback import ERROR_EVIDENCE_CONTRACT
    without_feedback_invented(NAME,(ROOT/NAME).read_bytes())
    result=copy.deepcopy(request)
    suffix=' '+ERROR_EVIDENCE_CONTRACT
    if result['messages'][0]['content'].endswith(suffix):
        result['messages'][0]['content']=result['messages'][0]['content'][:-len(suffix)]
    return result
