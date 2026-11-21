"""Exact new source delta for historical comparisons, never runtime replacement."""
import ast
import base64
import copy
import hashlib
import json
from pathlib import Path
import zlib
ROOT=Path(__file__).resolve().parents[2]
DELTA=json.loads(Path(__file__).with_name('speaking_normal_flow_preservation.json').read_text())
assert set(DELTA['changes'])=={'backend/app/services/speaking_generation.py','backend/app/services/speaking_semantics.py'}
assert not DELTA['added']
def sha(data):return hashlib.sha256(data).hexdigest()
def before_normal_flow(name,data):
    from speaking_native_preservation_support import before_native
    data=before_native(name,data)
    row=DELTA['changes'].get(name.replace('\\','/'))
    if not row or sha(data)!=row['new']:return data
    old=zlib.decompress(base64.b64decode(row['before_zlib']))
    assert sha(old)==row['old']
    return old
def inventory_before_normal_flow(values):
    from speaking_native_preservation_support import inventory_before_native
    values=inventory_before_native(values)
    result=dict(values)
    for name,digest in values.items():
        row=DELTA['changes'].get(name)
        if row and digest.lower()==row['new']:
            result[name]=row['old'].upper() if digest.isupper() else row['old']
    return result
def task_prompt_before_normal_flow(request):
    verify()
    from speaking_native_preservation_support import before_native
    raw=before_native('backend/app/services/speaking_semantics.py',(ROOT/'backend/app/services/speaking_semantics.py').read_bytes())
    literals=[n.value for n in ast.walk(ast.parse(raw)) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith(' PERSONAL_ASSUMPTION_CHECK:')]
    assert len(literals)==1
    result=copy.deepcopy(request)
    assert result['messages'][0]['content'].count(literals[0])==1
    result['messages'][0]['content']=result['messages'][0]['content'].replace(literals[0],'',1)
    return result
def verify():
    for name,row in DELTA['changes'].items():assert sha(__import__('speaking_native_preservation_support').before_native(name,(ROOT/name).read_bytes()))==row['new'],name
