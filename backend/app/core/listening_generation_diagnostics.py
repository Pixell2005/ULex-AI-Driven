"""Listening-only bounded metadata; never text, PDF, identifiers or raw errors."""
from app.core import generation_diagnostics as diag
from app.core.generation_failures import GENERATION_FAILURE_MESSAGES, GenerationRejected
from app.core import listening_metadata as metadata
from app.services.listening_spoken import REASONS as SCRIPT_REASONS, PARSER_REASONS, LENGTH_BUCKETS, ENDING_CATEGORIES
CHECKS = frozenset('pdf_support script_factual audio_answerable keys_supported distractors_distinct cefr_suitable no_ambiguity no_hidden_obligations spoken_english coherent_script QUESTION_UNSUPPORTED QUESTION_UNANSWERABLE'.split())
MESSAGES = {
    'Invalid Listening content.': 'CONTENT_INVALID',
    'Invalid Listening snapshot.': 'SNAPSHOT_SCHEMA_INVALID',
    'Invalid Listening snapshot size.': 'SNAPSHOT_SIZE_INVALID',
    'Invalid Listening identity.': 'CANONICAL_IDENTITY_INVALID',
    'Invalid Listening level.': 'CEFR_INVALID',
    'Invalid Listening provenance.': 'PDF_FINGERPRINT_INVALID',
    'Invalid Listening questions.': 'QUESTION_COUNT_INVALID',
    'Invalid Listening question identity.': 'QUESTION_SCHEMA_INVALID',
    'Listening question must not contain a blank.': 'CLOZE_FORMAT_INVALID',
    'Listening script must not contain a blank.': 'SCRIPT_INVALID',
    'Invalid Listening option explanations.': 'OPTION_EXPLANATIONS_INVALID',
    'Listening evidence must be audible.': 'EVIDENCE_NOT_IN_SCRIPT',
    'Invalid Listening answer key.': 'KEY_OR_OPTIONS_INVALID',
    'Listening author and verifier keys disagree.': 'INDEPENDENT_KEY_MISMATCH',
    'Duplicate Listening options.': 'DUPLICATE_OPTIONS',
    'Invalid Listening blueprint.': 'BLUEPRINT_INVALID',
    'Listening material has no suitable English excerpt.': 'SCRIPT_INVALID',
    'Invalid Listening candidate.': 'GENERATOR_SCHEMA_INVALID',
    'Invalid Listening verdict.': 'VERIFIER_SCHEMA_INVALID',
    'Invalid Listening verdict count.': 'VERIFIER_SCHEMA_INVALID',
    'Invalid reserve question selection.': 'VERIFIER_SCHEMA_INVALID',
    'Invalid Listening verdict question.': 'VERIFIER_SCHEMA_INVALID',
    'Invalid Listening evidence reference.': 'EVIDENCE_REFERENCE_INVALID',
    'Invalid Listening pilot phase.': 'GENERATOR_SCHEMA_INVALID',
}
CODES = frozenset(MESSAGES.values()) | frozenset(GENERATION_FAILURE_MESSAGES) | frozenset('PROVIDER_API_OR_TRANSPORT_ERROR INCOMPLETE_OR_ERROR_ENVELOPE PROVIDER_ENVELOPE_INVALID REFUSED_OUTPUT JSON_INVALID VERIFIER_REJECTED UNKNOWN_VALIDATION TYPE_ERROR MISSING_FIELD'.split())
SCHEMA_CODES = frozenset('CONTENT_INVALID SNAPSHOT_SCHEMA_INVALID QUESTION_COUNT_INVALID QUESTION_SCHEMA_INVALID CLOZE_FORMAT_INVALID OPTION_EXPLANATIONS_INVALID KEY_OR_OPTIONS_INVALID DUPLICATE_OPTIONS BLUEPRINT_INVALID GENERATOR_SCHEMA_INVALID TYPE_ERROR MISSING_FIELD'.split())
STATUSES = frozenset('NOT_REACHED PASS FAIL COMPLETE INCOMPLETE ERROR INVALID REFUSED SUPPORTED UNSUPPORTED UNCERTAIN'.split())


