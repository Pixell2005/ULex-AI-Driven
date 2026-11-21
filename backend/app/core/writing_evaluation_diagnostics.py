"""Writing-only metadata in the existing opt-in evaluation trace; no content."""
import json
from openai import APIConnectionError, APITimeoutError, APIStatusError, APIResponseValidationError
from app.core import evaluation_diagnostics as evaluation
from app.services.grounding import CorrectionRelationInvalid, CORRECTION_RELATION_CATEGORIES
from app.services.writing_corrections import InvalidOperation, KINDS, REASONS
from app.services.writing_coverage_evidence import EvidenceFailure, FAILURE_CODES as EVIDENCE_FAILURE_CODES

STAGES = frozenset('WRITING_EVALUATION_PROVIDER WRITING_EVALUATION_PROVIDER_RETURNED WRITING_FEEDBACK_PARSE WRITING_SUCCESS'.split())
PARSE_REASONS = {
    'PROVIDER_REFUSAL': 'WRITING_PROVIDER_REFUSAL',
    'PROVIDER_CONTENT_FILTER': 'WRITING_PROVIDER_CONTENT_FILTER',
    'PROVIDER_LENGTH': 'WRITING_PROVIDER_INCOMPLETE',
    'PROVIDER_FINISH_INVALID': 'WRITING_PROVIDER_STRUCTURE_INVALID',
    'Invalid evaluation score.': 'WRITING_SCORE_INVALID',
    'Invalid corrective feedback text.': 'WRITING_TEXT_INVALID',
    'Invalid feedback list.': 'WRITING_LIST_INVALID',
    'Invalid rubric.': 'WRITING_RUBRIC_INVALID',
    'Missing corrective criteria.': 'WRITING_CRITERIA_MISSING',
    'Invalid criterion.': 'WRITING_CRITERION_INVALID',
    'Criterion score mismatch.': 'WRITING_SCORE_MISMATCH',
    'Feedback quote is not an exact short student fragment.': 'WRITING_QUOTE_INVALID',
    'A correction must be grounded in the submitted answer.': 'WRITING_CORRECTION_UNGROUNDED',
    'Do not invent corrections for a criterion without an issue.': 'WRITING_CORRECTION_WITHOUT_ISSUE',
    'Correction changes meaning or invents an issue': 'WRITING_CORRECTION_RELATION_INVALID',
    'Correction changes factual meaning': 'WRITING_CORRECTION_FACT_INVALID',
    'Explanation does not describe the edit': 'WRITING_CORRECTION_EXPLANATION_INVALID',
    'Improved version changes intended content': 'WRITING_IMPROVED_VERSION_CONTENT_CHANGED',
    'Invalid evaluation structure.': 'WRITING_PROVIDER_STRUCTURE_INVALID',
}
CATEGORIES = frozenset(PARSE_REASONS.values()) | frozenset('WRITING_OPERATION_INVALID WRITING_PROVIDER_JSON_INVALID WRITING_PROVIDER_TRANSPORT_FAILURE WRITING_PROVIDER_UNAVAILABLE WRITING_PROVIDER_AUTHENTICATION WRITING_PROVIDER_RATE_LIMIT WRITING_SUCCESS'.split())
CATEGORIES = CATEGORIES | frozenset('WRITING_PROVIDER_HTTP_REJECTION WRITING_PROVIDER_SERVER_ERROR WRITING_PROVIDER_CONNECTION WRITING_PROVIDER_TIMEOUT WRITING_PROVIDER_RESPONSE_ACCESS WRITING_PROVIDER_SDK_LOCAL WRITING_PROVIDER_CLIENT_SETUP'.split())
FLAGS = frozenset('provider_started provider_returned feedback_parsed'.split())


