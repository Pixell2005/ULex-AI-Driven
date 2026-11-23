"""Reading-only bounded metadata in the existing request trace; never private text."""
from app.core import generation_diagnostics as diag
from app.core.generation_failures import GENERATION_FAILURE_MESSAGES, GenerationRejected

CHECKS = frozenset('pdf_support passage_accurate visible_answerability unique_keys distractors_valid cefr_suitable reading_suitable clear_distinct_questions explanations_supported QUESTION_UNSUPPORTED QUESTION_UNANSWERABLE'.split())
REVIEW_CODES = frozenset(('SEMANTIC_REVIEW_' + name) for name in (
    'MISSING_EXPLANATION', 'EXPLANATION_TOO_LONG', 'WRONG_OPTION_COUNT', 'DUPLICATE_OPTION_INDEX',
    'INVALID_OPTION_STATUS', 'CORRECT_OPTION_NOT_SUPPORTED', 'MULTIPLE_SUPPORTED_OPTIONS',
    'MISSING_DISTRACTOR_EXPLANATION', 'TYPE_INCOMPATIBLE', 'METADATA_MALFORMED',
    'PROHIBITED_TEXT', 'GENERIC_EXPLANATION', 'PROVENANCE_INVALID'))
MESSAGES = {
    'Invalid Reading content.': 'CONTENT_INVALID',
    'Reading passage ends abruptly at the character limit.': 'PASSAGE_END_INCOMPLETE',
    'Invalid Reading question count.': 'QUESTION_COUNT_INVALID',
    'Invalid Reading question identity.': 'QUESTION_SCHEMA_INVALID',
    'Reading evidence must occur in the visible passage.': 'EVIDENCE_NOT_IN_PASSAGE',
    'Invalid Reading key.': 'KEY_OR_OPTIONS_INVALID',
    'Duplicate Reading options.': 'DUPLICATE_OPTIONS',
    'Duplicate Reading questions.': 'DUPLICATE_QUESTIONS',
    'Invalid Reading snapshot.': 'SNAPSHOT_SCHEMA_INVALID',
    'Invalid Reading identity.': 'CANONICAL_IDENTITY_INVALID',
    'Invalid Reading CEFR.': 'CEFR_INVALID',
    'Invalid Reading PDF fingerprint.': 'PDF_FINGERPRINT_INVALID',
    'Invalid Reading reviews.': 'REVIEW_COUNT_INVALID',
    'Reading review type mismatch.': 'REVIEW_TYPE_MISMATCH',
    'Reading explanation does not match its type.': 'TYPE_STYLE_GATE',
    'Reading inference is not a direct statement.': 'INFERENCE_STYLE_GATE',
    'Reading partial-detail explanation is inconsistent.': 'PARTIAL_DETAIL_STYLE_GATE',
    'Reading snapshot is too large.': 'SNAPSHOT_TOO_LARGE',
    'Invalid Reading candidate.': 'GENERATOR_SCHEMA_INVALID',
    'Invalid Reading verdict.': 'VERIFIER_SCHEMA_INVALID',
    'Invalid Reading verdict count.': 'VERIFIER_SCHEMA_INVALID',
    'Invalid reserve question selection.': 'VERIFIER_SCHEMA_INVALID',
    'Invalid Reading verdict identity.': 'VERIFIER_SCHEMA_INVALID',
}
CODES = frozenset(MESSAGES.values()) | frozenset(GENERATION_FAILURE_MESSAGES) | REVIEW_CODES | frozenset('VOCABULARY_STYLE_GATE PROVIDER_API_OR_TRANSPORT_ERROR INCOMPLETE_OR_ERROR_ENVELOPE PROVIDER_ENVELOPE_INVALID REFUSED_OUTPUT JSON_INVALID VERIFIER_REJECTED UNKNOWN_VALIDATION TYPE_ERROR MISSING_FIELD'.split())
SCHEMA_CODES = frozenset('GENERATOR_SCHEMA_INVALID CONTENT_INVALID QUESTION_COUNT_INVALID QUESTION_SCHEMA_INVALID KEY_OR_OPTIONS_INVALID DUPLICATE_OPTIONS DUPLICATE_QUESTIONS SNAPSHOT_SCHEMA_INVALID TYPE_ERROR MISSING_FIELD'.split())
STATUSES = frozenset('NOT_REACHED PASS FAIL COMPLETE INCOMPLETE ERROR INVALID REFUSED SUPPORTED UNSUPPORTED UNCERTAIN'.split())


