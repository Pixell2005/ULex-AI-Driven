"""Exact approved diagnostic delta for historical production hash baselines."""
import hashlib
import json
from tts_retry_test_support import without_tts_retry
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
NAMES = {'backend/app/services/listening_audio.py', 'backend/app/core/listening_tts_diagnostics.py'}


def without_tts_provider(name, data):
    data = without_tts_retry(name, data)
    name = name.replace('\\', '/')
    if name not in NAMES:
        return data
    approved = json.loads((ROOT/'docs/tts-provider-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest() == approved[name], 'Unexpected TTS diagnostics change'
    original = (ROOT/'docs'/('tts-provider-before-'+Path(name).name+'.txt')).read_bytes()
    baseline = json.loads((ROOT/'docs/tts-provider-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest() == baseline[name]
    return original