def observe(*, attempt=None, stage=None, category=None, relation_category=None, **facts):
    """Reuse the route's gated ContextVar/sink without changing Speaking rules."""
    try:
        trace = evaluation._current.get()
        if trace is None:
            return
        if type(attempt) is int and attempt in (1, 2):
            attempts = trace.setdefault('attempts', [])
            if len(attempts) < 2 and not any(item['number'] == attempt for item in attempts):
                attempts.append({'number': attempt, 'provider_started': False, 'provider_returned': False, 'feedback_parsed': False})
                trace.pop('relation_category', None)
                for key in ('operation_kind','operation_reason','operation_criterion'): trace.pop(key,None)
            trace['attempt'] = attempt
        current = next((item for item in trace.get('attempts', []) if item['number'] == trace.get('attempt')), None)
        if type(stage) is str and stage in STAGES:
            trace['stage'] = stage
            if len(trace.get('stages', [])) < 48:
                trace.setdefault('stages', []).append(stage)
        if type(category) is str and category in CATEGORIES:
            trace['category'] = category
            if current is not None:
                current['category'] = category
        if type(relation_category) is str and relation_category in CORRECTION_RELATION_CATEGORIES:
            trace['relation_category'] = relation_category
            if current is not None:
                current['relation_category'] = relation_category
        for key, value in facts.items():
            allowed = {'operation_kind': KINDS, 'operation_reason': REASONS,
                       'operation_criterion': ('content','grammar','vocabulary','organization')}.get(key, ())
            if type(value) is str and value in allowed:
                trace[key] = value
                if current is not None: current[key] = value
            if key in FLAGS and type(value) is bool:
                trace[key] = value
                if current is not None:
                    current[key] = value
    except Exception:
        pass


def failure(error):
    """Fixed local messages/types only, never serialize a message or traceback."""
    try:
        if isinstance(error, InvalidOperation):
            observe(category='WRITING_OPERATION_INVALID', operation_kind=error.kind,
                    operation_reason=error.reason, operation_criterion=error.criterion)
            return
        if isinstance(error, (json.JSONDecodeError, UnicodeDecodeError)):
            category = 'WRITING_PROVIDER_JSON_INVALID'
        else:
            # Type/Key/Index/Attribute errors are the evaluator's existing
            # structural catch boundary. Unknown messages use that safe fallback.
            category = PARSE_REASONS.get(str(error), 'WRITING_PROVIDER_STRUCTURE_INVALID')
        observe(category=category, relation_category=error.category if isinstance(error, CorrectionRelationInvalid) else None)
    except Exception:
        pass


def provider_failure(error):
    try:
        observe(category='WRITING_PROVIDER_TRANSPORT_FAILURE' if isinstance(error, APIConnectionError) else 'WRITING_PROVIDER_UNAVAILABLE')
    except Exception:
        pass


def provider_boundary(error, *, boundary):
    """V3 only: fixed metadata from exception types/status, never body/message."""
    try:
        trace = evaluation._current.get()
        if trace is None or boundary not in ('CLIENT_SETUP', 'SDK_REQUEST', 'RESPONSE_ACCESS'):
            return
        status = None
        received = None
        if isinstance(error, APITimeoutError):
            category = 'WRITING_PROVIDER_TIMEOUT'
            received = False
        elif isinstance(error, APIConnectionError):
            category = 'WRITING_PROVIDER_CONNECTION'
            received = False
        elif isinstance(error, APIResponseValidationError):
            category = 'WRITING_PROVIDER_RESPONSE_ACCESS'
            received = True
        elif isinstance(error, APIStatusError):
            raw = error.status_code
            category = ('WRITING_PROVIDER_RATE_LIMIT' if type(raw) is int and raw == 429 else
                        'WRITING_PROVIDER_SERVER_ERROR' if type(raw) is int and 500 <= raw <= 599 else
                        'WRITING_PROVIDER_HTTP_REJECTION')
            received = True
        else:
            category = {'CLIENT_SETUP': 'WRITING_PROVIDER_CLIENT_SETUP',
                        'SDK_REQUEST': 'WRITING_PROVIDER_SDK_LOCAL',
                        'RESPONSE_ACCESS': 'WRITING_PROVIDER_RESPONSE_ACCESS'}[boundary]
            if boundary == 'RESPONSE_ACCESS':
                received = True
        if isinstance(error, (APIStatusError, APIResponseValidationError)):
            raw = error.status_code
            status = raw if type(raw) is int and 100 <= raw <= 599 else None
        number = trace.get('attempt')
        number = number if type(number) is int and number in (1, 2) else 0
        rows = trace.setdefault('writing_provider_failures', [])
        if len(rows) < 3:
            rows.append({'attempt': number, 'boundary': boundary, 'category': category,
                         'http_status': status, 'status_class': f'{status // 100}xx' if status else None,
                         'response_received': received})
        observe(category=category)
    except Exception:
        pass  # Diagnostics must not change acceptance, retries, or public errors.

