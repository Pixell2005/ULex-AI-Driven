"""Exact approved C1-C3 Writing client delta only; no runtime code substitution."""
import base64
import difflib
import hashlib
import json
import zlib
from pathlib import Path

NAME='frontend/src/lib/backend.ts'
OLD='64bb7ba2470f87d8d45d406d10c2f76557e3296fe9b9482099be995a10c11b51'
NEW='e068ec4c93303b907d64372cf9e9605958e0db23039a7a325e97832b7125eb6c'
DIFF='31eb1c3000de3856854d08a4f47945e2c505a768ec2ece9519339392c9182b45'
DELTA=json.loads(Path(__file__).with_name('writing_api_consistency_preservation.json').read_text())
assert set(DELTA)=={'changes','added','approved_diff_sha256'} and not DELTA['added'] and set(DELTA['changes'])=={NAME}
assert DELTA['approved_diff_sha256']==DIFF
assert set(DELTA['changes'][NAME])=={'old','new','before_zlib'}
assert (DELTA['changes'][NAME]['old'],DELTA['changes'][NAME]['new'])==(OLD,NEW)


def previous_bytes():
    data=zlib.decompress(base64.b64decode(DELTA['changes'][NAME]['before_zlib']))
    assert hashlib.sha256(data).hexdigest()==OLD
    return data


def before_c123(name,data):
    from writing_answerability_preservation_support import before_answerability
    data=before_answerability(name,data)
    return previous_bytes() if name.replace('\\','/')==NAME and hashlib.sha256(data).hexdigest()==NEW else data


def inventory_before_c123(values):
    from writing_answerability_preservation_support import inventory_before_answerability
    values=inventory_before_answerability(values)
    return {n:(OLD.upper() if h.isupper() else OLD) if n.replace('\\','/')==NAME and h.lower()==NEW else h for n,h in values.items()}


def verify(root):
    from writing_answerability_preservation_support import before_answerability, verify as verify_answerability
    verify_answerability(root)
    data=before_answerability(NAME,(root/NAME).read_bytes());assert hashlib.sha256(data).hexdigest()==NEW
    diff=''.join(difflib.unified_diff(previous_bytes().decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='pre-c123/'+NAME,tofile='post-c123/'+NAME))
    assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
