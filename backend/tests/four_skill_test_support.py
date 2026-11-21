"""Reverse only exact authorized deltas for historical snapshot tests.

Raw current inventory and functional behavior are checked independently.
No provider function or functional assertion is patched by this adapter.
"""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = json.loads((Path(__file__).with_name('four_skill_preservation.json')).read_text())
CHANGES = EVIDENCE['changes']


def before_four_skill(name, data):
    from architecture_repair_test_support import before_architecture
    data = before_architecture(name, data)
    item = CHANGES.get(name.replace('\\', '/'))
    if not item or hashlib.sha256(data).hexdigest() != item['new']:
        return data
    text = data.decode().replace('\r\n', '\n')
    for current, previous in item['chunks']:
        assert text.count(current) == 1, 'Four-skill delta is not exact'
        text = text.replace(current, previous, 1)
    result = (text.replace('\n', '\r\n') if item['crlf'] else text).encode()
    assert hashlib.sha256(result).hexdigest() == item['old']
    return result


def before_four_skill_inventory(inventory):
    from architecture_repair_test_support import before_architecture_inventory
    inventory = before_architecture_inventory(inventory)
    return {name: CHANGES[name]['old'] if name in CHANGES and value == CHANGES[name]['new'] else value
            for name, value in inventory.items()}


def before_four_skill_prompt(request):
    # Extract the exact new literal suffix from the reviewed source delta;
    # remove only that suffix when comparing older byte-for-byte requests.
    import ast
    name = 'backend/app/services/speaking_semantics.py'
    from architecture_repair_test_support import before_architecture
    raw = before_architecture(name, (ROOT / name).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == CHANGES[name]['new']
    tree = ast.parse(raw)
    suffixes = [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)
                and isinstance(node.value, str) and node.value.startswith(' VERDICT_CONSISTENCY:')]
    assert len(suffixes) == 1
    result = copy.deepcopy(request)
    content = result['messages'][0]['content']
    if content.endswith(suffixes[0]):
        result['messages'][0]['content'] = content[:-len(suffixes[0])]
    return result