# V3 feedback checkpoints: fixed validator branches, not exception text.
FEEDBACK_CHECKPOINTS = {
    'PROVIDER_REFUSAL': ('RESPONSE_ACCESS', 'response', None),
    'PROVIDER_CONTENT_FILTER': ('RESPONSE_ACCESS', 'response', None),
    'PROVIDER_LENGTH': ('RESPONSE_ACCESS', 'response', None),
    'PROVIDER_FINISH_INVALID': ('RESPONSE_ACCESS', 'response', False),
    'RESPONSE_ACCESS_INVALID': ('RESPONSE_ACCESS', 'response', None),
    'JSON_DECODE_INVALID': ('JSON_DECODE', 'response', None),
    'TASK_CONTRACT_INVALID': ('TASK_VALIDATE', 'task', None),
    'ANSWER_INVALID': ('ANSWER_VALIDATE', 'answer', None),
    'TOP_SCHEMA_INVALID': ('ASSESSMENT_SCHEMA', 'assessment', False),
    'VERSION_INVALID': ('ASSESSMENT_SCHEMA', 'version', False),
    'TASK_BINDING_INVALID': ('TASK_BINDING', 'task_id', False),
    'SCORE_INVALID': ('SCORE_VALIDATE', 'score', False),
    'BREAKDOWN_SCHEMA_INVALID': ('SCORE_VALIDATE', 'score_breakdown', False),
    'BREAKDOWN_SCORE_INVALID': ('SCORE_VALIDATE', 'score_breakdown', False),
    'RELEVANCE_SCHEMA_INVALID': ('RELEVANCE_VALIDATE', 'relevance', False),
    'RELEVANCE_EVIDENCE_INVALID': ('EVIDENCE_VALIDATE', 'relevance.evidence', None),
    'RELEVANCE_UNCERTAIN': ('RELEVANCE_VALIDATE', 'relevance', None),
    'RELEVANCE_EVIDENCE_MISSING': ('EVIDENCE_VALIDATE', 'relevance.evidence', None),
    'COVERAGE_COUNT_INVALID': ('COVERAGE_VALIDATE', 'coverage', False),
    'COVERAGE_SCHEMA_INVALID': ('COVERAGE_VALIDATE', 'coverage', False),
    'COVERAGE_ID_INVALID': ('COVERAGE_VALIDATE', 'coverage', False),
    'COVERAGE_STATUS_INVALID': ('COVERAGE_VALIDATE', 'coverage', False),
    'COVERAGE_EVIDENCE_INVALID': ('EVIDENCE_VALIDATE', 'coverage.evidence', None),
    'COVERAGE_EVIDENCE_ID_MISSING': ('EVIDENCE_ID_RESOLVE', 'coverage.evidence_id', False),
    'COVERAGE_EVIDENCE_ID_MALFORMED': ('EVIDENCE_ID_RESOLVE', 'coverage.evidence_id', False),
    'COVERAGE_EVIDENCE_ID_UNKNOWN': ('EVIDENCE_ID_RESOLVE', 'coverage.evidence_id', None),
    'COVERAGE_EVIDENCE_PROVENANCE_INVALID': ('EVIDENCE_PROVENANCE_VALIDATE', 'coverage_evidence.catalog', None),
    'COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE': ('EVIDENCE_CATALOG_BUILD', 'coverage_evidence.catalog', None),
    'COVERAGE_UNCERTAIN': ('COVERAGE_VALIDATE', 'coverage', None),
    'COVERAGE_EVIDENCE_MISSING': ('EVIDENCE_VALIDATE', 'coverage.evidence', None),
    'RELEVANCE_COVERAGE_CONTRADICTION': ('ASSESSMENT_CONSISTENCY', 'coverage', None),
    'CRITERIA_COUNT_INVALID': ('CRITERIA_VALIDATE', 'criteria', False),
    'CRITERION_SCHEMA_INVALID': ('CRITERIA_VALIDATE', 'criteria', False),
    'CRITERION_SCORE_INVALID': ('CRITERIA_VALIDATE', 'criteria', False),
    'CRITERION_SCORE_MISMATCH': ('CRITERIA_VALIDATE', 'criteria', None),
    'CRITERION_MODE_INVALID': ('CRITERIA_VALIDATE', 'criteria', False),
    'CRITERION_CONFIDENCE_INVALID': ('CRITERIA_VALIDATE', 'criteria', False),
    'CRITERION_UNCERTAIN': ('CRITERIA_VALIDATE', 'criteria', None),
    'CRITERION_EVIDENCE_INVALID': ('EVIDENCE_VALIDATE', 'criteria', None),
    'OPERATION_SCHEMA_INVALID': ('GRAMMAR_OPERATION', 'criteria.grammar.operation', False),
    'OPERATION_OBSERVATION_MISMATCH': ('GRAMMAR_OPERATION', 'criteria.grammar.operation', None),
    'OPERATION_INVALID': ('GRAMMAR_OPERATION', 'criteria.grammar.operation', None),
    'DEVELOPMENT_INVALID': ('DEVELOPMENT_VALIDATE', 'criteria', None),
    'DEVELOPMENT_FOCUS_INVALID': ('DEVELOPMENT_VALIDATE', 'criteria', False),
    'DEVELOPMENT_CLAIMS_INVALID': ('DEVELOPMENT_VALIDATE', 'criteria', None),
    'DEVELOPMENT_EVIDENCE_INVALID': ('DEVELOPMENT_VALIDATE', 'criteria', None),
    'REPETITION_EVIDENCE_INVALID': ('DEVELOPMENT_VALIDATE', 'criteria.vocabulary', None),
    'DEVELOPMENT_EXAMPLE_INVALID': ('DEVELOPMENT_VALIDATE', 'criteria', False),
    'NO_ISSUE_FIELDS_INVALID': ('CRITERIA_VALIDATE', 'criteria', False),
    'CONTENT_COVERAGE_CONTRADICTION': ('ASSESSMENT_CONSISTENCY', 'criteria.content', None),
    'PRESENTATION_INVALID': ('PRESENTATION_VALIDATE', 'assessment', None),
    'ACCEPTED': ('ASSESSMENT_ACCEPTED', 'assessment', True),
    'UNEXPECTED_VALIDATION_FAILURE': ('VALIDATION', 'assessment', None),
}
for _reason in REASONS:
    FEEDBACK_CHECKPOINTS.setdefault('OPERATION_'+_reason+'_INVALID', ('GRAMMAR_OPERATION', 'criteria.grammar.operation', None))
