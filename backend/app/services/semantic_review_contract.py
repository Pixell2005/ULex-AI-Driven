"""Concise public pedagogical justifications, never model deliberation.

Semantic grounding is adjudicated by the existing verifier. This module enforces
the bounded wire/storage contract and server-owned exact context provenance.
"""
import hashlib
import re
from app.core import semantic_review_diagnostics as review_diag

CORRECT_LIMIT = 240
OPTION_LIMIT = 180
WRITE_VERSION = 2
STATUSES = ('SUPPORTED', 'CONTRADICTED', 'NOT_SUPPORTED', 'PARTIAL_OR_TOO_NARROW',
            'TOO_BROAD', 'WRONG_CONTEXTUAL_SENSE', 'WRONG_CAUSAL_DIRECTION', 'UNSUPPORTED_INFERENCE')
TYPES = ('detail', 'main_idea', 'vocabulary', 'cause_effect', 'inference',
         'sequence', 'purpose', 'interpretation', 'implication')
FAILURES = frozenset('SEMANTIC_REVIEW_MISSING_EXPLANATION SEMANTIC_REVIEW_EXPLANATION_TOO_LONG SEMANTIC_REVIEW_WRONG_OPTION_COUNT SEMANTIC_REVIEW_DUPLICATE_OPTION_INDEX SEMANTIC_REVIEW_INVALID_OPTION_STATUS SEMANTIC_REVIEW_CORRECT_OPTION_NOT_SUPPORTED SEMANTIC_REVIEW_MULTIPLE_SUPPORTED_OPTIONS SEMANTIC_REVIEW_MISSING_DISTRACTOR_EXPLANATION SEMANTIC_REVIEW_TYPE_INCOMPATIBLE SEMANTIC_REVIEW_METADATA_MALFORMED SEMANTIC_REVIEW_PROHIBITED_TEXT SEMANTIC_REVIEW_GENERIC_EXPLANATION SEMANTIC_REVIEW_PROVENANCE_INVALID'.split())
BASE = frozenset(('SUPPORTED', 'CONTRADICTED', 'NOT_SUPPORTED', 'TOO_BROAD'))
ALLOWED = {kind: BASE for kind in TYPES}
ALLOWED.update(main_idea=BASE | {'PARTIAL_OR_TOO_NARROW'}, vocabulary=BASE | {'WRONG_CONTEXTUAL_SENSE'},
               cause_effect=BASE | {'WRONG_CAUSAL_DIRECTION'}, inference=BASE | {'UNSUPPORTED_INFERENCE'},
               implication=BASE | {'UNSUPPORTED_INFERENCE'})

INSTRUCTIONS = f"""
PUBLIC REVIEW CONTRACT: For SUPPORTED candidates only, provide correct_answer_explanation
and exactly four option_assessments (option_index, assessment, explanation).
For rejected candidates use correct_answer_explanation=null and option_assessments=[].
Only concise USER-FACING English pedagogical justification, not reasoning steps,
hidden reasoning, chain-of-thought, scratchpads, deliberation or verbose analysis.
Correct explanation 25-{CORRECT_LIMIT} characters, typically 1-2 short sentences.
Each option explanation 25-{OPTION_LIMIT} characters; use the supplied authoritative
context only. Explain the specific fact/meaning, not just the option's correctness.
Assess every option; exactly the proposed key is SUPPORTED, all distractors have
their own specific explanation. Never fabricate evidence or unsupported facts.
If you cannot justify the choice conservatively, reject rather than invent review.
No IDs, enums, reason codes, keys, provider terminology or generic 'compare with
the passage' advice in explanations. Practice advice is not a WHY explanation.
DETAIL: explain the relevant fact and why each other option conflicts or lacks support.
VOCABULARY: explain meaning in this context, not an unrelated dictionary definition.
MAIN_IDEA: explain overall/whole-passage coverage versus a single detail. A mentioned
detail is PARTIAL_OR_TOO_NARROW, not 'not mentioned'; distinguish excessive breadth.
CAUSE_EFFECT: name cause/condition and effect/outcome, preserving actor and direction.
INFERENCE/IMPLICATION: identify the support and express appropriate uncertainty;
no particular keyword is required. Never present the inferred conclusion as directly stated. Explain insufficient clues
for each wrong conclusion without claiming certainty or inventing motives.
SEQUENCE/PURPOSE/INTERPRETATION: explain the supported order, purpose or interpretation.
Allowed assessment statuses by question type:
""" + '\n'.join(f'{kind}: {", ".join(s for s in STATUSES if s in ALLOWED[kind])}' for kind in TYPES)
WRITE_INSTRUCTIONS = INSTRUCTIONS.replace(
    'No IDs, enums, reason codes, keys, provider terminology or generic',
    'Use ordinary lesson vocabulary where relevant. No internal IDs, enums, reason codes, keys, provider metadata or generic',
)


