"""Exact v3 source delta for historical source assertions, never execution."""
import base64
import hashlib
import json
from pathlib import Path
import zlib
ROOT=Path(__file__).resolve().parents[2]
EVIDENCE=json.loads(Path(__file__).with_name('writing_v3_preservation.json').read_text())
# Extend only the current inventory/source view for the separately tested
# History consumer repair. Never rewrite historical evidence or execute it.
HISTORY=json.loads(Path(__file__).with_name('writing_history_preservation.json').read_text())
EVIDENCE['changes'].update(HISTORY['changes'])
TRANSPORT=json.loads(Path(__file__).with_name('writing_transport_preservation.json').read_text())
for name,item in TRANSPORT['changes'].items():
    if name in EVIDENCE['added']:EVIDENCE['added'][name]=item['new']
    else:raise AssertionError('Unexpected transport preservation scope')
EVIDENCE['added'].update(TRANSPORT['added'])
# Separately evidenced one-phrase JSON-mode repair. Keep all historical
# manifests intact and require its exact pre-repair hash before overlaying.
JSON_MODE=json.loads(Path(__file__).with_name('writing_json_mode_preservation.json').read_text())
for name,item in JSON_MODE['changes'].items():
    if name!='backend/app/services/writing_task.py' or EVIDENCE['added'].get(name)!=item['old']:
        raise AssertionError('Unexpected JSON-mode preservation scope')
    EVIDENCE['added'][name]=item['new']

ENVELOPE=json.loads(Path(__file__).with_name('writing_envelope_preservation.json').read_text())
for name,item in ENVELOPE['changes'].items():
    if name not in ('backend/app/services/writing_task.py','backend/app/core/writing_generation_diagnostics.py') or EVIDENCE['added'].get(name)!=item['old']:
        raise AssertionError('Unexpected Writing envelope diagnostic scope')
    EVIDENCE['added'][name]=item['new']


SOURCE_IDS=json.loads(Path(__file__).with_name('writing_source_id_preservation.json').read_text())
for name,item in SOURCE_IDS['changes'].items():
    if name not in ('backend/app/services/writing_task.py','backend/app/services/writing_source.py',
                    'backend/app/core/writing_generation_diagnostics.py'):
        raise AssertionError('Unexpected Writing source-ID preservation scope')
    if name in EVIDENCE['added']:
        assert EVIDENCE['added'][name]==item['old']
        EVIDENCE['added'][name]=item['new']
    else:
        assert name not in EVIDENCE['changes'] and EVIDENCE['baseline'][name]==item['old']
        EVIDENCE['changes'][name]=item


# Current inventory overlay for the separately tested Evaluation provider repair.
# Historical manifests stay byte-identical; these snapshots are never executed.
EVALUATION_PROVIDER=json.loads(Path(__file__).with_name('writing_evaluation_provider_preservation.json').read_text())
for name,item in EVALUATION_PROVIDER['changes'].items():
    if name not in ('backend/app/services/writing_v3.py','backend/app/core/writing_evaluation_diagnostics.py'):
        raise AssertionError('Unexpected Evaluation provider repair scope')
    if name in EVIDENCE['added']:
        assert EVIDENCE['added'][name]==item['old']
        EVIDENCE['added'][name]=item['new']
    else:
        assert name not in EVIDENCE['changes'] and EVIDENCE['baseline'][name]==item['old']
        EVIDENCE['changes'][name]=item


# Separately tested feedback observations: exact current inventory, historical bytes unchanged.
FEEDBACK_VALIDATION=json.loads(Path(__file__).with_name('writing_feedback_validation_preservation.json').read_text())
for name,item in FEEDBACK_VALIDATION['changes'].items():
    if name not in ('backend/app/services/writing_v3.py','backend/app/core/writing_evaluation_diagnostics.py','backend/app/routes/evaluate.py'):
        raise AssertionError('Unexpected feedback observation scope')
    if name in EVIDENCE['added']:
        assert EVIDENCE['added'][name]==item['old']
        EVIDENCE['added'][name]=item['new']
    elif name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][name]['new']==item['old']
        EVIDENCE['changes'][name]={**EVIDENCE['changes'][name],'new':item['new']}
    else:
        assert EVIDENCE['baseline'][name]==item['old']
        EVIDENCE['changes'][name]=item


