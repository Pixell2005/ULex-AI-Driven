"""Exact authorized Speaking pilot delta for comparisons; never execution."""
import base64,hashlib,json,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAME='backend/app/main.py'
OLD='453a8031569edf9d3185069f4eea7993d314372bc5f56a9743cb3193f2da6cee'
NEW='46beb5c37ee23eb1c6396ca1dd874c11a34279598cb8f502a85c8e2bcfa116b0'
ADDED={'backend/app/routes/speaking_pilot.py': '563e452eaa421651f200f69dfad663d22d24020bd915946e355d2f6053d4a43b', 'backend/app/services/speaking_pilot.py': '16e0557b0ab32ed80047b63d6d17b43a4e2324f496a7f85a947ef68fd995c678'}
MANIFEST_SHA='1ef4cbc21747603bea81d93c48bdda424876efb61ca6f81d5cd947c04301e2e5'
raw=Path(__file__).with_name('speaking_pilot_preservation.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()==MANIFEST_SHA
DELTA=json.loads(raw)
assert (DELTA['name'],DELTA['old'],DELTA['new'],DELTA['added'])==(NAME,OLD,NEW,ADDED)

def previous():
    value=zlib.decompress(base64.b64decode(DELTA['before_zlib']))
    assert hashlib.sha256(value).hexdigest()==OLD
    return value

def before_pilot(name,data):
    if name.replace('\\','/')==NAME and hashlib.sha256(data).hexdigest()==NEW:return previous()
    return data

def digest_before_pilot(name,digest):
    if name.replace('\\','/')==NAME and digest.lower()==NEW:return OLD.upper() if digest.isupper() else OLD
    return digest

def inventory_before_pilot(values):
    return {n:digest_before_pilot(n,h) for n,h in values.items()
        if not(n.replace('\\','/') in ADDED and h.lower()==ADDED[n.replace('\\','/')])}

def verify():
    assert hashlib.sha256((ROOT/NAME).read_bytes()).hexdigest()==NEW
    assert hashlib.sha256(previous()).hexdigest()==OLD
    for name,wanted in ADDED.items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==wanted,name
