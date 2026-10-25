"""Exact static comparison layer only. Never run historical source bytes."""
import base64
import hashlib
import json
import zlib
from pathlib import Path
from writing_ai_first_policy_test_support import before_policy, inventory_before_policy, verify as verify_policy

DELTA = json.loads(Path(__file__).with_name('writing_ai_first_preservation.json').read_text())
EXPECTED = {'backend/app/routes/evaluate.py', 'backend/app/services/learning_review.py',
    'frontend/src/lib/backend.ts', 'frontend/src/lib/review.ts',
    'frontend/src/lib/resultExperience.ts', 'frontend/src/components/LearningReview.tsx'}
ADDED = {'backend/app/services/writing_ai_first.py', 'frontend/src/lib/writing-ai-first.ts',
         'frontend/src/components/WritingReviewAIFirst.tsx'}
assert set(DELTA['changes']) == EXPECTED and set(DELTA['added']) == ADDED


def before_ai_first(name, data):
    from speaking_phase3_test_support import before_phase3
    data = before_phase3(name, data)
    data = before_policy(name, data)
    item = DELTA['changes'].get(name.replace('\\', '/'))
    if not item or hashlib.sha256(data).hexdigest() != item['new']:
        return data
    previous = zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(previous).hexdigest() == item['old']
    return previous


def inventory_before_ai_first(values):
    from speaking_phase3_test_support import inventory_before_phase3
    values = inventory_before_phase3(values)
    values = inventory_before_policy(values)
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
    from speaking_phase3_test_support import before_phase3
    verify_policy(root)
    for name, item in DELTA['changes'].items():
        assert hashlib.sha256(before_phase3(name, (root/name).read_bytes())).hexdigest() == item['new'], name
    for name, expected in DELTA['added'].items():
        assert hashlib.sha256(before_policy(name, (root/name).read_bytes())).hexdigest() == expected, name