class ReviewContractError(ValueError):
    def __init__(self, reason):
        super().__init__('Reading review metadata is invalid.')
        self.verifier_reason = reason


def fail(reason, subreason=None, rule=None, relationship=None):
    exc = ReviewContractError(reason)
    exc.review_structure = review_diag.detail(subreason, rule, relationship)
    raise exc


def fields():
    return {'correct_answer_explanation': {'type': ['string', 'null'], 'minLength': 25, 'maxLength': CORRECT_LIMIT},
            'option_assessments': {'type': 'array', 'minItems': 0, 'maxItems': 4, 'items': {
                'type': 'object', 'properties': {'option_index': {'type': 'integer', 'minimum': 0, 'maximum': 3},
                    'assessment': {'type': 'string', 'enum': list(STATUSES)},
                    'explanation': {'type': 'string', 'minLength': 25, 'maxLength': OPTION_LIMIT}},
                'required': ['option_index', 'assessment', 'explanation'], 'additionalProperties': False}}}


# Narrow Reading disclosure policy. Historical trim/type/ID-boundary rules remain
# unchanged; translate only the new disclosure detector's copy, never stored text.
_REVIEW_RETAINED_PATTERN = 'correct_index|evidence[_ -]?ids?|reason[_ -]?code|stored (?:correct )?answer|scratchpad|chain.of.thought|hidden reasoning|reasoning steps|internal (?:analysis|deliberation|reasoning)|step \\d+|let me think|my reasoning|\\b[RSPE]\\d+\\b|https?://|jwt|[A-Z]+_[A-Z_]+'
_REVIEW_DISCLOSURE_PATTERNS = ('(provider|verifier|model)[ \\t]*(=|:(?![ \\t]+(a|an|the)[ \\t]+[A-Za-z]{1,18}([ -][A-Za-z]{1,18}){2,}[.!?][ \\t]*$))', '(provider|verifier|model)[ _-]+(metadata|response|request|verdict|configuration)($|[^A-Za-z0-9_])', '(system|developer|internal)[ _-]+(prompt|instructions?)($|[^A-Za-z0-9_])', '(password|passwd|credential|secret|API[ _-]?key)[ \\t]*[:=]', '(access[ _-]?token|refresh[ _-]?token|service[ _-]?role[ _-]?key)[ \\t]*(:|=|is[ \\t])', 'Authorization[ \\t]*:[ \\t]*(Bearer|Basic)', '(^|[^A-Za-z0-9_])token[ \\t]*(=|:(?![ \\t]+(a|an|the)[ \\t]+[A-Za-z]{1,18}([ -][A-Za-z]{1,18}){2,}[.!?][ \\t]*$))', '(^|[^A-Za-z0-9_])sk-(proj-|svcacct-)?[A-Za-z0-9_-]{16,}', '(^|[^A-Za-z0-9_])sb_secret_[A-Za-z0-9_-]{16,}', 'eyJ[A-Za-z0-9_-]{8,}\\.[A-Za-z0-9_-]{8,}\\.[A-Za-z0-9_-]{8,}', 'internal (provider|verifier|model) (analysis|reasoning|deliberation)', '(provider|verifier|model|token)[ \\t]*:[^\\r\\n.!?]*(^|[^A-Za-z0-9_])(internal|private|backend|runtime|api|metadata|configuration|credential|credentials|secret|password|authentication|authorization|bearer|access|refresh|session)($|[^A-Za-z0-9_])', '(internal|private|backend|runtime|api|credential|authentication|authorization|access|refresh|session)[ _-]+(provider|verifier|model|token)[ \\t]*:')
_REVIEW_DISCLOSURE_CASE_MAP = str.maketrans({'\u0130': 'I', '\u0131': 'i', '\u017f': 's', '\u212a': 'K'})
_ASCII_LOWER = str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')
_GENERIC_PATTERN = r'compare (?:your answer|the answer|.*options?|.*passage)|look for clues|read the passage again|identify what the question asks|^the correct (?:answer|choice) is|^you (?:correctly )?(?:chose|selected)|because .*\bis correct\b|\bis correct\.?$|\b(?:placeholder|todo|n/?a)\b'
_HISTORICAL_RETAINED_PATTERN = _REVIEW_RETAINED_PATTERN.replace(r'\d', '[0-9]').replace(r'\b[RSPE][0-9]+\b|', '')
_WRITE_RETAINED_PATTERN = _REVIEW_RETAINED_PATTERN.replace(r'\d', r'(?u:\d)').replace(
    r'\b[RSPE](?u:\d)+\b', r'(?<![A-Za-z0-9_])[RSPE](?u:\d)+(?![A-Za-z0-9_])')


