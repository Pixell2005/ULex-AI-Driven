"""Exact Speaking-only comparison delta. Never substitute historical runtime code."""
import ast
import base64
import copy
import hashlib
import json
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve().parents[2]
DELTA = json.loads(Path(__file__).with_name('speaking_phase1_preservation.json').read_text())
assert set(DELTA['changes']) == {'backend/app/services/' + n + '.py' for n in (
    'speaking_generation', 'speaking_source', 'speaking_task', 'speaking_semantics')}
assert not DELTA['added']


def before_phase1(name, data):
    from speaking_normal_flow_test_support import before_normal_flow
    data=before_normal_flow(name,data)
    row = DELTA['changes'].get(name.replace('\\', '/'))
    if not row or hashlib.sha256(data).hexdigest() != row['new']:
        return data
    old = zlib.decompress(base64.b64decode(row['before_zlib']))
    assert hashlib.sha256(old).hexdigest() == row['old']
    return old


def inventory_before_phase1(values):
    from speaking_normal_flow_test_support import inventory_before_normal_flow
    values=inventory_before_normal_flow(values)
    result = dict(values)
    for name, digest in values.items():
        row = DELTA['changes'].get(name)
        if row and digest.lower() == row['new']:
            result[name] = row['old'].upper() if digest.isupper() else row['old']
    return result


def task_prompt_before_phase1(request):
    """Remove only the independently tested task-only literal in old comparisons."""
    name = 'backend/app/services/speaking_semantics.py'
    from speaking_normal_flow_test_support import before_normal_flow,task_prompt_before_normal_flow
    raw = before_normal_flow(name,(ROOT / name).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == DELTA['changes'][name]['new']
    literals = [n.value for n in ast.walk(ast.parse(raw)) if isinstance(n, ast.Constant)
                and isinstance(n.value, str) and n.value.startswith(' TASK_ANSWERABILITY_CONTRACT:')]
    assert len(literals) == 1
    result = task_prompt_before_normal_flow(request)
    content = result['messages'][0]['content']
    assert content.count(literals[0]) == 1
    result['messages'][0]['content'] = content.replace(literals[0], '', 1)
    return result


def verify():
    from speaking_normal_flow_test_support import before_normal_flow
    for name, row in DELTA['changes'].items():
        assert hashlib.sha256(before_normal_flow(name,(ROOT / name).read_bytes())).hexdigest() == row['new'], name
