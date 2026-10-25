"""Exact approved performance-basis-only delta; historical comparison anchors stay intact."""
import base64
import difflib
import hashlib
import json
from pathlib import Path
import zlib

from writing_correction_integrity_preservation_support import before_correction, inventory_before_correction, verify as verify_correction

TARGET = 'backend/app/services/writing_ai_first.py'
OLD = '6888c5731f337ad61781f8cb8ce8286b85502694680a40f0c4d9358d792c7d15'
NEW = 'ef2227a0ef89ba99d9ec0974913649e14a989b230a9e9e4fa5da55dccbac8ee6'
DIFF = 'ee9c4bf7416e72b9f15bb6600ba21d7696d96ce9fef45bd5bbd31f8e0db47c73'
DELTA = json.loads(Path(__file__).with_name('writing_performance_basis_preservation.json').read_text())
assert set(DELTA) == {'changes', 'added', 'approved_diff_sha256'}
assert set(DELTA['changes']) == {TARGET} and not DELTA['added']
assert DELTA['approved_diff_sha256'] == DIFF
assert set(DELTA['changes'][TARGET]) == {'old', 'new', 'before_zlib'}
assert (DELTA['changes'][TARGET]['old'], DELTA['changes'][TARGET]['new']) == (OLD, NEW)


def previous_bytes():
    old = zlib.decompress(base64.b64decode(DELTA['changes'][TARGET]['before_zlib']))
    assert hashlib.sha256(old).hexdigest() == OLD
    return old


def before_performance_basis(name, data):
    data = before_correction(name, data)
    if name.replace('\\', '/') != TARGET or hashlib.sha256(data).hexdigest() != NEW:return data
    return previous_bytes()


def inventory_before_performance_basis(values):
    values = inventory_before_correction(values)
    result = dict(values)
    for name, digest in values.items():
        if name.replace('\\', '/') == TARGET and digest.lower() == NEW:
            result[name] = OLD.upper() if digest.isupper() else OLD
    return result


def verify(root):
    verify_correction(root)
    current = before_correction(TARGET, (root / TARGET).read_bytes())
    assert hashlib.sha256(current).hexdigest() == NEW, TARGET
    diff = ''.join(difflib.unified_diff(previous_bytes().decode().splitlines(keepends=True),
        current.decode().splitlines(keepends=True), fromfile='approved-pre-performance-basis',
        tofile='approved-post-performance-basis'))
    assert hashlib.sha256(diff.encode()).hexdigest() == DIFF
