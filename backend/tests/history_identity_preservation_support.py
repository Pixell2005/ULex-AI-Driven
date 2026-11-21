"""Exact approved H1 page delta only; no runtime code substitution."""
import base64
import difflib
import hashlib
import json
import zlib
from pathlib import Path
from writing_api_consistency_preservation_support import before_c123, inventory_before_c123, verify as verify_c123

NAME='frontend/src/pages/student/History.tsx'
OLD='0cb36d9c62040294f8d42c1fe73001192d5c4de63e7b648e40723164822a5460'
NEW='743e19058bcd168870cf888d78744b8af7c9629633a746b70a61eff01c26e3bb'
DIFF='3890164d1830f83e6b73799238a2cfeed2873581053374e7b2f20fc25213db57'
DELTA=json.loads(Path(__file__).with_name('history_identity_preservation.json').read_text())
assert set(DELTA)=={'changes','added','approved_diff_sha256'} and not DELTA['added'] and set(DELTA['changes'])=={NAME}
assert DELTA['approved_diff_sha256']==DIFF
assert set(DELTA['changes'][NAME])=={'old','new','before_zlib'}
assert (DELTA['changes'][NAME]['old'],DELTA['changes'][NAME]['new'])==(OLD,NEW)


def previous_bytes():
    data=zlib.decompress(base64.b64decode(DELTA['changes'][NAME]['before_zlib']))
    assert hashlib.sha256(data).hexdigest()==OLD
    return data


def before_h1(name,data):
    data=before_c123(name,data)
    return previous_bytes() if name.replace('\\','/')==NAME and hashlib.sha256(data).hexdigest()==NEW else data


def inventory_before_h1(values):
    values=inventory_before_c123(values)
    return {n:(OLD.upper() if h.isupper() else OLD) if n.replace('\\','/')==NAME and h.lower()==NEW else h for n,h in values.items()}


def verify(root):
    verify_c123(root)
    data=(root/NAME).read_bytes();assert hashlib.sha256(data).hexdigest()==NEW
    diff=''.join(difflib.unified_diff(previous_bytes().decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='pre-h1/'+NAME,tofile='post-h1/'+NAME))
    assert hashlib.sha256(diff.encode()).hexdigest()==DIFF
