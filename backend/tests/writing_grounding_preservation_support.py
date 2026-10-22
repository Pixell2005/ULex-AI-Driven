"""Exact grounding delta for historical hash comparisons only; never execution."""
import base64
import hashlib
import json
from pathlib import Path
import zlib

DELTA = json.loads(Path(__file__).with_name('writing_grounding_preservation.json').read_text())


def without_grounding(name, data):
    from writing_substantive_preservation_support import before_substantive
    data = before_substantive(name, data)
    entry = DELTA['changes'].get(name.replace('\\', '/'))
    if not entry or hashlib.sha256(data).hexdigest() != entry['new']:
        return data
    before = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(before).hexdigest() == entry['old']
    return before


def inventory_without_grounding(values):
    result = {}
    for name, digest in values.items():
        from writing_substantive_preservation_support import inventory_before_substantive
        digest = inventory_before_substantive(name, digest)
        if name in DELTA['added']:
            assert digest.lower() == DELTA['added'][name]
            continue
        entry = DELTA['changes'].get(name)
        if entry and digest.lower() == entry['new']:
            digest = entry['old'].upper() if digest.isupper() else entry['old']
        result[name] = digest
    return result
