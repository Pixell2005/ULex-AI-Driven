"""Exact retry/cleanup delta adapter for older production preservation checks."""
import hashlib
import json
from tts_concurrent_test_support import without_tts_concurrent
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAMES={'backend/app/services/listening_audio.py','backend/app/core/listening_tts_diagnostics.py'}


def without_tts_retry(name,data):
    data=without_tts_concurrent(name,data)
    name=name.replace('\\','/')
    if name not in NAMES: return data
    approved=json.loads((ROOT/'docs/tts-retry-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[name], 'Unexpected retry/cleanup change'
    original=(ROOT/'docs'/('tts-retry-before-'+Path(name).name+'.txt')).read_bytes()
    before=json.loads((ROOT/'docs/tts-retry-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==before[name]
    return original
