"""Exact approved recovery-only delta; historical comparison anchors stay intact."""
import base64
import difflib
import hashlib
import json
from pathlib import Path
import zlib

from writing_no_issue_preservation_support import before_no_issue, inventory_before_no_issue, verify as verify_no_issue

TARGET = 'backend/app/services/writing_ai_first.py'
OLD = '96e97c15ae6ffdb348a596779d1be95283f3cd153793e50aeac30086261c09ed'
NEW = '03ed73fdbfbfae05c2bc945a00c95146931d66d3ab8edc71ceff91f8b9246e54'
DIFF = '6b1d8c076fd574ea3f4c1889b1a60cdb3ec075d5382fb319f6499d24f4a8465f'
DELTA = json.loads(Path(__file__).with_name('writing_reliability_recovery_preservation.json').read_text())
assert set(DELTA) == {'changes', 'added', 'approved_diff_sha256'}
assert set(DELTA['changes']) == {TARGET} and not DELTA['added']
assert DELTA['approved_diff_sha256'] == DIFF
assert set(DELTA['changes'][TARGET]) == {'old', 'new', 'before_zlib'}
assert (DELTA['changes'][TARGET]['old'], DELTA['changes'][TARGET]['new']) == (OLD, NEW)


def previous_bytes():
    old = zlib.decompress(base64.b64decode(DELTA['changes'][TARGET]['before_zlib']))
    assert hashlib.sha256(old).hexdigest() == OLD
    return old


def before_reliability(name, data):
    data = before_no_issue(name, data)
    if name.replace('\\', '/') != TARGET or hashlib.sha256(data).hexdigest() != NEW:return data
    return previous_bytes()


def inventory_before_reliability(values):
    values = inventory_before_no_issue(values)
    result = dict(values)
    for name, digest in values.items():
        if name.replace('\\', '/') == TARGET and digest.lower() == NEW:
            result[name] = OLD.upper() if digest.isupper() else OLD
    return result


def verify(root):
    verify_no_issue(root)
    current = before_no_issue(TARGET, (root / TARGET).read_bytes())
    assert hashlib.sha256(current).hexdigest() == NEW, TARGET
    diff = ''.join(difflib.unified_diff(previous_bytes().decode().splitlines(keepends=True),
        current.decode().splitlines(keepends=True), fromfile='approved-pre-reliability-phase2',
        tofile='approved-post-reliability-phase2'))
    assert hashlib.sha256(diff.encode()).hexdigest() == DIFF
