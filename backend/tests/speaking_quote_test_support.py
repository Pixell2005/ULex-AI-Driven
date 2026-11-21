"""Exact prompt/repair delta for historical production preservation checks."""
import hashlib
import json
from speaking_text_test_support import without_speaking_text
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAME='backend/app/services/speaking_feedback.py'


def without_speaking_quote(name,data):
    data=without_speaking_text(name,data)
    if name.replace('\\','/')!=NAME:return data
    approved=json.loads((ROOT/'docs/speaking-quote-approved-hashes.json').read_text())
    assert hashlib.sha256(data).hexdigest()==approved[NAME], 'Unexpected Speaking quote change'
    original=(ROOT/'docs/speaking-quote-before-speaking_feedback.py.txt').read_bytes()
    before=json.loads((ROOT/'docs/speaking-quote-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==before[NAME]
    return original
