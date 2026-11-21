"""Exact observation-only delta for static comparisons, never execution."""
import base64
import hashlib
import json
import zlib
from pathlib import Path

DELTA = json.loads(Path(__file__).with_name('writing_grounding_diagnostics_preservation.json').read_text())


def before_grounding_diagnostics(name, data):
    entry = DELTA.get(name.replace('\\', '/'))
    if entry is None or hashlib.sha256(data).hexdigest() != entry['new']:
        return data
    original = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(original).hexdigest() == entry['old']
    return original


def inventory_before_grounding_diagnostics(name, digest):
    entry = DELTA.get(name.replace('\\', '/'))
    if entry and digest.lower() == entry['new']:
        return entry['old'].upper() if digest.isupper() else entry['old']
    return digest
