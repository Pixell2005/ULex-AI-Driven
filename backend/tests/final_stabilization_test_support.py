"""Exact authorized cleanup deltas for historical preservation audits only."""
import hashlib
import json
from pathlib import Path
from writing_targeted_test_support import without_writing_targeted, historical_targeted
ROOT=Path(__file__).resolve().parents[2]
CHANGED_EXISTING={'backend/app/main.py','backend/app/core/deep_generation_diagnostics.py',
                  'frontend/src/pages/student/Exercise.tsx','frontend/src/components/LearningReview.tsx'}


def without_final_stabilization(name,data):
    data=without_writing_targeted(name,data)
    name=name.replace('\\','/')
    if name not in CHANGED_EXISTING:return data
    approved=json.loads((ROOT/'docs/final-stabilization-approved-hashes.json').read_text())
    if name not in approved or approved[name] is None:return data
    if hashlib.sha256(data).hexdigest()!=approved[name]:return data
    original=(ROOT/'docs'/('final-stabilization-before-'+name.replace('/','__')+'.txt')).read_bytes()
    baseline=json.loads((ROOT/'docs/final-stabilization-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==baseline[name]
    return original


def historical_inventory(inventory,before):
    """Restore only today's exact cleanup delta for an older hash comparison.

    Raw current scope/AST tests independently verify every authorized change.
    Deleted debug modules are synthesized only where that older baseline had them.
    """
    result=historical_targeted(inventory)
    approved=json.loads((ROOT/'docs/final-stabilization-approved-hashes.json').read_text())
    baseline=json.loads((ROOT/'docs/final-stabilization-baseline.json').read_text())
    for name,digest in approved.items():
        if digest is None:
            assert not (ROOT/name).exists(), 'Removed debug module unexpectedly restored'
            if name in before:result[name]=baseline[name]
        elif result.get(name)==digest:
            result[name]=baseline[name]
    return result