# Exact two-file coverage diagnostic delta; never changes historical manifests
# or selects code for execution. Behavior tests use the actual working tree.
COVERAGE_EVIDENCE=json.loads(Path(__file__).with_name('writing_coverage_evidence_preservation.json').read_text())
assert set(COVERAGE_EVIDENCE['changes'])=={'backend/app/services/writing_v3.py','backend/app/core/writing_evaluation_diagnostics.py'}
for name,item in COVERAGE_EVIDENCE['changes'].items():
    if name in EVIDENCE['added']:
        assert EVIDENCE['added'][name]==item['old']
        EVIDENCE['added'][name]=item['new']
    else:
        assert name in EVIDENCE['changes'] and EVIDENCE['changes'][name]['new']==item['old']
        EVIDENCE['changes'][name]={**EVIDENCE['changes'][name],'new':item['new']}


# Scoped prompt/repair change, separately verified against the current SDK
# path. Keep every historical manifest intact; these bytes are static data.
COVERAGE_LENGTH=json.loads(Path(__file__).with_name('writing_coverage_length_preservation.json').read_text())
assert set(COVERAGE_LENGTH['changes'])=={'backend/app/services/writing_v3.py'}
for name,item in COVERAGE_LENGTH['changes'].items():
    if name in EVIDENCE['added']:
        assert EVIDENCE['added'][name]==item['old']
        EVIDENCE['added'][name]=item['new']
    else:
        assert EVIDENCE['changes'][name]['new']==item['old']
        EVIDENCE['changes'][name]={**EVIDENCE['changes'][name],'new':item['new']}


# Separately tested coverage-only wire delta. Historical manifests are unchanged;
# restoring these bytes is exclusively for static comparisons, never execution.
REPRESENTATIVE=json.loads(Path(__file__).with_name('writing_representative_preservation.json').read_text())
assert set(REPRESENTATIVE['changes'])=={'backend/app/services/writing_v3.py'}
assert set(REPRESENTATIVE['added'])=={'backend/app/services/writing_coverage_evidence.py'}
for name,item in REPRESENTATIVE['changes'].items():
    if name in EVIDENCE['added']:
        assert EVIDENCE['added'][name]==item['old']
        EVIDENCE['added'][name]=item['new']
    else:
        assert EVIDENCE['changes'][name]['new']==item['old']
        EVIDENCE['changes'][name]={**EVIDENCE['changes'][name],'new':item['new']}
EVIDENCE['added'].update(REPRESENTATIVE['added'])


ID_DIAGNOSTICS=json.loads(Path(__file__).with_name('writing_evidence_id_diagnostic_preservation.json').read_text())
assert set(ID_DIAGNOSTICS['changes'])=={'backend/app/services/writing_v3.py',
    'backend/app/services/writing_coverage_evidence.py','backend/app/core/writing_evaluation_diagnostics.py'}
for name,item in ID_DIAGNOSTICS['changes'].items():
    if name in EVIDENCE['added']:
        assert EVIDENCE['added'][name]==item['old']
        EVIDENCE['added'][name]=item['new']
    else:
        assert EVIDENCE['changes'][name]['new']==item['old']
        EVIDENCE['changes'][name]={**EVIDENCE['changes'][name],'new':item['new']}


def before_id_diagnostics(name,data):
    """Exact static comparison delta only; never execute historical bytes."""
    item=ID_DIAGNOSTICS['changes'].get(name)
    if not item or hashlib.sha256(data).hexdigest()!=item['new']:return data
    old=zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==item['old']
    return old


def before_representative(name,data):
    data=before_id_diagnostics(name,data)
    item=REPRESENTATIVE['changes'].get(name)
    if not item or hashlib.sha256(data).hexdigest()!=item['new']:return data
    old=zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==item['old']
    return old


def before_coverage_length(name,data):
    """Exact static source comparison only; never execute historical bytes."""
    data=before_representative(name,data)
    item=COVERAGE_LENGTH['changes'].get(name)
    if not item or hashlib.sha256(data).hexdigest()!=item['new']:return data
    old=zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==item['old']
    return old