FEEDBACK_FIELDS = frozenset(row[1] for row in FEEDBACK_CHECKPOINTS.values()) | frozenset(
    prefix+name for prefix in ('criteria.', 'score_breakdown.') for name in ('content', 'grammar', 'vocabulary', 'organization')) | frozenset(
    'criteria.'+name+'.operation' for name in ('content', 'grammar', 'vocabulary', 'organization'))
FINISH_REASONS = frozenset(('stop', 'length', 'tool_calls', 'content_filter', 'function_call'))
COVERAGE_EVIDENCE_SUBREASONS = frozenset((
    'COVERAGE_EVIDENCE_TYPE_INVALID', 'COVERAGE_EVIDENCE_BLANK',
    'COVERAGE_EVIDENCE_TOO_LONG', 'COVERAGE_EVIDENCE_NOT_EXACT',
))
DEVELOPMENT_REASONS = {
    'Invalid Writing feedback mode/schema.': 'DEVELOPMENT_INVALID',
    'Invalid Writing developmental focus.': 'DEVELOPMENT_FOCUS_INVALID',
    'Developmental feedback cannot contain a factual correction or arbitrary claims.': 'DEVELOPMENT_CLAIMS_INVALID',
    'Feedback quote is not an exact short student fragment.': 'DEVELOPMENT_EVIDENCE_INVALID',
    'Repeated vocabulary requires exact repeated answer evidence.': 'REPETITION_EVIDENCE_INVALID',
    'Invalid Writing hypothetical example.': 'DEVELOPMENT_EXAMPLE_INVALID',
    'This Writing focus has no hypothetical example.': 'DEVELOPMENT_EXAMPLE_INVALID',
}


