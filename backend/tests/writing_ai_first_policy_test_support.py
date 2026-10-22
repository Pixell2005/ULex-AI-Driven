"""Hash-pinned policy delta for static comparisons, never runtime code."""
import base64
import hashlib
import json
import zlib
from pathlib import Path
from writing_feedback_experience_test_support import before_feedback, inventory_before_feedback, verify as verify_feedback

DELTA = json.loads(Path(__file__).with_name('writing_ai_first_policy_preservation.json').read_text())
assert set(DELTA['changes']) == {'backend/app/services/writing_ai_first.py',
    'frontend/src/lib/writing-ai-first.ts', 'frontend/src/components/WritingReviewAIFirst.tsx'}
assert set(DELTA['added']) == {'backend/app/services/writing_ai_first_policy.json'}


def before_policy(name, data):
    data = before_feedback(name, data)
    item = DELTA['changes'].get(name.replace('\\', '/'))
    if not item or hashlib.sha256(data).hexdigest() != item['new']:
        return data
    previous = zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == item['old']
    return previous


def inventory_before_policy(values):
    values = inventory_before_feedback(values)
    result = {}
    for name, digest in values.items():
        if name in DELTA['added']:
            assert digest.lower() == DELTA['added'][name], name
            continue
        item = DELTA['changes'].get(name)
        if item and digest.lower() == item['new']:
            digest = item['old'].upper() if digest.isupper() else item['old']
        result[name] = digest
    return result


def verify(root):
    verify_feedback(root)
    for name, item in DELTA['changes'].items():
        assert hashlib.sha256(before_feedback(name, (root/name).read_bytes())).hexdigest() == item['new'], name
    for name, expected in DELTA['added'].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == expected, name
