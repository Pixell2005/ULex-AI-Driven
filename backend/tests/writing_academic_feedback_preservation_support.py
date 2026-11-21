"""Only the exact approved primary prompt delta can normalize to the historical endpoint."""
import base64,difflib,hashlib,json,zlib
from pathlib import Path
TARGET='backend/app/services/writing_ai_first.py'
OLD='2cbcde225c44249aaa4ca3898ea4c365e49a60919fae615dd3e9ebf7c94c035a'
NEW='4b5b3bb3e0602c78f6d70f0cb49b5a2713ec51a15f698b9318c4dfd34bf08a8b'
DIFF='c2830baccf969c58678cdb4cbd5a0e95b0aa855105e4af4dcb01721b2987ad8b'
DELTA=json.loads(Path(__file__).with_name('writing_academic_feedback_preservation.json').read_text())
assert set(DELTA)=={'changes','added','approved_diff_sha256'} and not DELTA['added']
assert set(DELTA['changes'])=={TARGET} and DELTA['approved_diff_sha256']==DIFF
assert set(DELTA['changes'][TARGET])=={'old','new','before_zlib'}
assert (DELTA['changes'][TARGET]['old'],DELTA['changes'][TARGET]['new'])==(OLD,NEW)
def previous_bytes():
 data=zlib.decompress(base64.b64decode(DELTA['changes'][TARGET]['before_zlib']))
 assert hashlib.sha256(data).hexdigest()==OLD
 return data
def before_academic(name,data):
 from writing_native_pdf_preservation_support import before_native
 data=before_native(name,data)
 if name.replace('\\','/')!=TARGET or hashlib.sha256(data).hexdigest()!=NEW:return data
 return previous_bytes()
def inventory_before_academic(values):
 from writing_native_pdf_preservation_support import inventory_before_native
 values=inventory_before_native(values)
 result=dict(values)
 for name,digest in values.items():
  if name.replace('\\','/')==TARGET and digest.lower()==NEW:result[name]=OLD.upper() if digest.isupper() else OLD
 return result
def verify(root):
 from writing_native_pdf_preservation_support import before_native, verify as verify_native
 verify_native(root)
 data=before_native(TARGET,(root/TARGET).read_bytes());assert hashlib.sha256(data).hexdigest()==NEW
 diff=''.join(difflib.unified_diff(previous_bytes().decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='approved-pre-academic-feedback',tofile='approved-post-academic-feedback'))
 assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
