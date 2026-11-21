"""Exact presentation delta, never executed as application implementation."""
import base64,hashlib,json,zlib
from pathlib import Path
from writing_evidence_contract_preservation_support import (
    before_evidence_contract, inventory_before_evidence_contract, verify as verify_evidence_contract)
from writing_correction_integrity_preservation_support import before_correction
DELTA=json.loads(Path(__file__).with_name('writing_feedback_safeguards_preservation.json').read_text())
assert set(DELTA['changes'])=={'frontend/src/components/WritingReviewAIFirst.tsx'}
assert not DELTA['added']
def before_safeguards(name,data):
    data=before_evidence_contract(name,data)
    row=DELTA['changes'].get(name.replace('\\','/'))
    if not row or hashlib.sha256(data).hexdigest()!=row['new']:return data
    old=zlib.decompress(base64.b64decode(row['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==row['old']
    return old
def inventory_before_safeguards(values):
    values=inventory_before_evidence_contract(values)
    result=dict(values)
    for name,digest in values.items():
        row=DELTA['changes'].get(name)
        if row and digest.lower()==row['new']:result[name]=row['old'].upper() if digest.isupper() else row['old']
    return result
def verify(root):
    verify_evidence_contract(root)
    for name,row in DELTA['changes'].items():assert hashlib.sha256(before_correction(name,(root/name).read_bytes())).hexdigest()==row['new'],name
