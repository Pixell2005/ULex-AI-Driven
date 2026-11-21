"""Exact field-role policy delta for older historical preservation checks."""
from feedback_invented_test_support import without_feedback_invented
import hashlib
import json
import copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAMES={'backend/app/services/speaking_semantics.py','backend/app/services/speaking_feedback.py'}


def without_feedback_faithful(name,data):
    name=name.replace('\\','/')
    data=without_feedback_invented(name,data)
    if name not in NAMES:return data
    approved=json.loads((ROOT/'docs/feedback-faithful-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[name], 'Unexpected feedback field-role change'
    original=(ROOT/'docs'/('feedback-faithful-before-'+Path(name).name+'.txt')).read_bytes()
    before=json.loads((ROOT/'docs/feedback-faithful-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==before[name]
    return original


def without_field_role_policy(request):
    """Older prompt snapshots may omit only this exact authorized policy suffix."""
    from app.services.speaking_semantics import FEEDBACK_FIELD_ROLE_CONTRACT
    from four_skill_test_support import before_four_skill_prompt
    result=before_four_skill_prompt(request)
    suffix=' '+FEEDBACK_FIELD_ROLE_CONTRACT
    if result['messages'][0]['content'].endswith(suffix):
        result['messages'][0]['content']=result['messages'][0]['content'][:-len(suffix)]
    return result
