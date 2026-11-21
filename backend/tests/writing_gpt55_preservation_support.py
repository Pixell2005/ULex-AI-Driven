"""Exact GPT-5.5-only overlay; compare snapshots as data, never execute them."""
import base64,difflib,hashlib,json,zlib
from pathlib import Path
PINS={
 'backend/app/core/config.py':('d9b5393353320099404820e9c92dbc5251406b7bfae857c49ac206367d20e1b7','fa16c07db3147d42f24fbd7cbfbd50c61999ba901f7dab510a41de61e41715e2'),
 'backend/app/services/writing_ai_first.py':('0d9cc4583343f89620ca24f05471104cdd0afab46eaa47094883e19d4cedd98e','e8c8637531f3946a2e1bb773a856671dbb831389497d3cf49ab9a5e4e70abca4'),
 'backend/app/services/writing_pdf.py':('f87aa6fa138c8af5243c51cc656b31476841892e8c5740affe597d402dcbf0d1','88098163529e95ac3e26bd8690758cf4748edbf6f1ea2a5522745a59789802ca'),
 'backend/app/services/writing_task.py':('2835d6724965821babf6758f9140b3f1fe2f18aa0ce50695cefed27f344e0b3b','dda5fe1b5c49e9d5a7c385cee45e33861ba6caceead35bfa588ee6ed53f20f93'),
 'backend/app/services/writing_generation_support.py':('3c06575043198f61b165cecc5d326f82cf41ca0086ca52e931e91b7861a64d09','1b28dbd57fe6fab68cd2a7939c2b96fb257a04129c9ae659b9c90c007d70409b'),
 'backend/app/services/writing_v3.py':('23b1315cb8c916bfd7d9fef7eeab36155cd293bee0864e9fe228bfb753cc35b7','8787ca5ee333e31d2e8ac03c70cc4265cbe4c23bdffc26f6f5fd8c70a5f9e279'),
 'backend/app/services/writing_v4.py':('81b97f1dbe067135d2171bf98b67a4db7286216b0a02399dccdbc9a2192d1348','dd66c06cfdf70671b40ba72820f8a87c874653c499acdf3cb8275408b3635eeb'),
 'backend/app/services/openai_service.py':('8f82a8130161d3b6fd535e4213cbeaf1835faac8eb15e951798fd70e981ae894','a3b8398bcf115b789e1d35128ae676fe880a4faec48a085d43f94d53891cd8cf')}
ADDED={'backend/app/services/writing_models.py':'ba1deb6280e9514f4c2cfc76582c3eaf07388c8428a2554b57c486245065daf1'}
DIFF='77153ac4ea8fa2dfde947dcccaa205743ee32880ec3343313a445477b21061f3'
DELTA=json.loads(Path(__file__).with_name('writing_gpt55_preservation.json').read_text())
assert set(DELTA)=={'changes','added','approved_diff_sha256'} and DELTA['added']==ADDED and DELTA['approved_diff_sha256']==DIFF
assert set(DELTA['changes'])==set(PINS)
for name,row in DELTA['changes'].items():assert (row['old'],row['new'])==PINS[name]

def previous(name):
 data=zlib.decompress(base64.b64decode(DELTA['changes'][name]['before_zlib']))
 assert hashlib.sha256(data).hexdigest()==PINS[name][0]
 return data

def before_gpt55(name,data):
 from writing_answerability_preservation_support import before_answerability
 data=before_answerability(name,data)
 name=name.replace('\\','/')
 return previous(name) if name in PINS and hashlib.sha256(data).hexdigest()==PINS[name][1] else data

def digest_before_gpt55(name,digest):
 from writing_answerability_preservation_support import digest_before_answerability
 digest=digest_before_answerability(name,digest)
 name=name.replace('\\','/')
 if name in PINS and digest.lower()==PINS[name][1]:return PINS[name][0].upper() if digest.isupper() else PINS[name][0]
 return digest

def inventory_before_gpt55(values):
 from writing_answerability_preservation_support import inventory_before_answerability
 values=inventory_before_answerability(values)
 return {n:digest_before_gpt55(n,h) for n,h in values.items() if not(n.replace('\\','/') in ADDED and h.lower()==ADDED[n.replace('\\','/')])}

def verify(root):
 from writing_answerability_preservation_support import verify as verify_answerability, before_answerability
 verify_answerability(root)
 diff=''
 for name,(old,new) in PINS.items():
  data=before_answerability(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==new,name
  diff+=''.join(difflib.unified_diff(previous(name).decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='pre-gpt55/'+name,tofile='post-gpt55/'+name))
 for name,digest in ADDED.items():
  data=before_answerability(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==digest,name
  diff+=''.join(difflib.unified_diff([],data.decode().splitlines(keepends=True),fromfile='pre-gpt55/'+name,tofile='post-gpt55/'+name))
 assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
