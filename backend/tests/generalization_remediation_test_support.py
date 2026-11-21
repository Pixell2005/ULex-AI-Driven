"""Exact source-only delta reversal for historical preservation assertions.

Never used by production or functional test execution. The original manifests
and their compressed evidence stay unchanged. Current raw inventory and actual
behavior are separately tested in test_generalization_remediation.
"""
import base64
import hashlib
import json
from pathlib import Path
import zlib
from writing_v3_test_support import before_v3,before_v3_inventory

ROOT=Path(__file__).resolve().parents[2]
EVIDENCE=json.loads(Path(__file__).with_name('generalization_remediation_preservation.json').read_text())


def before_remediation(name,data):
    data=before_v3(name,data)
    item=EVIDENCE['changes'].get(name.replace('\\','/'))
    if not item or hashlib.sha256(data).hexdigest()!=item['new']:return data
    old=zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==item['old']
    return old


def before_remediation_inventory(inventory):
    inventory=before_v3_inventory(inventory)
    return {name:EVIDENCE['changes'][name]['old'] if name in EVIDENCE['changes'] and digest==EVIDENCE['changes'][name]['new'] else digest
            for name,digest in inventory.items() if not (name in EVIDENCE['added'] and digest==EVIDENCE['added'][name])}
