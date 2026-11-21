"""Writing-only bounded failure metadata; never serialize exception messages."""
import socket
import ssl
from openai import APIStatusError, APIConnectionError, APITimeoutError, APIResponseValidationError
from app.core import generation_diagnostics as diagnostics

# Fixed internal checkpoints only. Never derive a reason from exception text,
# candidate values, provider fields, or an evidence identifier.
CHECKPOINTS = {
    'PROVIDER_ENVELOPE_INVALID': ('RESPONSE_STRUCTURE', 'STRUCTURE', 'response'),
    'JSON_DECODE_FAILED': ('JSON_DECODE', 'JSON', 'response'),
    'CANDIDATE_FIELDS_INVALID': ('CANDIDATE_SCHEMA', 'SCHEMA', 'candidate'),
    'OBJECTIVE_TYPE_INVALID': ('CANDIDATE_SCHEMA', 'SCHEMA', 'objective'),
    'OBJECTIVE_INVALID': ('TASK_CONTENT', 'CONTENT', 'objective'),
    'REQUIREMENTS_TYPE_INVALID': ('CANDIDATE_SCHEMA', 'SCHEMA', 'requirements'),
    'REQUIREMENT_COUNT_INVALID': ('TASK_CONTENT', 'CONTENT', 'requirements'),
    'REQUIREMENT_TYPE_INVALID': ('CANDIDATE_SCHEMA', 'SCHEMA', 'requirements'),
    'REQUIREMENT_INVALID': ('TASK_CONTENT', 'CONTENT', 'requirements'),
    'REQUIREMENTS_DUPLICATE': ('TASK_CONTENT', 'CONTENT', 'requirements'),
    'SOURCE_QUOTE_TYPE_INVALID': ('CANDIDATE_SCHEMA', 'SCHEMA', 'source_quote'),
    'SOURCE_QUOTE_INVALID': ('SOURCE_EVIDENCE', 'SOURCE', 'source_quote'),
    'SOURCE_NOT_TEACHING_CONTENT': ('SOURCE_EVIDENCE', 'SOURCE', 'source_quote'),
    'SOURCE_NOT_EXACT': ('SOURCE_EVIDENCE', 'SOURCE', 'source_quote'),
    'SOURCE_ID_MISSING': ('CANDIDATE_SCHEMA', 'SCHEMA', 'source_id'),
    'SOURCE_ID_INVALID': ('CANDIDATE_SCHEMA', 'SCHEMA', 'source_id'),
    'SOURCE_ID_UNKNOWN': ('SOURCE_EVIDENCE', 'SOURCE', 'source_id'),
    'SOURCE_CATALOG_EMPTY': ('SOURCE_CATALOG', 'SOURCE', 'source_catalog'),
    'SOURCE_PROVENANCE_INVALID': ('SERVER_ENVELOPE', 'SERVER', 'source_catalog'),
    'WORD_POLICY_CONFLICT': ('TASK_CONTENT', 'CONTENT', 'question'),
    'SERVER_CONFIGURATION_INVALID': ('SERVER_ENVELOPE', 'SERVER', 'configuration'),
    'ENVELOPE_CONSTRUCTION_FAILED': ('SERVER_ENVELOPE', 'SERVER', 'envelope'),
    'ENVELOPE_VALIDATION_FAILED': ('ENVELOPE_VALIDATION', 'SERVER', 'envelope'),
    'UNEXPECTED_LOCAL': ('LOCAL_PROCESSING', 'LOCAL', None),
    'ACCEPTED': ('ENVELOPE_VALIDATION', 'ACCEPTED', None),
}
_UNSET = object()