def _write_pattern(pattern):
    # PostgreSQL C collation has ASCII boundaries, and its end anchor is strict.
    return pattern.replace('$', r'\Z')


def _write_prohibited(value):
    detector = value.translate(_REVIEW_DISCLOSURE_CASE_MAP)
    flags = re.I | re.ASCII | re.S
    if re.search(_write_pattern(_WRITE_RETAINED_PATTERN), detector, flags):
        return True
    # Match structured disclosure across layout whitespace without modifying the saved text.
    flat = re.sub(r'\s', ' ', detector)
    return any(re.search(_write_pattern(pattern), detector, flags)
               or (flat != detector and re.search(_write_pattern(pattern), flat, flags))
               for pattern in _REVIEW_DISCLOSURE_PATTERNS)


def explanation(value, limit, missing):
    if not isinstance(value, str) or not value.strip(): fail(missing)
    if len(value) > limit: fail('SEMANTIC_REVIEW_EXPLANATION_TOO_LONG')
    detector = value.translate(_REVIEW_DISCLOSURE_CASE_MAP)
    if (re.search(_REVIEW_RETAINED_PATTERN, value, re.I)
            or any(re.search(pattern, detector, re.I) for pattern in _REVIEW_DISCLOSURE_PATTERNS)):
        fail('SEMANTIC_REVIEW_PROHIBITED_TEXT')
    if len(value.strip()) < 25 or re.search(r'compare (?:your answer|the answer|.*options?|.*passage)|look for clues|read the passage again|identify what the question asks|^the correct (?:answer|choice) is|^you (?:correctly )?(?:chose|selected)|because .*\bis correct\b|\bis correct\.?$|\b(?:placeholder|todo|n/?a)\b', value, re.I):
        fail('SEMANTIC_REVIEW_GENERIC_EXPLANATION')
    return value  # Reject malformed output; never silently repair it.


def _explanation(value, limit, missing, *, version, historical):
    if not historical and version == 1:
        return explanation(value, limit, missing)
    if type(value) is not str:
        fail(missing)
    if len(value) > limit:
        fail('SEMANTIC_REVIEW_EXPLANATION_TOO_LONG')
    if historical:
        # 009 measured minimum length after trimming U+0020 only.
        if re.search(_HISTORICAL_RETAINED_PATTERN, value, re.I | re.ASCII | re.S):
            fail('SEMANTIC_REVIEW_PROHIBITED_TEXT')
        if len(value.strip(' ')) < 25 or re.search(_write_pattern(_GENERIC_PATTERN), value, re.I | re.ASCII | re.S):
            fail('SEMANTIC_REVIEW_GENERIC_EXPLANATION')
        return value
    try:
        value.encode('utf-8')
    except UnicodeError:
        fail('SEMANTIC_REVIEW_PROHIBITED_TEXT')
    if '\x00' in value or _write_prohibited(value):
        fail('SEMANTIC_REVIEW_PROHIBITED_TEXT')
    # Both engines match dot over newlines here. Use explicit anchors and ASCII boundaries.
    if len(value.strip()) < 25 or re.search(_write_pattern(_GENERIC_PATTERN), value.translate(_REVIEW_DISCLOSURE_CASE_MAP), re.I | re.ASCII | re.S):
        fail('SEMANTIC_REVIEW_GENERIC_EXPLANATION')
    return value


