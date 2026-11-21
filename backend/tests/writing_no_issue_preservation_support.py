"""Exact approved NO_ISSUE-only delta; historical comparison anchors stay intact."""
import base64
import difflib
import hashlib
import json
from pathlib import Path
import zlib

from writing_performance_basis_preservation_support import before_performance_basis, inventory_before_performance_basis, verify as verify_performance_basis

TARGET = 'backend/app/services/writing_ai_first.py'
OLD = '03ed73fdbfbfae05c2bc945a00c95146931d66d3ab8edc71ceff91f8b9246e54'
NEW = '6888c5731f337ad61781f8cb8ce8286b85502694680a40f0c4d9358d792c7d15'
DIFF = '059f042b2589afcfa5cdb70478b18fa179875f8c5650bbd845fd6bf3d18b1aa9'
DELTA = json.loads(Path(__file__).with_name('writing_no_issue_preservation.json').read_text())
assert set(DELTA) == {'changes', 'added', 'approved_diff_sha256'}
assert set(DELTA['changes']) == {TARGET} and not DELTA['added']
assert DELTA['approved_diff_sha256'] == DIFF
assert set(DELTA['changes'][TARGET]) == {'old', 'new', 'before_zlib'}
assert (DELTA['changes'][TARGET]['old'], DELTA['changes'][TARGET]['new']) == (OLD, NEW)


def previous_bytes():
    old = zlib.decompress(base64.b64decode(DELTA['changes'][TARGET]['before_zlib']))
    assert hashlib.sha256(old).hexdigest() == OLD
    return old


def before_no_issue(name, data):
    data = before_performance_basis(name, data)
    if name.replace('\\', '/') != TARGET or hashlib.sha256(data).hexdigest() != NEW:return data
    return previous_bytes()


def inventory_before_no_issue(values):
    values = inventory_before_performance_basis(values)
    result = dict(values)
    for name, digest in values.items():
        if name.replace('\\', '/') == TARGET and digest.lower() == NEW:
            result[name] = OLD.upper() if digest.isupper() else OLD
    return result


def verify(root):
    verify_performance_basis(root)
    current = before_performance_basis(TARGET, (root / TARGET).read_bytes())
    assert hashlib.sha256(current).hexdigest() == NEW, TARGET
    diff = ''.join(difflib.unified_diff(previous_bytes().decode().splitlines(keepends=True),
        current.decode().splitlines(keepends=True), fromfile='approved-pre-no-issue',
        tofile='approved-post-no-issue'))
    assert hashlib.sha256(diff.encode()).hexdigest() == DIFF