SUPPORT_CHECK_CODES = frozenset(('SUPPORT_CHECK_PASSED', 'MODEL_UNSUPPORTED', 'MODEL_UNCERTAIN',
    'EVIDENCE_UNIT_UNKNOWN', 'EVIDENCE_EMPTY', 'SUPPORT_NONE', 'ORIGIN_APPLICATION_MISMATCH',
    'SOURCE_FACT_RELABELED', 'SOURCE_APPLICATION_MISMATCH', 'MENTION_ONLY_FOR_DETAIL',
    'LABEL_ONLY_SUPPORT', 'NAMED_ITEM_DETAIL_MISSING'))
SUPPORT_CHECKPOINTS = frozenset(('SDK_REQUEST', 'RESPONSE_ENVELOPE', 'JSON_DECODE',
    'SCHEMA_VALIDATION', 'REQUIREMENT_SUPPORT', 'MODEL_VERDICT', 'COMPLETE'))
SUPPORT_LEVELS = frozenset(('SUBSTANTIVE', 'MENTION_ONLY', 'APPLICATION', 'NONE'))
FINISH_REASONS = frozenset(('stop', 'length', 'content_filter', 'tool_calls', 'function_call'))


def observe_support(observer, method, *args, **kwargs):
    """Telemetry failure must never change validation, exceptions or persistence."""
    try:
        getattr(observer, method)(*args, **kwargs)
    except Exception:
        pass


class SupportObservation:
    """At most four safe records; no source text, unit indices or provider bodies.

    support_checks_completed describes completion of the existing guard loop,
    not semantic acceptance. A model-negative row is skipped, not passed.
    """
    def __init__(self):
        self.checkpoint = 'SDK_REQUEST'
        self.json_decoded = self.schema_validated = self.support_checks_completed = None
        self.finish_reason = None
        self.requirements = []

    def mark(self, checkpoint, **flags):
        self.checkpoint = checkpoint if checkpoint in SUPPORT_CHECKPOINTS else self.checkpoint
        for key in ('json_decoded', 'schema_validated', 'support_checks_completed'):
            if key in flags:
                setattr(self, key, flags[key] if type(flags[key]) is bool else None)
        if 'finish_reason' in flags:
            self.finish_reason = flags['finish_reason'] if flags['finish_reason'] in FINISH_REASONS else None
        self.record()

    def parsed(self, value):
        # Called only after the unchanged production schema/parser returns.
        self.requirements = [{'index': row['index'], 'model_verdict': row['verdict'],
            'support_level': row['support_level'], 'evidence_unit_count': len(row['evidence_units']),
            'evidence_units_valid': None, 'check_status': 'NOT_CHECKED', 'check_code': None}
            for row in value['requirements'][:4]]
        self.record()

    def check(self, index, status, code, *, units_valid=_UNSET):
        row = self.requirements[index]
        row['check_status'] = status
        row['check_code'] = code
        if units_valid is not _UNSET:
            row['evidence_units_valid'] = units_valid
        self.record()

    def record(self):
        trace = diagnostics._current.get()
        if trace is None or trace.data.get('skill') != 'writing':
            return
        rows = []
        for row in self.requirements[:4]:
            index = row.get('index')
            if type(index) is not int or index != len(rows):
                break
            count = row.get('evidence_unit_count')
            rows.append({'index': index,
                'model_verdict': row.get('model_verdict') if row.get('model_verdict') in ('SUPPORTED', 'UNSUPPORTED', 'UNCERTAIN') else None,
                'support_level': row.get('support_level') if row.get('support_level') in SUPPORT_LEVELS else None,
                'evidence_unit_count': count if type(count) is int and 0 <= count <= 8 else None,
                'evidence_units_valid': row.get('evidence_units_valid') if type(row.get('evidence_units_valid')) is bool else None,
                'check_status': row.get('check_status') if row.get('check_status') in ('PASS', 'FAIL', 'SKIPPED', 'NOT_CHECKED') else 'NOT_CHECKED',
                'check_code': row.get('check_code') if row.get('check_code') in SUPPORT_CHECK_CODES else None})
        flag = lambda value: value if type(value) is bool else None
        trace.data['writing_grounding_support'] = {
            'checkpoint': self.checkpoint if self.checkpoint in SUPPORT_CHECKPOINTS else None,
            'json_decoded': flag(self.json_decoded), 'schema_validated': flag(self.schema_validated),
            'support_checks_completed': flag(self.support_checks_completed),
            'finish_reason': self.finish_reason if self.finish_reason in FINISH_REASONS else None,
            'requirements': rows}


