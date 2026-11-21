"""Exact approved prompt/UI wording delta. Unknown edits never normalize."""
import base64,difflib,hashlib,json,zlib
from pathlib import Path
from writing_academic_feedback_preservation_support import before_academic, inventory_before_academic, verify as verify_academic
PINS = {'backend/app/services/writing_ai_first.py': ('ef2227a0ef89ba99d9ec0974913649e14a989b230a9e9e4fa5da55dccbac8ee6', '2cbcde225c44249aaa4ca3898ea4c365e49a60919fae615dd3e9ebf7c94c035a'), 'frontend/src/components/WritingReviewAIFirst.tsx': ('f34b196bf0d74614be56dad3081aa150de436cfbc64d27449a151b8aa95264fa', '1387383a24192d2fecb86be3f3df0c17c76166f23bb39e611bd939df35504311')}
DIFF = '9279ff73a136177e1e7a590ad174045b1fab988fb5a3fe997bf8c7fd9c4c7b6a'
DELTA=json.loads(Path(__file__).with_name('writing_correction_integrity_preservation.json').read_text())
assert set(DELTA)=={'changes','added','approved_diff_sha256'} and not DELTA['added']
assert set(DELTA['changes'])==set(PINS) and DELTA['approved_diff_sha256']==DIFF
for name,row in DELTA['changes'].items():
 assert set(row)=={'old','new','before_zlib'} and (row['old'],row['new'])==PINS[name]
def previous_bytes(name):
 row=DELTA['changes'][name];data=zlib.decompress(base64.b64decode(row['before_zlib']))
 assert hashlib.sha256(data).hexdigest()==PINS[name][0]
 return data
def before_correction(name,data):
 data=before_academic(name,data)
 name=name.replace('\\','/');row=DELTA['changes'].get(name)
 if row is None or hashlib.sha256(data).hexdigest()!=PINS[name][1]:return data
 return previous_bytes(name)
def inventory_before_correction(values):
 values=inventory_before_academic(values)
 result=dict(values)
 for name,digest in values.items():
  row=DELTA['changes'].get(name.replace('\\','/'))
  if row and digest.lower()==row['new']:result[name]=row['old'].upper() if digest.isupper() else row['old']
 return result
def verify(root):
 verify_academic(root)
 diff=''
 for name in sorted(PINS):
  current=before_academic(name,(root/name).read_bytes());assert hashlib.sha256(current).hexdigest()==PINS[name][1],name
  diff+=''.join(difflib.unified_diff(previous_bytes(name).decode().splitlines(keepends=True),current.decode().splitlines(keepends=True),fromfile='approved-pre-correction-integrity/'+name,tofile='approved-post-correction-integrity/'+name))
 assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
