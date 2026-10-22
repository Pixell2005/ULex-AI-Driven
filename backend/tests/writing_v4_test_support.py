"""Exact source-only v4 delta. Never used to import/execute historical code."""
import base64
import hashlib
import json
from pathlib import Path
import zlib
from writing_grounding_preservation_support import without_grounding, inventory_without_grounding
from writing_v4_contract_repair_test_support import before_contract_repair, inventory_before_contract_repair
from writing_ai_first_test_support import before_ai_first, inventory_before_ai_first

DELTA = json.loads(Path(__file__).with_name('writing_v4_preservation.json').read_text())


def without_v4(name, data):
    data = before_ai_first(name, data)
    data = before_contract_repair(name, data)
    data = without_grounding(name, data)
    entry = DELTA['changes'].get(name.replace('\\', '/'))
    if not entry:
        return data
    digest = hashlib.sha256(data).hexdigest()
    # Transform only the exact current v4 bytes. Older helper chains also pass
    # already-transformed intermediate bytes; leave those for their own final
    # historical hash/AST assertions. Current raw inventory is checked separately.
    if digest != entry['new']:
        return data
    before = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(before).hexdigest() == entry['old']
    return before


def inventory_without_v4(values):
    values = inventory_before_ai_first(values)
    values = inventory_before_contract_repair(values)
    values = inventory_without_grounding(values)
    result = {}
    for name, digest in values.items():
        if name in DELTA['added']:
            assert digest.lower() == DELTA['added'][name]
            continue
        entry = DELTA['changes'].get(name)
        if entry and digest.lower() == entry['new']:
            digest = entry['old'].upper() if digest.isupper() else entry['old']
        result[name] = digest
    return result