def grounding(code, *, reason=None, count=None):
    """Bounded Writing-only metadata; never retain verifier bodies or source IDs."""
    try:
        trace = diagnostics._current.get()
        if trace is None or trace.data.get('skill') != 'writing':
            return
        codes = {'GROUNDING_SUPPORTED', 'GROUNDING_UNSUPPORTED', 'GROUNDING_UNCERTAIN',
                 'GROUNDING_JSON_INVALID', 'GROUNDING_SCHEMA_INVALID', 'GROUNDING_RESPONSE_INVALID', 'GROUNDING_PROVIDER_ERROR'}
        reasons = {'SUPPORTED', 'SOURCE_METADATA_ONLY', 'OBJECTIVE_UNSUPPORTED', 'REQUIREMENT_UNSUPPORTED',
                   'UNANSWERABLE', 'CEFR_MISMATCH', 'NON_ENGLISH', 'UNCERTAIN'}
        trace.data['writing_grounding'] = {'checkpoint': 'SEMANTIC_VERIFIER',
            'reason_code': code if type(code) is str and code in codes else 'GROUNDING_SCHEMA_INVALID',
            'semantic_reason': reason if type(reason) is str and reason in reasons else None,
            'requirement_count': count if type(count) is int and 1 <= count <= 4 else None,
            'provider_call': trace.attempt.get('number') if trace.attempt else None,
            'persistence_reached': False}
    except Exception:
        pass


def source_failure(code):
    """Pre-provider catalog failures have no attempt; record only fixed enums."""
    try:
        trace = diagnostics._current.get()
        if trace is None or trace.data.get('skill') != 'writing':
            return
        if type(code) is not str or code not in ('SOURCE_CATALOG_EMPTY', 'SOURCE_PROVENANCE_INVALID'):
            code = 'SOURCE_PROVENANCE_INVALID'
        stage, category, field = CHECKPOINTS[code]
        trace.data['writing_source_failure'] = {'processing_stage': stage, 'category': category,
            'reason_code': code, 'field': field, 'persistence_reached': False}
    except Exception:
        pass


def retry_instruction(code):
    base = ('Return exactly one JSON object with objective, requirements, and source_id. '
            'Use only the offered source_catalog and explicit Student-visible requirements. '
            'Never return source_quote or identity/provenance fields. No word counts in the task. ')
    hints = {
        'SOURCE_ID_MISSING': 'SOURCE_ID_MISSING: include exactly one offered source_id.',
        'SOURCE_ID_INVALID': 'SOURCE_ID_INVALID: copy one offered source_id string exactly.',
        'SOURCE_ID_UNKNOWN': 'SOURCE_ID_UNKNOWN: select an ID from this request\'s offered catalog only.',
        'WORD_POLICY_CONFLICT': 'WORD_POLICY_CONFLICT: the server supplies the word policy.',
    }
    return base + (hints.get(code, 'Repair the invalid task contract.') if type(code) is str else 'Repair the invalid task contract.')