def before_coverage_evidence(name,data):
    """Exact historical source comparison only; never execute these bytes."""
    data=before_coverage_length(name,data)
    item=COVERAGE_EVIDENCE['changes'].get(name)
    if not item or hashlib.sha256(data).hexdigest()!=item['new']:return data
    old=zlib.decompress(base64.b64decode(item['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==item['old']
    return old


def before_feedback_validation(name,data):
    """Historical source comparison only; never execute restored bytes."""
    data=before_coverage_evidence(name,data)
    entry=FEEDBACK_VALIDATION['changes'].get(name)
    if not entry or hashlib.sha256(data).hexdigest()!=entry['new']:return data
    old=zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(old).hexdigest()==entry['old']
    return old


def before_source_ids(name,data):
    """Historical source assertions only; current code is always executed."""
    entry=SOURCE_IDS['changes'].get(name)
    if not entry or hashlib.sha256(data).hexdigest()!=entry['new']:return data
    previous=zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(previous).hexdigest()==entry['old']
    return previous


def before_envelope(name,data):
    """Historical source assertion only; never used for functional execution."""
    data=before_source_ids(name,data)
    entry=ENVELOPE['changes'].get(name)
    if not entry or hashlib.sha256(data).hexdigest()!=entry['new']:return data
    previous=zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(previous).hexdigest()==entry['old']
    return previous


def before_v3(name,data):
    entry=EVIDENCE['changes'].get(name.replace('\\','/'))
    if not entry or hashlib.sha256(data).hexdigest()!=entry['new']:return data
    before=zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(before).hexdigest()==entry['old']
    return before


def before_v3_inventory(values):
    return {name:EVIDENCE['changes'][name]['old'] if name in EVIDENCE['changes'] and digest==EVIDENCE['changes'][name]['new'] else digest
            for name,digest in values.items() if not (name in EVIDENCE['added'] and digest==EVIDENCE['added'][name])}


# Approved Review v4: exact static delta only. All behavior tests execute current
# production code; the historical manifests above remain byte-identical.
import copy as _copy
from writing_v4_test_support import DELTA as _V4, without_v4 as _without_v4, inventory_without_v4 as _inventory_v4
_PRE_V4_EVIDENCE = _copy.deepcopy(EVIDENCE)
for _name, _item in _V4['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item

EVIDENCE['added'].update(_V4['added'])


def before_v3(name, data):
    data = _without_v4(name, data)
    entry = _PRE_V4_EVIDENCE['changes'].get(name.replace('\\', '/'))
    if not entry or hashlib.sha256(data).hexdigest() != entry['new']:
        return data
    before = zlib.decompress(base64.b64decode(entry['before_zlib']))
    assert hashlib.sha256(before).hexdigest() == entry['old']
    return before


def before_v3_inventory(values):
    values = _inventory_v4(values)
    return {name: _PRE_V4_EVIDENCE['changes'][name]['old'] if name in _PRE_V4_EVIDENCE['changes'] and digest == _PRE_V4_EVIDENCE['changes'][name]['new'] else digest
            for name, digest in values.items() if not (name in _PRE_V4_EVIDENCE['added'] and digest == _PRE_V4_EVIDENCE['added'][name])}


def _v4_static_wrapper(function):
    def compare(name, data):
        return function(name, _without_v4(name, data))
    return compare


for _name in ('before_id_diagnostics', 'before_representative', 'before_coverage_length', 'before_coverage_evidence', 'before_feedback_validation', 'before_source_ids', 'before_envelope'):
    globals()[_name] = _v4_static_wrapper(globals()[_name])

# Current raw inventory includes the separately verified Writing grounding delta.
# All historical manifests stay unchanged; no snapshot is used as executable code.
from writing_grounding_preservation_support import DELTA as _GROUNDING
for _name, _item in _GROUNDING['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item
EVIDENCE['added'].update(_GROUNDING['added'])

# Current inventory overlay for the separately tested substantive-support repair.
# The two original manifests remain unchanged; raw hashes are still compared to
# the actual working tree and functional tests never execute historical bytes.
from writing_substantive_preservation_support import DELTA as _SUBSTANTIVE
assert set(_SUBSTANTIVE) == {'backend/app/services/writing_task.py', 'backend/app/services/writing_generation_support.py'}
for _name, _item in _SUBSTANTIVE.items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Current raw inventory for the observation-only delta; all old manifests remain
# byte-identical and every functional test runs actual current production code.
from writing_grounding_diagnostics_preservation_support import DELTA as _GROUNDING_DIAGNOSTICS
assert set(_GROUNDING_DIAGNOSTICS) == {'backend/app/services/writing_generation_support.py', 'backend/app/core/writing_generation_diagnostics.py'}
for _name, _item in _GROUNDING_DIAGNOSTICS.items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Separately approved contract/nominal-grammar delta. Pin actual current bytes
# while all older manifests and their source/AST comparisons remain intact.
from writing_v4_contract_repair_test_support import DELTA as _CONTRACT_REPAIR
for _name, _item in _CONTRACT_REPAIR.items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item

# Observation-only v4 reason context; old manifests and predicates are intact.
from writing_v4_contract_repair_test_support import DIAGNOSTICS as _REASON_DIAGNOSTICS
for _name, _item in _REASON_DIAGNOSTICS.items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Approved internal transport simplification; historical durable rules unchanged.
from writing_v4_contract_repair_test_support import SIMPLIFICATION as _DERIVED_EXPLANATIONS
for _name, _item in _DERIVED_EXPLANATIONS.items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Approved typed wire and observation delta, exact pins only; no old manifests rewritten.
from writing_v4_contract_repair_test_support import TYPED as _TYPED, TYPED_ADDED as _TYPED_ADDED
for _name, _item in _TYPED.items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    else:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
for _name, _digest in _TYPED_ADDED.items():
    assert _name not in EVIDENCE['added']
    EVIDENCE['added'][_name] = _digest

# Exact current internal-transport delta; historical snapshots remain data only.
from writing_v4_contract_repair_test_support import INTERNAL as _INTERNAL, INTERNAL_ADDED as _INTERNAL_ADDED
for _name, _item in _INTERNAL.items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']
for _name, _digest in _INTERNAL_ADDED.items():
    assert _name not in EVIDENCE['added']
    EVIDENCE['added'][_name] = _digest

# Approved AI-first dispatch/presentation delta; historical bytes remain data.
from writing_ai_first_test_support import DELTA as _AI_FIRST
for _name, _item in _AI_FIRST['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item
EVIDENCE['added'].update(_AI_FIRST['added'])

# Policy revision 2 is a separate exact delta; the initial AI-first manifest
# and all historical source data remain unchanged.
from writing_ai_first_policy_test_support import DELTA as _AI_POLICY
for _name, _item in _AI_POLICY['changes'].items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']
EVIDENCE['added'].update(_AI_POLICY['added'])

# New prompt/presentation delta only; preserve all historical manifests.
from writing_feedback_experience_test_support import DELTA as _FEEDBACK_EXPERIENCE
for _name, _item in _FEEDBACK_EXPERIENCE['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item

# Exact generalizable prompt/goal delta; prior manifests remain unchanged.
from writing_feedback_generalization_preservation_support import DELTA as _GENERAL_FEEDBACK
for _name, _item in _GENERAL_FEEDBACK['changes'].items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Exact presentation-only safeguard delta; prior manifests stay immutable.
from writing_feedback_safeguards_preservation_support import DELTA as _FEEDBACK_SAFEGUARDS
for _name, _item in _FEEDBACK_SAFEGUARDS['changes'].items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Speaking Phase 1: extend only exact source/inventory comparisons. Writing
# implementation and every historical evidence manifest remain unchanged.
from speaking_phase1_test_support import DELTA as _SPEAKING_PHASE1, before_phase1 as _before_phase1, inventory_before_phase1 as _inventory_phase1
for _name, _item in _SPEAKING_PHASE1['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item
_before_v3_pre_speaking_phase1 = before_v3
_inventory_v3_pre_speaking_phase1 = before_v3_inventory
def before_v3(name, data):
    return _before_v3_pre_speaking_phase1(name, _before_phase1(name, data))
def before_v3_inventory(values):
    return _inventory_v3_pre_speaking_phase1(_inventory_phase1(values))

# Separate exact Phase 3 evidence; historical manifests and behavior tests stay intact.
from speaking_phase3_test_support import DELTA as _SPEAKING_PHASE3, before_phase3 as _before_phase3, inventory_before_phase3 as _inventory_phase3
for _name, _item in _SPEAKING_PHASE3['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item
_before_v3_pre_speaking_phase3 = before_v3
_inventory_v3_pre_speaking_phase3 = before_v3_inventory

def before_v3(name, data):
    return _before_v3_pre_speaking_phase3(name, _before_phase3(name, data))

def before_v3_inventory(values):
    return _inventory_v3_pre_speaking_phase3(_inventory_phase3(values))

# New exact Speaking Generation policy delta; historical snapshots remain intact.
from speaking_normal_flow_test_support import DELTA as _NORMAL_FLOW, before_normal_flow as _before_normal_flow, inventory_before_normal_flow as _inventory_normal_flow
for _name,_item in _NORMAL_FLOW['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name]==_item['old']
        EVIDENCE['added'][_name]=_item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new']==_item['old']
        EVIDENCE['changes'][_name]={**EVIDENCE['changes'][_name],'new':_item['new']}
    else:
        assert EVIDENCE['baseline'][_name]==_item['old']
        EVIDENCE['changes'][_name]=_item
_before_v3_pre_normal_flow=before_v3
_inventory_v3_pre_normal_flow=before_v3_inventory
def before_v3(name,data):
    return _before_v3_pre_normal_flow(name,_before_normal_flow(name,data))
def before_v3_inventory(values):
    return _inventory_v3_pre_normal_flow(_inventory_normal_flow(values))

# Latest approved M1/M2 inventory overlay. The old endpoint must match the
# existing chain exactly; historical manifests and production bytes stay intact.
from writing_evidence_contract_preservation_support import DELTA as _EVIDENCE_CONTRACT
for _name,_item in _EVIDENCE_CONTRACT['changes'].items():
    assert _name == 'backend/app/services/writing_ai_first.py'
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Approved reliability-only endpoint overlay, after the unchanged M1/M2 anchor.
from writing_reliability_preservation_support import DELTA as _RELIABILITY
for _name,_item in _RELIABILITY['changes'].items():
    assert _name == 'backend/app/services/writing_ai_first.py'
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Exact approved NO_ISSUE endpoint; previous historical anchors remain intact.
from writing_no_issue_preservation_support import DELTA as _NO_ISSUE
for _name,_item in _NO_ISSUE['changes'].items():
    assert _name == 'backend/app/services/writing_ai_first.py'
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Exact approved performance-basis endpoint; all earlier anchors retained.
from writing_performance_basis_preservation_support import DELTA as _PERFORMANCE_BASIS
for _name,_item in _PERFORMANCE_BASIS['changes'].items():
    assert _name == 'backend/app/services/writing_ai_first.py'
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Exact approved correction prompt/UI wording; historical anchors stay intact.
from writing_correction_integrity_preservation_support import DELTA as _CORRECTION_INTEGRITY
for _name,_item in _CORRECTION_INTEGRITY['changes'].items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Exact primary-prompt-only A+B delta; no historical manifest is rewritten.
from writing_academic_feedback_preservation_support import DELTA as _ACADEMIC_FEEDBACK
for _name,_item in _ACADEMIC_FEEDBACK['changes'].items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']

# Exact Writing saved-review binding delta; historical manifests remain intact.
from writing_saved_review_preservation_support import DELTA as _SAVED_BINDING, before_binding as _before_binding, inventory_before_binding as _inventory_binding
for _name,_item in _SAVED_BINDING['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item
EVIDENCE['added'].update(_SAVED_BINDING['added'])
_before_v3_pre_binding = before_v3
_inventory_v3_pre_binding = before_v3_inventory
def before_v3(name,data):
    return _before_v3_pre_binding(name,_before_binding(name,data))
def before_v3_inventory(values):
    return _inventory_v3_pre_binding(_inventory_binding(values))

# Approved M3 frontend-only endpoint overlay. Keep all earlier manifest anchors.
from writing_task_validation_preservation_support import DELTA as _M3
for _name,_item in _M3['changes'].items():
    assert EVIDENCE['added'][_name] == _item['old']
    EVIDENCE['added'][_name] = _item['new']
EVIDENCE['added'].update(_M3['added'])

# H1 changes only the shared History page; verify the exact prior endpoint.
from history_identity_preservation_support import DELTA as _H1
for _name,_item in _H1['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item


# Exact approved C1-C3 client delta; all historical endpoints remain anchors.
from writing_api_consistency_preservation_support import DELTA as _C123
for _name,_item in _C123['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name] == _item['old']
        EVIDENCE['added'][_name] = _item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new'] == _item['old']
        EVIDENCE['changes'][_name] = {**EVIDENCE['changes'][_name], 'new': _item['new']}
    else:
        assert EVIDENCE['baseline'][_name] == _item['old']
        EVIDENCE['changes'][_name] = _item

# Native PDF changes only the private generation envelope/source transport.
# Keep historical manifests and the public Review task contract unchanged.
from writing_native_pdf_preservation_support import DELTA as _NATIVE
for _name,_item in _NATIVE['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name]==_item['old']
        EVIDENCE['added'][_name]=_item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new']==_item['old']
        EVIDENCE['changes'][_name]={**EVIDENCE['changes'][_name],'new':_item['new']}
    else:
        assert EVIDENCE['baseline'][_name]==_item['old']
        EVIDENCE['changes'][_name]=_item
EVIDENCE['added'].update(_NATIVE['added'])

# Model/transport-only overlay, independently pinned after native-PDF migration.
from writing_gpt55_preservation_support import DELTA as _GPT55
for _name,_item in _GPT55['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name]==_item['old']
        EVIDENCE['added'][_name]=_item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new']==_item['old']
        EVIDENCE['changes'][_name]={**EVIDENCE['changes'][_name],'new':_item['new']}
    else:
        assert EVIDENCE['baseline'][_name]==_item['old']
        EVIDENCE['changes'][_name]=_item
EVIDENCE['added'].update(_GPT55['added'])

# Student-visible task/context delta, separately pinned; historical manifests unchanged.
from writing_answerability_preservation_support import DELTA as _ANSWERABILITY
for _name,_item in _ANSWERABILITY['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name]==_item['old']
        EVIDENCE['added'][_name]=_item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new']==_item['old']
        EVIDENCE['changes'][_name]={**EVIDENCE['changes'][_name],'new':_item['new']}
    else:
        assert EVIDENCE['baseline'][_name]==_item['old']
        EVIDENCE['changes'][_name]=_item
EVIDENCE['added'].update(_ANSWERABILITY['added'])

# Exact diagnostic-only generalization repair; no historical manifest edits.
from writing_generalization_preservation_support import NAME as _GEN_NAME, OLD as _GEN_OLD, NEW as _GEN_NEW
assert EVIDENCE['added'][_GEN_NAME]==_GEN_OLD
EVIDENCE['added'][_GEN_NAME]=_GEN_NEW

# Approved Speaking transport delta: current inventory only, no historical edits.
from speaking_native_preservation_support import DELTA as _SPEAKING_NATIVE
for _name,_item in _SPEAKING_NATIVE['changes'].items():
    if _name in EVIDENCE['added']:
        assert EVIDENCE['added'][_name]==_item['old'],_name
        EVIDENCE['added'][_name]=_item['new']
    elif _name in EVIDENCE['changes']:
        assert EVIDENCE['changes'][_name]['new']==_item['old'],_name
        EVIDENCE['changes'][_name]={**EVIDENCE['changes'][_name],'new':_item['new']}
    else:
        assert EVIDENCE['baseline'][_name]==_item['old'],_name
        EVIDENCE['changes'][_name]=_item
EVIDENCE['added'].update(_SPEAKING_NATIVE['added'])

# Exact authenticated Speaking pilot routes; comparison inventory only.
# Historical snapshots and executable Writing source remain unchanged.
from speaking_pilot_preservation_support import NAME as _PILOT_NAME, OLD as _PILOT_OLD, NEW as _PILOT_NEW, ADDED as _PILOT_ADDED, DELTA as _PILOT
assert _PILOT_NAME not in EVIDENCE['changes'] and EVIDENCE['baseline'][_PILOT_NAME]==_PILOT_OLD
EVIDENCE['changes'][_PILOT_NAME]={'old':_PILOT_OLD,'new':_PILOT_NEW,'before_zlib':_PILOT['before_zlib']}
assert not set(_PILOT_ADDED)&(set(EVIDENCE['baseline'])|set(EVIDENCE['added']))
EVIDENCE['added'].update(_PILOT_ADDED)
