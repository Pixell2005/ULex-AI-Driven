"""Exact answerability delta only. Unknown edits stay unknown; no snapshot execution."""
import base64,difflib,hashlib,json,zlib
from pathlib import Path
PINS = {'backend/app/services/writing_ai_first.py': ('e8c8637531f3946a2e1bb773a856671dbb831389497d3cf49ab9a5e4e70abca4', 'c481c022a6f4bea7861cb20c0b50fdda5257fc0ab9c65a067d5750b266010cc5'), 'backend/app/services/writing_pdf.py': ('88098163529e95ac3e26bd8690758cf4748edbf6f1ea2a5522745a59789802ca', 'baf98150fe4259f6b772846c83786472df5b3b6711095c9bad975042473a0c44'), 'backend/app/services/writing_task.py': ('dda5fe1b5c49e9d5a7c385cee45e33861ba6caceead35bfa588ee6ed53f20f93', 'f6bdfddb45623c6e2a491b88621d65848976cc1c359c3a5386efcccbd7a8a51c'), 'backend/app/services/writing_v3.py': ('8787ca5ee333e31d2e8ac03c70cc4265cbe4c23bdffc26f6f5fd8c70a5f9e279', '7c3899a74756d157f61e0d4da49053feea12a1c25a40261ea74a9de67b08c7d4'), 'backend/app/services/writing_v4.py': ('dd66c06cfdf70671b40ba72820f8a87c874653c499acdf3cb8275408b3635eeb', 'c9807753dd2f9b62b3fb381dbcd09c917d1c84d1fd59b1e13c365e03dfca5459'), 'frontend/src/components/WritingReviewAIFirst.tsx': ('1387383a24192d2fecb86be3f3df0c17c76166f23bb39e611bd939df35504311', 'f0f86b2cfe4673527ea71eba8977f1bd63250ff7ac9a086b526b12d8ec8a94f6'), 'frontend/src/lib/backend.ts': ('e068ec4c93303b907d64372cf9e9605958e0db23039a7a325e97832b7125eb6c', '765677489bbb92b485d127d6c8e3f1f3588e8b9214980442d68e744366da0eb6'), 'frontend/src/lib/writing-ai-first.ts': ('0e37ed2b332f11d360009516a2fc984a5c222e4efdeee411accdc9470c70c863', '20be09359f3df14336a74eadd78d9ffc1ca0ab394164a2093f19b99a5aa7ad39'), 'frontend/src/lib/writing-task-validation.ts': ('e9ea0819e1f1e158efd20296441246416e6010bbc1a5bbe5f400a2ccee76feaa', '497c051fb1e53171f0e06683438461c1e6f2db49d2700c4ceaa155bf7d44dfb4'), 'frontend/src/lib/writing-v3.ts': ('7ed450010934e2f790a05ff8a656635e4be76b79237cf4fcdc009ecb65ae3d37', '446f19039a02557a1965f8da448d842b6b95beea53cc870de2844690a8e130c2'), 'frontend/src/pages/student/Exercise.tsx': ('08a97a2f89d95e5b58fad76e5fa960831e41195df1eaa60d375928e87ded39c9', '3b594792c7268f53a258eda5ea1d532ca68cd23dd5500bbb9c5ce6bfc7eb26a3')}
ADDED = {'frontend/src/components/WritingTaskContext.tsx': '45c373b1ac03d8eb34ed9b59ed6a72fb4ad07516d30b7c30b904419bfa7d9a0c'}
DIFF = '0fc8e9d4e960d4870d7c6a7bb7a3aee9cb84a3527207ad180d8fe06df398eafe'
DELTA=json.loads(Path(__file__).with_name('writing_answerability_preservation.json').read_text())
assert {n:(r['old'],r['new']) for n,r in DELTA['changes'].items()}==PINS
assert DELTA['added']==ADDED and DELTA['approved_diff_sha256']==DIFF

def previous(name):
 data=zlib.decompress(base64.b64decode(DELTA['changes'][name]['before_zlib']))
 assert hashlib.sha256(data).hexdigest()==PINS[name][0]
 return data

def before_answerability(name,data):
 from writing_generalization_preservation_support import before_generalization
 data=before_generalization(name,data)
 name=name.replace('\\','/')
 return previous(name) if name in PINS and hashlib.sha256(data).hexdigest()==PINS[name][1] else data

def digest_before_answerability(name,digest):
 from writing_generalization_preservation_support import digest_before_generalization
 digest=digest_before_generalization(name,digest)
 name=name.replace('\\','/')
 if name in PINS and digest.lower()==PINS[name][1]:return PINS[name][0].upper() if digest.isupper() else PINS[name][0]
 return digest

def inventory_before_answerability(values):
 from speaking_native_preservation_support import inventory_before_native
 values=inventory_before_native(values)
 return {n:digest_before_answerability(n,h) for n,h in values.items() if not(n.replace('\\','/') in ADDED and h.lower()==ADDED[n.replace('\\','/')])}

def verify(root):
 from writing_generalization_preservation_support import verify as verify_generalization, before_generalization
 verify_generalization(root)
 diff=''
 for name,(old,new) in PINS.items():
  data=before_generalization(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==new,name
  diff+=''.join(difflib.unified_diff(previous(name).decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='pre-answerability/'+name,tofile='post-answerability/'+name))
 for name,digest in ADDED.items():
  data=before_generalization(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==digest,name
  diff+=''.join(difflib.unified_diff([],data.decode().splitlines(keepends=True),fromfile='pre-answerability/'+name,tofile='post-answerability/'+name))
 assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
