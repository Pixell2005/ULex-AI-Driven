"""Concise public pedagogical justifications, never model deliberation.

Semantic grounding is adjudicated by the existing verifier. This module enforces
the bounded wire/storage contract and server-owned exact context provenance.
"""
import hashlib
import re
from app.core import semantic_review_diagnostics as review_diag

CORRECT_LIMIT = 240
OPTION_LIMIT = 180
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


def validate(kind, key, correct, options):
    token = review_diag._validation.set({'validation_order': []})
    try:
        return _validate(kind, key, correct, options)
    except Exception as exc:
        if not isinstance(exc, ReviewContractError):
            try:
                exc.review_structure = review_diag.detail('SEMANTIC_REVIEW_UNKNOWN_RELATIONSHIP_FAILURE', relationship='UNKNOWN_RELATIONSHIP_FAILURE')
            except Exception:
                pass
        raise
    finally:
        review_diag._validation.reset(token)


def _validate(kind, key, correct, options):
    review_diag.gate('TYPE_AND_KEY')
    if kind not in TYPES or type(key) is not int or not 0 <= key < 4: fail('SEMANTIC_REVIEW_TYPE_INCOMPATIBLE')
    review_diag.gate('CORRECT_EXPLANATION')
    explanation(correct, CORRECT_LIMIT, 'SEMANTIC_REVIEW_MISSING_EXPLANATION')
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
        explanation(option['explanation'], OPTION_LIMIT, 'SEMANTIC_REVIEW_MISSING_DISTRACTOR_EXPLANATION')
    review_diag.gate('DISTINCT_EXPLANATIONS')
    if len({o['explanation'].strip().casefold() for o in options}) != 4: fail('SEMANTIC_REVIEW_GENERIC_EXPLANATION')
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


def metadata(question, correct, options, evidence):
    validate(question.question_type, question.correct_index, correct, options)
    return {'version': 1, 'question_type': question.question_type, 'correct_explanation': correct,
            'options': options, 'evidence': evidence}


def stored(value, passage, key):
    if not isinstance(value, dict) or set(value) != {'version','question_type','correct_explanation','options','evidence'} or type(value['version']) is not int or value['version'] != 1:
        fail('SEMANTIC_REVIEW_METADATA_MALFORMED')
    validate(value['question_type'], key, value['correct_explanation'], value['options'])
    evidence = value['evidence']
    if not isinstance(evidence, dict) or set(evidence) != {'start','end','passage_sha256','scope'}: fail('SEMANTIC_REVIEW_PROVENANCE_INVALID')
    start, end = evidence['start'], evidence['end']
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(passage): fail('SEMANTIC_REVIEW_PROVENANCE_INVALID')
    if evidence != provenance(passage, passage[start:end], value['question_type']): fail('SEMANTIC_REVIEW_PROVENANCE_INVALID')
    return value


def student_review(value, passage, key, selected):
    """Whitelist projection: one selected distractor, no statuses/IDs/raw metadata."""
    value = stored(value, passage, key)
    chosen = next(o for o in value['options'] if o['option_index'] == selected)
    evidence = value['evidence']
    return {'legacy_review': False, 'question_type': value['question_type'],
            'explanation': value['correct_explanation'], 'selected_explanation': chosen['explanation'] if selected != key else None,
            'evidence': passage[evidence['start']:evidence['end']] if evidence['scope'] == 'local' else None}
