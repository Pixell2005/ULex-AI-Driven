"""Reviewed hash-gated source comparison only; never execute historical bytes."""
import base64
import hashlib
import json
import zlib
from pathlib import Path

DELTA = json.loads(Path(__file__).with_name('writing_v4_contract_repair_preservation.json').read_text())['changes']
assert set(DELTA) == {
    'backend/app/services/writing_corrections.py',
    'backend/app/services/writing_v3.py',
    'backend/app/services/writing_v4.py',
}
DIAGNOSTICS = json.loads(Path(__file__).with_name('writing_v4_reason_diagnostics_preservation.json').read_text())['changes']
assert set(DIAGNOSTICS) == {'backend/app/services/writing_v4.py'}
assert DIAGNOSTICS['backend/app/services/writing_v4.py']['old'] == DELTA['backend/app/services/writing_v4.py']['new']

SIMPLIFICATION = json.loads(Path(__file__).with_name('writing_v4_derived_preservation.json').read_text())['changes']
assert set(SIMPLIFICATION) == {'backend/app/services/writing_v4.py'}
assert SIMPLIFICATION['backend/app/services/writing_v4.py']['old'] == DIAGNOSTICS['backend/app/services/writing_v4.py']['new']

_TYPED = json.loads(Path(__file__).with_name('writing_typed_contract_preservation.json').read_text())
TYPED, TYPED_ADDED = _TYPED['changes'], _TYPED['added']
assert set(TYPED) == {'backend/app/services/writing_v4.py', 'backend/app/core/writing_evaluation_diagnostics.py'}
assert set(TYPED_ADDED) == {'backend/app/services/writing_evaluation_contract.py'}
assert TYPED['backend/app/services/writing_v4.py']['old'] == SIMPLIFICATION['backend/app/services/writing_v4.py']['new']

_INTERNAL = json.loads(Path(__file__).with_name('writing_internal_transport_preservation.json').read_text())
INTERNAL, INTERNAL_ADDED = _INTERNAL['changes'], _INTERNAL['added']
assert set(INTERNAL) == {'backend/app/services/writing_v4.py'}
assert set(INTERNAL_ADDED) == {'backend/app/services/writing_evaluation_transport.py'}
assert INTERNAL['backend/app/services/writing_v4.py']['old'] == TYPED['backend/app/services/writing_v4.py']['new']


def _before_internal(name, data):
    from writing_gpt55_preservation_support import before_gpt55
    data=before_gpt55(name,data)
    entry = INTERNAL.get(name.replace('\\', '/'))
    if entry is None or hashlib.sha256(data).hexdigest() != entry['new']:
        return data
    previous = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == entry['old']
    return previous


def _before_typed(name, data):
    data = _before_internal(name, data)
    entry = TYPED.get(name.replace('\\', '/'))
    if entry is None or hashlib.sha256(data).hexdigest() != entry['new']:
        return data
    previous = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == entry['old']
    return previous


def _before_simplification(name, data):
    entry = SIMPLIFICATION.get(name.replace('\\', '/'))
    if entry is None or hashlib.sha256(data).hexdigest() != entry['new']:
        return data
    previous = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == entry['old']
    return previous


def _before_reason_diagnostics(name, data):
    entry = DIAGNOSTICS.get(name.replace('\\', '/'))
    if entry is None or hashlib.sha256(data).hexdigest() != entry['new']:
        return data
    previous = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == entry['old']
    return previous


def before_contract_repair(name, data):
    data = _before_reason_diagnostics(name, _before_simplification(name, _before_typed(name, data)))
    entry = DELTA.get(name.replace('\\', '/'))
    if entry is None or hashlib.sha256(data).hexdigest() != entry['new']:
        # Do not hide unknown edits. Earlier static comparison stages can pass
        # already-normalized bytes; the raw inventory still pins current bytes.
        return data
    previous = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == entry['old']
    return previous


def inventory_before_contract_repair(values):
    from writing_gpt55_preservation_support import inventory_before_gpt55
    values=inventory_before_gpt55(values)
    result = {}
    for name, digest in values.items():
        if name in INTERNAL_ADDED:
            assert digest.lower() == INTERNAL_ADDED[name]
            continue
        internal = INTERNAL.get(name.replace('\\', '/'))
        if internal and digest.lower() == internal['new']:
            digest = internal['old'].upper() if digest.isupper() else internal['old']
        if name in TYPED_ADDED:
            assert digest.lower() == TYPED_ADDED[name]
            continue
        typed = TYPED.get(name.replace('\\', '/'))
        if typed and digest.lower() == typed['new']:
            digest = typed['old'].upper() if digest.isupper() else typed['old']
        derived = SIMPLIFICATION.get(name.replace('\\', '/'))
        if derived and digest.lower() == derived['new']:
            digest = derived['old'].upper() if digest.isupper() else derived['old']
        observation = DIAGNOSTICS.get(name.replace('\\', '/'))
        if observation and digest.lower() == observation['new']:
            digest = observation['old'].upper() if digest.isupper() else observation['old']
        entry = DELTA.get(name.replace('\\', '/'))
        if entry and digest.lower() == entry['new']:
            digest = entry['old'].upper() if digest.isupper() else entry['old']
        result[name] = digest
    return result


def verify_current_contract_repair(root):
    """Raw-file check: any changed, missing or corrupted approved file fails."""
    from writing_gpt55_preservation_support import before_gpt55,verify as verify_gpt55
    verify_gpt55(Path(root))
    for name, entry in DELTA.items():
        expected = INTERNAL.get(name, TYPED.get(name, SIMPLIFICATION.get(name, DIAGNOSTICS.get(name, entry))))['new']
        assert hashlib.sha256(before_gpt55(name,(Path(root) / name).read_bytes())).hexdigest() == expected, name

    for name, entry in TYPED.items():
        assert hashlib.sha256(before_gpt55(name,(Path(root) / name).read_bytes())).hexdigest() == INTERNAL.get(name, entry)['new'], name
    for name, digest in TYPED_ADDED.items():
        assert hashlib.sha256((Path(root) / name).read_bytes()).hexdigest() == digest, name
    for name, digest in INTERNAL_ADDED.items():
        assert hashlib.sha256((Path(root) / name).read_bytes()).hexdigest() == digest, name