class FeedbackObservation:
    """One fail-open observation per attempt; no candidate values or text."""
    def __init__(self):
        self.code = 'UNEXPECTED_VALIDATION_FAILURE'
        self.field = 'assessment'
        self.json_ok = self.schema_ok = self.assessment_ok = None
        self.finish_reason = None
        self.coverage_subreason = None
        self._criterion_context = None

    def mark(self, code, field=None):
        try:
            self.code = code if type(code) is str and code in FEEDBACK_CHECKPOINTS else 'UNEXPECTED_VALIDATION_FAILURE'
            for name in ('content', 'grammar', 'vocabulary', 'organization'):
                if field in ('criteria.'+name, 'criteria.'+name+'.operation'):
                    self._criterion_context = name
            if field is None and self.code.startswith('OPERATION_'):
                field = 'criteria.'+self._criterion_context+'.operation' if self._criterion_context else 'criteria'
            self.field = field if type(field) is str and field in FEEDBACK_FIELDS else FEEDBACK_CHECKPOINTS[self.code][1]
        except Exception:
            pass

    def returned(self, response):
        try:
            reason = response.choices[0].finish_reason
            self.finish_reason = reason if type(reason) is str and reason in FINISH_REASONS else None
        except Exception:
            pass

    def decoded(self):
        self.json_ok = True

    def coverage_evidence_failure(self, value, answer):
        """Observe the first existing quote predicate; never serialize values."""
        try:
            self.coverage_subreason = None
            if value is None:return
            if not isinstance(value, str):reason = 'COVERAGE_EVIDENCE_TYPE_INVALID'
            elif not value.strip():reason = 'COVERAGE_EVIDENCE_BLANK'
            elif len(value) > 250:reason = 'COVERAGE_EVIDENCE_TOO_LONG'
            elif value not in answer:reason = 'COVERAGE_EVIDENCE_NOT_EXACT'
            else:return
            self.coverage_subreason = reason
        except Exception:
            pass

    def operation_failure(self, error):
        try:
            self.mark('OPERATION_'+error.reason+'_INVALID' if isinstance(error, InvalidOperation) and error.reason in REASONS else 'OPERATION_INVALID')
        except Exception:
            pass

    def developmental_failure(self, error):
        try:
            self.mark(DEVELOPMENT_REASONS.get(str(error), 'DEVELOPMENT_INVALID'), self.field)
        except Exception:
            pass

    def record(self, *, accepted=False):
        try:
            trace = evaluation._current.get()
            if trace is None:
                return
            number = trace.get('attempt')
            if type(number) is not int or number not in (1, 2):
                return
            rows = trace.setdefault('writing_feedback_attempts', [])
            if len(rows) >= 2 or any(r['attempt'] == number for r in rows):
                return
            code = 'ACCEPTED' if accepted else self.code
            code = code if type(code) is str and code in FEEDBACK_CHECKPOINTS else 'UNEXPECTED_VALIDATION_FAILURE'
            checkpoint, default_field, schema_failed = FEEDBACK_CHECKPOINTS[code]
            field = self.field if not accepted and type(self.field) is str and self.field in FEEDBACK_FIELDS else default_field
            rows.append({'attempt': number, 'checkpoint': checkpoint, 'reason_code': code, 'field': field,
                         'json_decoded': False if code == 'JSON_DECODE_INVALID' else self.json_ok if type(self.json_ok) is bool else None,
                         'schema_validated': True if accepted else False if schema_failed is False else None,
                         'assessment_validated': bool(accepted) if self.json_ok is True else None,
                         'persistence_reached': False,
                         'finish_reason': self.finish_reason if self.finish_reason in FINISH_REASONS else None})
            if code == 'COVERAGE_EVIDENCE_INVALID' and self.coverage_subreason in COVERAGE_EVIDENCE_SUBREASONS:
                rows[-1]['subreason_code'] = self.coverage_subreason
        except Exception:
            pass


def evidence_failure(error, *, observation=None):
    """Fixed typed reasons only. Pre-provider failure never creates an attempt."""
    try:
        if not isinstance(error, EvidenceFailure) or error.reason not in EVIDENCE_FAILURE_CODES:
            return
        if observation is not None:
            observation.mark(error.reason)
            return
        if error.reason != 'COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE':
            return
        trace = evaluation._current.get()
        if trace is None:
            return
        checkpoint, field, _ = FEEDBACK_CHECKPOINTS[error.reason]
        trace['writing_pre_provider_failure'] = {'attempt': None, 'checkpoint': checkpoint,
            'reason_code': error.reason, 'field': field, 'provider_started': False,
            'json_decoded': None, 'schema_validated': None, 'assessment_validated': None,
            'persistence_reached': False}
    except Exception:
        pass


def feedback_persistence():
    """Observe only the actual v3 completion PATCH boundary, not acceptance."""
    try:
        trace = evaluation._current.get()
        if trace is None:
            return
        rows = trace.get('writing_feedback_attempts', [])
        if rows and rows[-1].get('reason_code') == 'ACCEPTED' and rows[-1].get('assessment_validated') is True:
            rows[-1]['persistence_reached'] = True
    except Exception:
        pass