class EnvelopeObservation:
    """Fail-open observation, with nullable flags for checks not yet completed.

    Per-attempt rows describe processing before the route's persistence step.
    The existing trace persistence_reached flag remains authoritative later.
    """
    def __init__(self):
        self.code = 'UNEXPECTED_LOCAL'
        self.json_ok = self.schema_ok = self.envelope_ok = None

    def mark(self, code, *, json_ok=_UNSET, schema_ok=_UNSET, envelope_ok=_UNSET):
        try:
            self.code = code if type(code) is str and code in CHECKPOINTS else 'UNEXPECTED_LOCAL'
            for name, value in (('json_ok', json_ok), ('schema_ok', schema_ok), ('envelope_ok', envelope_ok)):
                if value is not _UNSET:
                    setattr(self, name, value if type(value) is bool else None)
        except Exception:
            pass

    def record(self):
        try:
            trace = diagnostics._current.get()
            if trace is None or trace.data.get('skill') != 'writing' or trace.attempt is None:
                return
            rows = trace.data.setdefault('writing_envelope_attempts', [])
            if len(rows) >= 3:
                return
            attempt = trace.attempt.get('number')
            attempt = attempt if type(attempt) is int and 1 <= attempt <= 3 else 0
            code = self.code if type(self.code) is str and self.code in CHECKPOINTS else 'UNEXPECTED_LOCAL'
            stage, category, field = CHECKPOINTS[code]
            flag = lambda value: value if type(value) is bool else None
            rows.append({'attempt': attempt, 'processing_stage': stage,
                         'category': category, 'reason_code': code, 'field': field,
                         'json_decoded': False if category == 'JSON' else flag(self.json_ok),
                         'schema_validated': False if category == 'SCHEMA' else flag(self.schema_ok),
                         'envelope_validated': False if category == 'SERVER' else flag(self.envelope_ok),
                         'persistence_reached': False})
        except Exception:
            pass


def failure(error, *, boundary, configured=True, invalid_response=False):
    try:
        trace=diagnostics._current.get()
        if trace is None or trace.data.get('skill')!='writing':return
        status=None
        received=invalid_response
        provider_class='api_error'
        connection_kind=None
        if invalid_response:
            category='RESPONSE_INVALID';provider_class='malformed_response'
        elif boundary=='CLIENT_SETUP':
            category='CLIENT_SETUP' if configured else 'CONFIGURATION'
        elif isinstance(error,APITimeoutError):
            category='TIMEOUT';provider_class='timeout'
        elif isinstance(error,APIConnectionError):
            category='CONNECTION'
            connection_kind='UNCLASSIFIED'
            cause=error
            for _ in range(6):
                if isinstance(cause,socket.gaierror):connection_kind='DNS';break
                if isinstance(cause,ssl.SSLError):connection_kind='TLS';break
                cause=getattr(cause,'__cause__',None)
                if cause is None:break
        elif isinstance(error,APIResponseValidationError):
            category='RESPONSE_INVALID';provider_class='malformed_response';received=True
            raw_status=error.status_code
            status=raw_status if type(raw_status) is int and 100<=raw_status<=599 else None
        elif isinstance(error,APIStatusError):
            received=True
            raw_status=error.status_code
            status=raw_status if type(raw_status) is int and 100<=raw_status<=599 else None
            if status in (401,403):category='AUTHENTICATION';provider_class='authentication_error'
            elif status==429:
                category='INSUFFICIENT_QUOTA' if error.code=='insufficient_quota' else 'RATE_LIMIT'
                provider_class='rate_limited'
            elif status is not None and status>=500:category='PROVIDER_SERVER';provider_class='server_error'
            else:category='PROVIDER_HTTP'
        else:
            category='SDK_LOCAL'
        rows=trace.data.setdefault('writing_provider_failures',[])
        if len(rows)<4:
            rows.append({'boundary':boundary if boundary in ('CLIENT_SETUP','SDK_REQUEST','RESPONSE_PARSE') else 'UNKNOWN',
                         'category':category,'http_status':status,'response_received':received,
                         'connection_kind':connection_kind,
                         'attempt':trace.attempt['number'] if trace.attempt else 0})
        if trace.attempt is not None:diagnostics.provider(returned=received,status=provider_class)
    except Exception:
        pass  # Observation must never alter application behavior or emit content.
