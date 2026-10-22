"""Exact approved presentation/prompt delta for comparisons, never runtime code."""
import base64
import hashlib
import json
import zlib
from pathlib import Path
from writing_feedback_generalization_preservation_support import before_general, inventory_before_general, verify as verify_general
DELTA=json.loads(Path(__file__).with_name('writing_feedback_experience_preservation.json').read_text())
assert set(DELTA['changes'])=={'backend/app/services/writing_ai_first.py',
    'frontend/src/components/WritingReviewAIFirst.tsx','frontend/src/components/ResultExperience.tsx',
    'frontend/src/pages/student/PracticeDetail.tsx'}
assert not DELTA['added']

def before_feedback(name,data):
    data=before_general(name,data)
    item=DELTA['changes'].get(name.replace('\\','/'))
    if not item or hashlib.sha256(data).hexdigest()!=item['new']:return data
    old=zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==item['old']
    return old

def inventory_before_feedback(values):
    values=inventory_before_general(values)
    result=dict(values)
    for name,digest in values.items():
        item=DELTA['changes'].get(name)
        if item and digest.lower()==item['new']:
            result[name]=item['old'].upper() if digest.isupper() else item['old']
    return result

def verify(root):
    verify_general(root)
    for name,item in DELTA['changes'].items():
        assert hashlib.sha256(before_general(name,(root/name).read_bytes())).hexdigest()==item['new'],name
