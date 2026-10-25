"""Exact source-only reversal for old preservation assertions, never behavior."""
import base64
import hashlib
import json
from pathlib import Path
import zlib
import copy
from generalization_remediation_test_support import EVIDENCE, before_remediation, before_remediation_inventory

ROOT=Path(__file__).resolve().parents[2]
MANIFEST=json.loads(Path(__file__).with_name('architecture_repair_preservation.json').read_text())
HISTORICAL_MANIFEST=copy.deepcopy(MANIFEST)
# Extend the current inventory view without rewriting the historical evidence.
for name,item in EVIDENCE['changes'].items():
    if name in MANIFEST['changes']:MANIFEST['changes'][name]['new']=item['new']
    elif name in MANIFEST['added']:MANIFEST['added'][name]=item['new']
    else:MANIFEST['changes'][name]=copy.deepcopy(item)
MANIFEST['added'].update(EVIDENCE['added'])
from writing_v3_test_support import EVIDENCE as V3_EVIDENCE
for name,item in V3_EVIDENCE['changes'].items():
    if name in MANIFEST['changes']:MANIFEST['changes'][name]['new']=item['new']
    elif name in MANIFEST['added']:MANIFEST['added'][name]=item['new']
    else:MANIFEST['changes'][name]=copy.deepcopy(item)
MANIFEST['added'].update(V3_EVIDENCE['added'])


def before_architecture(name,data):
    data=before_remediation(name,data)
    item=HISTORICAL_MANIFEST['changes'].get(name.replace('\\','/'))
    if not item or hashlib.sha256(data).hexdigest()!=item['new']:return data
    old=zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==item['old']
    return old


def before_architecture_inventory(inventory):
    inventory=before_remediation_inventory(inventory)
    return {name:HISTORICAL_MANIFEST['changes'][name]['old'] if name in HISTORICAL_MANIFEST['changes'] and digest==HISTORICAL_MANIFEST['changes'][name]['new'] else digest
            for name,digest in inventory.items() if not (name in HISTORICAL_MANIFEST['added'] and digest==HISTORICAL_MANIFEST['added'][name])}


def before_architecture_task_prompt(request):
    """Reverse only the two approved task-policy literals for old comparisons."""
    import ast
    import copy
    name='backend/app/services/speaking_semantics.py';raw=(ROOT/name).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==MANIFEST['changes'][name]['new']
    old=ast.parse(before_architecture(name,raw));new=ast.parse(raw)
    from speaking_phase1_test_support import task_prompt_before_phase1
    result=task_prompt_before_phase1(request)
    for prefix in (' Judge answerability strictly',' For visible_context_sufficient'):
        literal=lambda tree:next(n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith(prefix))
        previous,current=literal(old),literal(new)
        assert result['messages'][0]['content'].count(current)==1
        result['messages'][0]['content']=result['messages'][0]['content'].replace(current,previous,1)
    return result
