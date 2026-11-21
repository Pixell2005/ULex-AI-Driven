"""Exact approved M1/M2 delta for static comparisons; never runtime source.

Both endpoints and the reviewed diff are pinned independently of the manifest.
Unknown bytes/digests are returned unchanged so the caller's original assertions
still detect them. Historical manifests are never written or reinterpreted.
"""
import base64
import difflib
import hashlib
import json
from pathlib import Path
import zlib
from writing_reliability_preservation_support import (
    before_reliability, inventory_before_reliability, verify as verify_reliability)

TARGET = 'backend/app/services/writing_ai_first.py'
OLD = 'cd3ee43dad6c22b7314fde90f0ed3fa5853452953477fce2c6f749786a5b6113'
NEW = '96e97c15ae6ffdb348a596779d1be95283f3cd153793e50aeac30086261c09ed'
DIFF = '08de231e3fee406df62b5b610096fe8ce8ec7c505c94412dc1f2cfe5d5174c43'
DELTA = json.loads(Path(__file__).with_name('writing_evidence_contract_repair_preservation.json').read_text())
assert set(DELTA) == {'changes', 'added', 'approved_diff_sha256'}
assert set(DELTA['changes']) == {TARGET} and not DELTA['added']
assert DELTA['approved_diff_sha256'] == DIFF
assert set(DELTA['changes'][TARGET]) == {'old', 'new', 'before_zlib'}
assert (DELTA['changes'][TARGET]['old'], DELTA['changes'][TARGET]['new']) == (OLD, NEW)


def previous_bytes():
    previous = zlib.decompress(base64.b64decode(DELTA['changes'][TARGET]['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == OLD
    return previous


def before_evidence_contract(name, data):
    data = before_reliability(name, data)
    if name.replace('\\', '/') != TARGET or hashlib.sha256(data).hexdigest() != NEW:
        return data
    return previous_bytes()


def inventory_before_evidence_contract(values):
    values = inventory_before_reliability(values)
    result = dict(values)
    for name, digest in values.items():
        if name.replace('\\', '/') == TARGET and digest.lower() == NEW:
            result[name] = OLD.upper() if digest.isupper() else OLD
    return result


def verify(root):
    verify_reliability(root)
    current = before_reliability(TARGET, (root / TARGET).read_bytes())
    assert hashlib.sha256(current).hexdigest() == NEW, TARGET
    previous = previous_bytes()
    diff = ''.join(difflib.unified_diff(previous.decode().splitlines(keepends=True),
        current.decode().splitlines(keepends=True), fromfile='approved-pre-M1M2', tofile='approved-post-M1M2'))
    assert hashlib.sha256(diff.encode()).hexdigest() == DIFF
