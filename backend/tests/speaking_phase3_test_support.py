"""Exact Phase 3 source delta for comparisons only, never runtime substitution."""
import base64
import hashlib
import json
from pathlib import Path
import zlib
from writing_saved_review_preservation_support import before_binding, inventory_before_binding, verify as verify_binding

ROOT=Path(__file__).resolve().parents[2]
DELTA=json.loads(Path(__file__).with_name('speaking_phase3_preservation.json').read_text())
assert set(DELTA['changes'])=={
    'backend/app/services/learning_review.py','backend/app/services/speaking_feedback.py',
    'backend/app/services/speaking_saved_review.py','backend/app/routes/evaluate.py',
    'frontend/src/components/SpeakingSavedResult.tsx'}
assert not DELTA['added']

def before_phase3(name,data):
    data=before_binding(name,data)
    item=DELTA['changes'].get(name.replace('\\','/'))
    if not item or hashlib.sha256(data).hexdigest()!=item['new']:return data
    old=zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==item['old']
    return old

def inventory_before_phase3(values):
    values=inventory_before_binding(values)
    result=dict(values)
    for name,digest in values.items():
        item=DELTA['changes'].get(name)
        if item and digest.lower()==item['new']:
            result[name]=item['old'].upper() if digest.isupper() else item['old']
    return result

def verify():
    verify_binding(ROOT)
    for name,item in DELTA['changes'].items():
        assert hashlib.sha256(before_binding(name,(ROOT/name).read_bytes())).hexdigest()==item['new'],name

def identity_before_phase3(value):
    """Only the exact verified new loaded-code identity maps to the old pin."""
    verify()
    from speaking_native_preservation_support import verify as verify_native
    verify_native()
    if value=={**DELTA['identity_after'],'source_signature':'9c39ffff7a5d42f87dd19fca'}:value=DELTA['identity_after']
    return DELTA['identity_before'] if value==DELTA['identity_after'] else value
