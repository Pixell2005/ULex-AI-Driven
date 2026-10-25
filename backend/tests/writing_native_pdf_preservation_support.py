"""Exact native-PDF delta for static historical comparisons, never execution.

Unknown bytes/digests remain unknown. Historical manifests stay immutable.
"""
import base64,difflib,hashlib,json,zlib
from pathlib import Path
PINS={
 'backend/app/core/config.py':('7bbdb7cc94e87c7402ebb6d7751e61d15c129ff2c727dc4eea4984ec7f80fade','d9b5393353320099404820e9c92dbc5251406b7bfae857c49ac206367d20e1b7'),
 'backend/app/routes/ai.py':('9bcb3d231c94a7036f40f3523de48eb592e80e11dbf66a1d7aaf5e5d7540a9da','902f4c1f0db11360e68fdf7daf630aa1dcb65e83b81d0ecff433394683dc484b'),
 'backend/app/services/writing_task.py':('122f440efd5bbfb421ea1684146c6e027ccab2b50f338dd8d8d9305a387e776b','2835d6724965821babf6758f9140b3f1fe2f18aa0ce50695cefed27f344e0b3b'),
 'backend/app/services/writing_ai_first.py':('4b5b3bb3e0602c78f6d70f0cb49b5a2713ec51a15f698b9318c4dfd34bf08a8b','0d9cc4583343f89620ca24f05471104cdd0afab46eaa47094883e19d4cedd98e')}
ADDED={'backend/app/services/writing_pdf.py':'f87aa6fa138c8af5243c51cc656b31476841892e8c5740affe597d402dcbf0d1'}
DIFF='1f8895416e1b4f16cd30d953d74b2128bc13ab3b132a44872b3d8b4a403a6dc8'
DELTA=json.loads(Path(__file__).with_name('writing_native_pdf_preservation.json').read_text())
assert set(DELTA)=={'changes','added','approved_diff_sha256'} and DELTA['added']==ADDED and DELTA['approved_diff_sha256']==DIFF
assert set(DELTA['changes'])==set(PINS)
for name,row in DELTA['changes'].items():assert (row['old'],row['new'])==PINS[name]

def previous(name):
 data=zlib.decompress(base64.b64decode(DELTA['changes'][name]['before_zlib']))
 assert hashlib.sha256(data).hexdigest()==PINS[name][0]
 return data

def before_native(name,data):
 from writing_gpt55_preservation_support import before_gpt55
 data=before_gpt55(name,data)
 name=name.replace('\\','/')
 if name in PINS and hashlib.sha256(data).hexdigest()==PINS[name][1]:return previous(name)
 return data

def digest_before_native(name,digest):
 from writing_gpt55_preservation_support import digest_before_gpt55
 digest=digest_before_gpt55(name,digest)
 name=name.replace('\\','/')
 if name in PINS and digest.lower()==PINS[name][1]:return PINS[name][0].upper() if digest.isupper() else PINS[name][0]
 return digest

def inventory_before_native(values):
 from writing_gpt55_preservation_support import inventory_before_gpt55
 values=inventory_before_gpt55(values)
 return {n:digest_before_native(n,h) for n,h in values.items() if not(n.replace('\\','/') in ADDED and h.lower()==ADDED[n.replace('\\','/')])}

def verify(root):
 from writing_gpt55_preservation_support import verify as verify_gpt55, before_gpt55
 verify_gpt55(root)
 diff=''
 for name,(old,new) in PINS.items():
  data=before_gpt55(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==new,name
  diff+=''.join(difflib.unified_diff(previous(name).decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='pre-native/'+name,tofile='post-native/'+name))
 for name,digest in ADDED.items():
  data=before_gpt55(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==digest,name
  diff+=''.join(difflib.unified_diff([],data.decode().splitlines(keepends=True),fromfile='pre-native/'+name,tofile='post-native/'+name))
 assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