def reason(exc):
    """Only exact allowlisted constants survive; never stringify an exception."""
    if isinstance(exc, GenerationRejected) and exc.reason_code in GENERATION_FAILURE_MESSAGES:
        return exc.reason_code
    try:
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


def observe(event, *, role=None, status=None, code=None, failed_checks=()):
    """Non-interfering observation. No logger/I/O and no arbitrary values retained."""
    try:
        _observe(event, role, status, code, failed_checks)
    except Exception:
        pass


def _observe(event, role, status, code, failed_checks):
    trace = diag._current.get()
    if trace is None or trace.data.get('skill') != 'listening': return
    if event not in ('attempt', 'call', 'envelope', 'parse', 'schema', 'verdict', 'rejection', 'script_rejection', 'script_parser_rejection', 'script_length', 'script_ending', 'accepted', 'persistence'): return
    record = trace.data.setdefault('listening_native', {'version': 1, 'attempts': [],
        'total_provider_calls': 0, 'persistence_reached': False})
    if event == 'persistence':
        record['persistence_reached'] = True
        metadata.stage('PERSISTENCE')
        return
    number = (trace.attempt or {}).get('number')
    if type(number) is not int or number not in (1, 2):
        if type(number) is int and number>2: record['overflow']=True
        return
    attempt = next((a for a in record['attempts'] if a['attempt'] == number), None)
    if event == 'attempt' and attempt is None and len(record['attempts']) < 2:
        attempt = {'attempt': number, 'model_role': None, 'generator_call_started': False,
            'generator_envelope_status': 'NOT_REACHED', 'generator_parse_status': 'NOT_REACHED',
            'schema_validation_status': 'NOT_REACHED', 'local_validation_rejection_code': None,
            'verifier_call_started': False, 'verifier_envelope_status': 'NOT_REACHED',
            'verifier_parse_status': 'NOT_REACHED', 'verifier_verdict_category': 'NOT_REACHED',
            'verifier_failed_check_category': [], 'accepted': False}
        attempt['script_validation_reason'] = None
        attempt['script_parser_reason'] = None
        attempt['script_length_bucket'] = None
        attempt['script_ending_category'] = None
        record['attempts'].append(attempt)
    if attempt is None: return
    if event == 'attempt': metadata.initialize()
    elif event in ('envelope','parse') and role in ('generation','verifier'):
        metadata.call_status(event,role,status)
    elif event == 'rejection' and type(code) is str and code in CODES:
        metadata.failed('ERROR' if code in ('PROVIDER_API_OR_TRANSPORT_ERROR','INCOMPLETE_OR_ERROR_ENVELOPE') else 'REJECTED')
    elif event == 'accepted':metadata.accepted()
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
    elif event == 'script_rejection' and type(code) is str and code in SCRIPT_REASONS:
        if attempt['script_validation_reason'] is None: attempt['script_validation_reason'] = code
    elif event == 'script_parser_rejection' and type(code) is str and code in PARSER_REASONS:
        if attempt['script_parser_reason'] is None: attempt['script_parser_reason'] = code
    elif event == 'script_length' and type(code) is str and code in LENGTH_BUCKETS:
        attempt['script_length_bucket'] = code
    elif event == 'script_ending' and type(code) is str and code in ENDING_CATEGORIES:
        attempt['script_ending_category'] = code
    elif event == 'rejection' and type(code) is str and code in CODES:
        if attempt['local_validation_rejection_code'] is None:
            attempt['local_validation_rejection_code'] = code
        if attempt['model_role'] == 'generation' and code in SCHEMA_CODES:
            attempt['schema_validation_status'] = 'FAIL'
    elif event == 'accepted':
        attempt['accepted'] = True
