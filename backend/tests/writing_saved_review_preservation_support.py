"""Exact approved Writing binding delta only; unknown source edits never normalize."""
import base64,difflib,hashlib,json,zlib
from pathlib import Path
from writing_task_validation_preservation_support import before_m3, inventory_before_m3, verify as verify_m3
PINS={'backend/app/routes/evaluate.py': ('8919386ec7f05a68e5df708b625cb0d3ff1463423d24c33208fbbaa5c8b169e1', '564327d84dc8b00665d603a5b1b90ee8b645f0031e93cdb18c8fa90bf2f10d61'), 'frontend/src/pages/student/PracticeDetail.tsx': ('d01acb74b0ae7470dcf03f3750eb78e6f1d250b2ad7ed31d647f77ab91cfa178', '175dba54ebd2f279a3961bb2e1a1631ddf394f62fd21687a9af6a0337bd8b255')}
ADDED={'backend/app/services/writing_saved_review.py': '1ff4d1d289cb59ba682c3ca92aac5649dcff9a860df4896a6ceb2ba3292e5697'}
DIFF='830253b65fc2b37464b5efb7c6fda787abadb913b75d8cf7e3bb9de1a5ee2461'
DELTA=json.loads(Path(__file__).with_name('writing_saved_review_preservation.json').read_text())
assert set(DELTA)=={'changes','added','approved_diff_sha256'} and DELTA['added']==ADDED and DELTA['approved_diff_sha256']==DIFF
assert set(DELTA['changes'])==set(PINS)
for name,row in DELTA['changes'].items():
 assert set(row)=={'old','new','before_zlib'} and (row['old'],row['new'])==PINS[name]
def previous_bytes(name):
 data=zlib.decompress(base64.b64decode(DELTA['changes'][name]['before_zlib']))
 assert hashlib.sha256(data).hexdigest()==PINS[name][0]
 return data
def before_binding(name,data):
 data=before_m3(name,data)
 name=name.replace('\\','/')
 if name not in PINS or hashlib.sha256(data).hexdigest()!=PINS[name][1]:return data
 return previous_bytes(name)
def inventory_before_binding(values):
 values=inventory_before_m3(values)
 result=dict(values)
 for name,digest in values.items():
  key=name.replace('\\','/')
  if key in PINS and digest.lower()==PINS[key][1]:result[name]=PINS[key][0].upper() if digest.isupper() else PINS[key][0]
  if key in ADDED and digest.lower()==ADDED[key]:result.pop(name)
 return result
def verify(root):
 verify_m3(root)
 diff=''
 for name in PINS:
  data=__import__('speaking_native_preservation_support').before_native(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==PINS[name][1]
  diff+=''.join(difflib.unified_diff(previous_bytes(name).decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='approved-pre-writing-binding/'+name,tofile='approved-post-writing-binding/'+name))
 for name,digest in ADDED.items():
  data=__import__('speaking_native_preservation_support').before_native(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==digest
  diff+=''.join(difflib.unified_diff([],data.decode().splitlines(keepends=True),fromfile='approved-pre-writing-binding/'+name,tofile='approved-post-writing-binding/'+name))
 assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
