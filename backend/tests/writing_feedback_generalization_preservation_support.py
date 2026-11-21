"""Approved exact prompt/UI delta; historical source is comparison data only."""
import base64,hashlib,json,zlib
from pathlib import Path
from writing_saved_review_preservation_support import before_binding, inventory_before_binding
from writing_feedback_safeguards_preservation_support import before_safeguards, inventory_before_safeguards, verify as verify_safeguards
DELTA=json.loads(Path(__file__).with_name('writing_feedback_generalization_preservation.json').read_text(encoding='utf-8'))
assert set(DELTA['changes'])=={'backend/app/services/writing_ai_first.py','frontend/src/components/WritingReviewAIFirst.tsx'}
assert not DELTA['added']
def before_general(name,data):
    data=before_binding(name,data)
    data=before_safeguards(name,data)
    row=DELTA['changes'].get(name.replace('\\','/'))
    if not row or hashlib.sha256(data).hexdigest()!=row['new']:return data
    old=zlib.decompress(base64.b64decode(row['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==row['old']
    return old
def inventory_before_general(values):
    values=inventory_before_binding(values)
    values=inventory_before_safeguards(values)
    result=dict(values)
    for name,digest in values.items():
        row=DELTA['changes'].get(name)
        if row and digest.lower()==row['new']:result[name]=row['old'].upper() if digest.isupper() else row['old']
    return result
def verify(root):
    verify_safeguards(root)
    for name,row in DELTA['changes'].items():assert hashlib.sha256(before_safeguards(name,(root/name).read_bytes())).hexdigest()==row['new'],name