def validate(kind, key, correct, options, *, version=1, historical=False):
    token = review_diag._validation.set({'validation_order': []})
    try:
        return _validate(kind, key, correct, options, version=version, historical=historical)
    except Exception as exc:
        if not isinstance(exc, ReviewContractError):
            try:
                exc.review_structure = review_diag.detail('SEMANTIC_REVIEW_UNKNOWN_RELATIONSHIP_FAILURE', relationship='UNKNOWN_RELATIONSHIP_FAILURE')
            except Exception:
                pass
        raise
    finally:
        review_diag._validation.reset(token)


def _validate(kind, key, correct, options, *, version, historical):
    review_diag.gate('TYPE_AND_KEY')
    if kind not in TYPES or type(key) is not int or not 0 <= key < 4: fail('SEMANTIC_REVIEW_TYPE_INCOMPATIBLE')
    review_diag.gate('CORRECT_EXPLANATION')
    _explanation(correct, CORRECT_LIMIT, 'SEMANTIC_REVIEW_MISSING_EXPLANATION', version=version, historical=historical)
    review_diag.gate('OPTION_COUNT')
    if not isinstance(options, list) or len(options) != 4: fail('SEMANTIC_REVIEW_WRONG_OPTION_COUNT')
    seen = set()
    for option in options:
        review_diag.gate('OPTION_FIELDS')
        if not isinstance(option, dict) or set(option) != {'option_index','assessment','explanation'}: fail('SEMANTIC_REVIEW_METADATA_MALFORMED')
        index = option['option_index']; status = option['assessment']
        review_diag.gate('OPTION_INDEX', index)
        if type(index) is not int or not 0 <= index < 4: fail('SEMANTIC_REVIEW_METADATA_MALFORMED')
        if index in seen: fail('SEMANTIC_REVIEW_DUPLICATE_OPTION_INDEX')
        seen.add(index)
        review_diag.gate('STATUS_ENUM', index, status)
        if type(status) is not str or status not in STATUSES: fail('SEMANTIC_REVIEW_INVALID_OPTION_STATUS', 'SEMANTIC_REVIEW_CORRECT_OPTION_STATUS_INVALID' if index == key else 'SEMANTIC_REVIEW_DISTRACTOR_STATUS_INVALID', relationship='CORRECT_OPTION_STATUS_INVALID' if index == key else 'DISTRACTOR_STATUS_INVALID')
        review_diag.gate('STATUS_MATRIX', index, status)
        if status not in ALLOWED[kind]: fail('SEMANTIC_REVIEW_TYPE_INCOMPATIBLE', 'SEMANTIC_REVIEW_STATUS_TYPE_INCOMPATIBLE', relationship='STATUS_TYPE_INCOMPATIBLE')
        review_diag.gate('OPTION_EXPLANATION', index, status)
        _explanation(option['explanation'], OPTION_LIMIT, 'SEMANTIC_REVIEW_MISSING_DISTRACTOR_EXPLANATION', version=version, historical=historical)
    review_diag.gate('DISTINCT_EXPLANATIONS')
    distinct = {o['explanation'].strip(' ').translate(_ASCII_LOWER) if historical else o['explanation'].strip().casefold() for o in options}
    if len(distinct) != 4: fail('SEMANTIC_REVIEW_GENERIC_EXPLANATION')
    review_diag.gate('KEY_SUPPORTED', key, next(o['assessment'] for o in options if o['option_index'] == key))
    if next(o['assessment'] for o in options if o['option_index'] == key) != 'SUPPORTED': fail('SEMANTIC_REVIEW_CORRECT_OPTION_NOT_SUPPORTED', 'SEMANTIC_REVIEW_CORRECT_OPTION_STATUS_INVALID', relationship='CORRECT_OPTION_STATUS_INVALID')
    review_diag.gate('SOLE_SUPPORTED', next((o['option_index'] for o in options if o['option_index'] != key and o['assessment'] == 'SUPPORTED'), None), 'SUPPORTED')
    if sum(o['assessment'] == 'SUPPORTED' for o in options) != 1: fail('SEMANTIC_REVIEW_MULTIPLE_SUPPORTED_OPTIONS', 'SEMANTIC_REVIEW_DISTRACTOR_STATUS_INVALID', relationship='DISTRACTOR_STATUS_INVALID')
    # Type-specific meaning is adjudicated by the existing semantic verifier.
    review_diag.gate('COMPLETE')
    return options


