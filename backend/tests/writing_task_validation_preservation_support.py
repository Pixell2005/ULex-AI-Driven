"""Exact approved M3 transport-free frontend delta; historical anchors stay intact."""
import base64
import difflib
import hashlib
import json
import zlib
from pathlib import Path
from history_identity_preservation_support import before_h1, inventory_before_h1, verify as verify_h1

PINS={
 'frontend/src/lib/writing-ai-first.ts':('d5e7230b0bea19f3e4dfe65f155d39062a9b0f53a9cfb26a7a9038704899314e','0e37ed2b332f11d360009516a2fc984a5c222e4efdeee411accdc9470c70c863'),
 'frontend/src/lib/writing-v3.ts':('9f828323457931ec5f2a1efdd751d2ea422b1233fbffcc68dc773483ef371b52','7ed450010934e2f790a05ff8a656635e4be76b79237cf4fcdc009ecb65ae3d37')}
ADDED={'frontend/src/lib/writing-task-validation.ts':'e9ea0819e1f1e158efd20296441246416e6010bbc1a5bbe5f400a2ccee76feaa',
       'frontend/src/lib/writing-casefold-unicode15_1.generated.ts':'04d176fa63b036f567a59c06bac2da50ba9e3f55fcd5fcd08c4a858ac555d0b4'}
DIFF='6f0583d61aa9a8d8c42a4c8cabe05d84e20ea1d30a85152f7d9a52f8aa9efd90'
DELTA=json.loads(Path(__file__).with_name('writing_task_validation_preservation.json').read_text())
assert set(DELTA)=={'changes','added','approved_diff_sha256'} and DELTA['added']==ADDED and DELTA['approved_diff_sha256']==DIFF
assert set(DELTA['changes'])==set(PINS)
for name,row in DELTA['changes'].items():
    assert set(row)=={'old','new','before_zlib'} and (row['old'],row['new'])==PINS[name]


def previous_bytes(name):
    data=zlib.decompress(base64.b64decode(DELTA['changes'][name]['before_zlib']))
    assert hashlib.sha256(data).hexdigest()==PINS[name][0]
    return data


def before_m3(name,data):
    data=before_h1(name,data)
    name=name.replace('\\','/')
    if name not in PINS or hashlib.sha256(data).hexdigest()!=PINS[name][1]:return data
    return previous_bytes(name)


def inventory_before_m3(values):
    values=inventory_before_h1(values)
    result=dict(values)
    for name,digest in values.items():
        key=name.replace('\\','/')
        if key in PINS and digest.lower()==PINS[key][1]:result[name]=PINS[key][0].upper() if digest.isupper() else PINS[key][0]
        if key in ADDED and digest.lower()==ADDED[key]:result.pop(name)
    return result


def verify(root):
    from writing_answerability_preservation_support import before_answerability
    verify_h1(root)
    diff=''
    for name,pins in PINS.items():
        data=before_answerability(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==pins[1]
        diff+=''.join(difflib.unified_diff(previous_bytes(name).decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='pre-m3/'+name,tofile='post-m3/'+name))
    for name,digest in ADDED.items():
        data=before_answerability(name,(root/name).read_bytes());assert hashlib.sha256(data).hexdigest()==digest
        diff+=''.join(difflib.unified_diff([],data.decode().splitlines(keepends=True),fromfile='pre-m3/'+name,tofile='post-m3/'+name))
    assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
