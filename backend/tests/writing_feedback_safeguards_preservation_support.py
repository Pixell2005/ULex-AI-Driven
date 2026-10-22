"""Exact presentation delta, never executed as application implementation."""
import base64,hashlib,json,zlib
from pathlib import Path
DELTA=json.loads(Path(__file__).with_name('writing_feedback_safeguards_preservation.json').read_text())
assert set(DELTA['changes'])=={'frontend/src/components/WritingReviewAIFirst.tsx'}
assert not DELTA['added']
def before_safeguards(name,data):
    row=DELTA['changes'].get(name.replace('\\','/'))
    if not row or hashlib.sha256(data).hexdigest()!=row['new']:return data
    old=zlib.decompress(base64.b64decode(row['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==row['old']
    return old
def inventory_before_safeguards(values):
    result=dict(values)
    for name,digest in values.items():
        row=DELTA['changes'].get(name)
        if row and digest.lower()==row['new']:result[name]=row['old'].upper() if digest.isupper() else row['old']
    return result
def verify(root):
    for name,row in DELTA['changes'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==row['new'],name
