"""Exact concurrent-acquisition delta for historical hash/AST checks."""
from tts_reuse_test_support import without_tts_reuse
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAME='backend/app/services/listening_audio.py'


def without_tts_concurrent(name,data):
    name=name.replace('\\','/')
    data=without_tts_reuse(name,data)
    if name!=NAME:return data
    expected=json.loads((ROOT/'docs/tts-concurrent-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==expected[name], 'Unexpected concurrent TTS change'
    original=(ROOT/'docs/tts-concurrent-before-listening_audio.py.txt').read_bytes()
    baseline=json.loads((ROOT/'docs/tts-concurrent-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==baseline[name]
    return original
