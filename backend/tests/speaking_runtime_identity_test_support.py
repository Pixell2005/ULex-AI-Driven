"""Test-only loaded-code identity; never registered as an HTTP endpoint.

Identity comes from loaded code objects, never inspect.getsource or disk files.
"""
import hashlib
import json
from types import CodeType
from app.core import evaluation_diagnostics as diagnostics
from app.services import learning_review, speaking_feedback
from writing_targeted_test_support import historical_parser_code

CATEGORIES = (
    'FEEDBACK_OVERALL_SCORE_INVALID', 'FEEDBACK_CRITERION_SCORE_INVALID',
    'FEEDBACK_BREAKDOWN_SCORE_INVALID', 'FEEDBACK_CRITERION_SCORE_MISMATCH',
)


def code_identity(code):
    """Stable executable representation without filenames or line metadata."""
    def constant(value):
        if isinstance(value, CodeType): return code_identity(value)
        if isinstance(value, tuple): return [constant(item) for item in value]
        if isinstance(value, frozenset): return sorted(constant(item) for item in value)
        if isinstance(value, bytes): return {'bytes': value.hex()}
        if value is None or type(value) in (str, int, float, bool): return value
        raise TypeError('Unsupported code constant.')
    return {
        'bytecode': code.co_code.hex(), 'constants': [constant(v) for v in code.co_consts],
        'names': code.co_names, 'variables': code.co_varnames,
        'freevars': code.co_freevars, 'cellvars': code.co_cellvars,
        'args': [code.co_argcount, code.co_posonlyargcount, code.co_kwonlyargcount],
        'flags': code.co_flags, 'exception_table': code.co_exceptiontable.hex(),
    }


def runtime_identity():
    functions = (
        learning_review.parse_corrective_feedback, learning_review.SpeakingScoreInvalid.__init__,
        speaking_feedback.parse_corrective_feedback, speaking_feedback.SpeakingScoreInvalid.__init__,
        speaking_feedback.parse, speaking_feedback.evaluate, diagnostics.failure,
    )
    implementations = [code_identity(historical_parser_code(f) if f is learning_review.parse_corrective_feedback
                                     else f.__code__) for f in functions]
    parser_constants = json.dumps(implementations[0]['constants'])
    parse_constants = speaking_feedback.parse.__code__.co_consts
    exception_loaded = (speaking_feedback.SpeakingScoreInvalid is learning_review.SpeakingScoreInvalid
                        and issubclass(learning_review.SpeakingScoreInvalid, ValueError))
    semantic_loaded = (
        speaking_feedback.parse_corrective_feedback is learning_review.parse_corrective_feedback
        and ('semantic_speaking',) in parse_constants and True in parse_constants
    )
    mapping = diagnostics.PARSE_REASONS.get('Criterion score mismatch.')
    tagged = (exception_loaded and semantic_loaded
              and all(c in parser_constants and c in diagnostics.SCORE_CATEGORIES for c in CATEGORIES[:3])
              and 'SCORE_CATEGORIES' in diagnostics.failure.__code__.co_names
              and mapping == CATEGORIES[3] and all(c in diagnostics.CATEGORIES for c in CATEGORIES))
    signature_input = {'implementations': implementations,
                       'score_categories': sorted(diagnostics.SCORE_CATEGORIES),
                       'allowed_categories': sorted(diagnostics.CATEGORIES),
                       'parse_reasons': diagnostics.PARSE_REASONS,
                       'exception_identity': exception_loaded, 'semantic_identity': semantic_loaded}
    signature = hashlib.sha256(json.dumps(signature_input, sort_keys=True,
                                         separators=(',', ':')).encode()).hexdigest()[:24]
    return {'runtime_identity_version': 1, 'score_location_tagging': tagged,
            'score_categories': list(CATEGORIES), 'speaking_score_exception_loaded': exception_loaded,
            'semantic_speaking_path_loaded': semantic_loaded, 'source_signature': signature}
