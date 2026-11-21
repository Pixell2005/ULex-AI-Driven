"""Exact diagnostic-only delta. Unknown source bytes are never normalized."""
import base64,difflib,hashlib,json,zlib
from pathlib import Path
NAME='backend/app/services/writing_pdf.py'
OLD='baf98150fe4259f6b772846c83786472df5b3b6711095c9bad975042473a0c44'
NEW='992576e7ac321d5cac57b77eddcf22c6ddd677955a0314f4264f4c77f8a30885'
DIFF='8efd5770512ba4216284833ce1dbb83dddcd11a46e52f120b1105a0736342c69'
DELTA=json.loads(Path(__file__).with_name('writing_generalization_preservation.json').read_text())
assert (DELTA['name'],DELTA['old'],DELTA['new'],DELTA['approved_diff_sha256'])==(NAME,OLD,NEW,DIFF)
def previous():
 data=zlib.decompress(base64.b64decode(DELTA['before_zlib']));assert hashlib.sha256(data).hexdigest()==OLD
 return data
def before_generalization(name,data):
 from speaking_native_preservation_support import before_native
 data=before_native(name,data)
 return previous() if name.replace('\\','/')==NAME and hashlib.sha256(data).hexdigest()==NEW else data
def digest_before_generalization(name,digest):
 from speaking_native_preservation_support import digest_before_native
 digest=digest_before_native(name,digest)
 return (OLD.upper() if digest.isupper() else OLD) if name.replace('\\','/')==NAME and digest.lower()==NEW else digest
def verify(root):
 from speaking_native_preservation_support import before_native
 data=before_native(NAME,(root/NAME).read_bytes());assert hashlib.sha256(data).hexdigest()==NEW
 diff=''.join(difflib.unified_diff(previous().decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='pre-generalization/'+NAME,tofile='post-generalization/'+NAME))
 assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