def provenance(passage, context, kind):
    start = passage.find(context)
    if not context or start < 0 or len(context) > (3000 if kind in ('main_idea','interpretation','implication','purpose') else 1600): fail('SEMANTIC_REVIEW_PROVENANCE_INVALID')
    return {'start': start, 'end': start + len(context), 'passage_sha256': hashlib.sha256(passage.encode('utf-8')).hexdigest(),
            'scope': 'passage' if kind in ('main_idea','interpretation','implication','purpose') else 'local'}


def metadata(question, correct, options, evidence, *, version=1):
    validate(question.question_type, question.correct_index, correct, options, version=version)
    return {'version': version, 'question_type': question.question_type, 'correct_explanation': correct,
            'options': options, 'evidence': evidence}


def stored(value, passage, key):
    return _stored(value, passage, key, version=1)


def for_write(value, passage, key):
    return _stored(value, passage, key, version=WRITE_VERSION)


def saved(value, passage, key, *, canonical=False):
    """Trusted database read only. V2 never falls back to historical rules."""
    if isinstance(value, dict) and type(value.get('version')) is int and value['version'] == WRITE_VERSION:
        return for_write(value, passage, key)
    return _stored(value, passage, key, version=1, historical=True, canonical=canonical)


def _stored(value, passage, key, *, version, historical=False, canonical=True):
    if not isinstance(value, dict) or set(value) != {'version','question_type','correct_explanation','options','evidence'}:
        fail('SEMANTIC_REVIEW_METADATA_MALFORMED')
    allowed_type = type(value['version']) is int or (historical and type(value['version']) is float)
    if not allowed_type or value['version'] != version:
        fail('SEMANTIC_REVIEW_METADATA_MALFORMED')
    validate(value['question_type'], key, value['correct_explanation'], value['options'], version=version, historical=historical)
    evidence = value['evidence']
    if not isinstance(evidence, dict) or set(evidence) != {'start','end','passage_sha256','scope'}: fail('SEMANTIC_REVIEW_PROVENANCE_INVALID')
    start, end = evidence['start'], evidence['end']
    if type(passage) is not str or type(start) is not int or type(end) is not int or not 0 <= start < end <= len(passage): fail('SEMANTIC_REVIEW_PROVENANCE_INVALID')
    proof = provenance(passage, passage[start:end], value['question_type'])
    if not canonical:
        proof.update(start=start, end=end)
    if evidence != proof: fail('SEMANTIC_REVIEW_PROVENANCE_INVALID')
    return value


def student_review(value, passage, key, selected, *, for_binding=False):
    """Whitelist projection: one selected distractor, no statuses/IDs/raw metadata."""
    value = saved(value, passage, key)
    chosen = next(o for o in value['options'] if o['option_index'] == selected)
    evidence = value['evidence']
    result = {'legacy_review': False, 'question_type': value['question_type'],
            'explanation': value['correct_explanation'], 'selected_explanation': chosen['explanation'] if selected != key else None,
            'evidence': passage[evidence['start']:evidence['end']] if evidence['scope'] == 'local' else None}
    if not for_binding and value['version'] == 1:
        # Preserve the stored review and historical native digest. Only the public
        # projection withholds unsafe fields. Missing main text uses the existing
        # deterministic answer explanation, never the SQL NULL review path.
        if _write_prohibited(result['explanation']) or not result['explanation'].strip():
            del result['explanation']
        if result['selected_explanation'] is not None and (_write_prohibited(result['selected_explanation']) or not result['selected_explanation'].strip()):
            result['selected_explanation'] = None
    return result
