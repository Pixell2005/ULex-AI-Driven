"""Exact reviewed delta for hash comparisons only, never executable snapshots."""
import base64
import hashlib
import json
import zlib
from pathlib import Path

DELTA = json.loads(Path(__file__).with_name('writing_substantive_preservation.json').read_text())


def before_substantive(name, data):
    from writing_native_pdf_preservation_support import before_native
    data=before_native(name,data)
    from writing_grounding_diagnostics_preservation_support import before_grounding_diagnostics
    data = before_grounding_diagnostics(name, data)
    entry = DELTA.get(name.replace('\\', '/'))
    if entry is None or hashlib.sha256(data).hexdigest() != entry['new']:
        return data
    previous = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == entry['old']
    return previous


def inventory_before_substantive(name, digest):
    from writing_native_pdf_preservation_support import digest_before_native
    digest=digest_before_native(name,digest)
    from writing_grounding_diagnostics_preservation_support import inventory_before_grounding_diagnostics
    digest = inventory_before_grounding_diagnostics(name, digest)
    entry = DELTA.get(name.replace('\\', '/'))
    if entry and digest.lower() == entry['new']:
        return entry['old'].upper() if digest.isupper() else entry['old']
    return digest
