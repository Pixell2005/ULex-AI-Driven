"""Listening-only aggregate metadata. Never store provider text or reasoning."""
from app.core import generation_diagnostics as diag
from app.core.deep_generation_diagnostics import harmless

REJECTIONS = frozenset('LISTENING_SEMANTIC_UNSUPPORTED LISTENING_SEMANTIC_CONTRADICTED LISTENING_TYPE_INCOMPATIBLE LISTENING_NON_UNIQUE_ANSWER LISTENING_KEY_MISMATCH LISTENING_INVALID_SEMANTIC_RELATIONSHIP'.split())
BATCH_FAILURES = frozenset('TRANSPORT ENVELOPE REFUSAL JSON MAPPING SCHEMA'.split())
TYPES = frozenset('detail main_idea vocabulary sequence purpose cause_effect inference interpretation implication'.split())


@harmless
def note(**fields):
    trace = diag._current.get()
    if trace is None: return
    record = trace.data.setdefault('listening_semantics', {})
    for key, value in fields.items():
        if key == 'semantic_verifier_called' and type(value) is bool:
            record[key] = value
        elif key in ('candidate_count_verified', 'candidate_count_accepted', 'candidate_count_rejected') and type(value) is int:
            record[key] = max(0, min(20, value))
        elif key == 'retained_blueprint_types_after_verification' and isinstance(value, list):
            record[key] = [kind for kind in value[:9] if type(kind) is str and kind in TYPES]
        elif key == 'rejections' and isinstance(value, dict):
            record[key] = {reason: max(0, min(20, count)) for reason, count in value.items()
                           if type(reason) is str and reason in REJECTIONS and type(count) is int}
        elif key == 'batch_failure' and type(value) is str and value in BATCH_FAILURES:
            record[key] = value


@harmless
def started():
    trace = diag._current.get()
    if trace is not None: trace.data['provider_call_count'] += 1
    note(semantic_verifier_called=True, candidate_count_verified=0,
         candidate_count_accepted=0, candidate_count_rejected=0,
         retained_blueprint_types_after_verification=[], rejections={})