def reason(exc):
    """Only exact allowlisted constants survive; never stringify an exception."""
    if isinstance(exc, GenerationRejected) and exc.reason_code in GENERATION_FAILURE_MESSAGES:
        return exc.reason_code
    try:
        code = getattr(exc, 'verifier_reason', None)
        if type(code) is str and code in REVIEW_CODES:
            return code
        args = exc.args
        if type(args) is tuple and len(args) == 1 and type(args[0]) is str:
            code = MESSAGES.get(args[0])
            if code:
                return code
        if isinstance(exc, KeyError): return 'MISSING_FIELD'
        if isinstance(exc, TypeError): return 'TYPE_ERROR'
    except Exception:
        pass
    return 'UNKNOWN_VALIDATION'


def observe(event, *, role=None, status=None, code=None, failed_checks=(), question_index=None):
    """Non-interfering observation. No logger/I/O and no arbitrary values retained."""
    try:
        _observe(event, role, status, code, failed_checks, question_index)
    except Exception:
        pass


def _observe(event, role, status, code, failed_checks, question_index):
    trace = diag._current.get()
    if trace is None or trace.data.get('skill') != 'reading': return
    if event not in ('attempt', 'call', 'envelope', 'parse', 'schema', 'verdict', 'rejection', 'accepted', 'persistence'): return
    record = trace.data.setdefault('reading_native', {'version': 1, 'attempts': [],
        'total_provider_calls': 0, 'persistence_reached': False})
    if event == 'persistence':
        record['persistence_reached'] = True
        return
    number = (trace.attempt or {}).get('number')
    if type(number) is not int or number not in (1, 2): return
    attempt = next((a for a in record['attempts'] if a['attempt'] == number), None)
    if event == 'attempt' and attempt is None and len(record['attempts']) < 2:
        attempt = {'attempt': number, 'model_role': None, 'generator_call_started': False,
            'generator_envelope_status': 'NOT_REACHED', 'generator_parse_status': 'NOT_REACHED',
            'schema_validation_status': 'NOT_REACHED', 'local_validation_rejection_code': None,
            'verifier_call_started': False, 'verifier_envelope_status': 'NOT_REACHED',
            'verifier_parse_status': 'NOT_REACHED', 'verifier_verdict_category': 'NOT_REACHED',
            'verifier_failed_check_category': [], 'accepted': False}
        record['attempts'].append(attempt)
    if attempt is None: return
    safe_role = role if type(role) is str and role in ('generation', 'verifier') else None
    if event == 'call' and safe_role:
        attempt['model_role'] = safe_role
        attempt[('generator' if safe_role == 'generation' else 'verifier') + '_call_started'] = True
        record['total_provider_calls'] = min(4, record['total_provider_calls'] + 1)
    elif event in ('envelope', 'parse') and safe_role and type(status) is str and status in STATUSES:
        attempt[('generator' if safe_role == 'generation' else 'verifier') + '_' + event + '_status'] = status
    elif event == 'schema' and status in ('PASS', 'FAIL'):
        attempt['schema_validation_status'] = status
    elif event == 'verdict' and status in ('SUPPORTED', 'UNSUPPORTED', 'UNCERTAIN'):
        attempt['verifier_verdict_category'] = status
        if type(failed_checks) in (list, tuple):
            attempt['verifier_failed_check_category'] = [v for v in sorted(CHECKS) if v in failed_checks]
        if type(question_index) is int and 0 <= question_index < 5:
            attempt['question_index'] = question_index
    elif event == 'rejection' and type(code) is str and code in CODES:
        if attempt['local_validation_rejection_code'] is None:
            attempt['local_validation_rejection_code'] = code
        if attempt['model_role'] == 'generation' and code in SCHEMA_CODES:
            attempt['schema_validation_status'] = 'FAIL'
    elif event == 'accepted':
        attempt['accepted'] = True
