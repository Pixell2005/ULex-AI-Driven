"""Bounded reason/type/verdict contract shared by prompt, schema and parser."""
from types import MappingProxyType

VERDICTS = ('SUPPORTED', 'CONTRADICTED', 'UNCERTAIN')
POSITIVE = ('SUPPORTED_PARAPHRASE', 'SUPPORTED_CONTEXTUAL_DEFINITION',
            'SUPPORTED_MAIN_IDEA', 'SUPPORTED_CAUSAL_RELATION',
            'SUPPORTED_CONSERVATIVE_INFERENCE')
NEGATIVE = ('WRONG_ENTITY', 'WRONG_QUANTITY', 'WRONG_TIME',
            'NEGATION_CONTRADICTION', 'DIRECTION_CONTRADICTION',
            'UNSUPPORTED_CAUSAL_RELATION', 'UNSUPPORTED_MOTIVE_OR_PREFERENCE',
            'WRONG_CONTEXTUAL_SENSE', 'OVERBROAD_CLAIM',
            'MULTIPLE_DEFENSIBLE_OPTIONS', 'INSUFFICIENT_SUPPORT')
REASONS = POSITIVE + NEGATIVE

# Shared negative reasons apply to every type. Positive reasons describe the
# question's task, not just whether its answer string occurs in context.
_positive_by_type = {
    'detail': ('SUPPORTED_PARAPHRASE',),
    'vocabulary': ('SUPPORTED_CONTEXTUAL_DEFINITION',),
    'main_idea': ('SUPPORTED_MAIN_IDEA',),
    'cause_effect': ('SUPPORTED_CAUSAL_RELATION',),
    'inference': ('SUPPORTED_CONSERVATIVE_INFERENCE',),
    'sequence': ('SUPPORTED_PARAPHRASE',),
    'purpose': ('SUPPORTED_PARAPHRASE',),
    'interpretation': ('SUPPORTED_PARAPHRASE',),
    'implication': ('SUPPORTED_CONSERVATIVE_INFERENCE',),
}
REASON_MATRIX = MappingProxyType({kind: MappingProxyType({
    'SUPPORTED': reasons, 'CONTRADICTED': NEGATIVE, 'UNCERTAIN': NEGATIVE,
}) for kind, reasons in _positive_by_type.items()})


def allowed_reasons(kind, verdict):
    return REASON_MATRIX.get(kind, {}).get(verdict, ())


def reason_instructions():
    lines = ['EXACT REASON CONTRACT: choose reason_code by the supplied '
             'question_type and semantic_verdict, never by answer wording alone.']
    groups = {}
    for kind, matrix in REASON_MATRIX.items():
        for verdict, reasons in matrix.items():
            groups.setdefault((verdict, reasons), []).append(kind)
    for (verdict, reasons), kinds in groups.items():
        lines.append(f'{", ".join(kinds)} / {verdict}: {", ".join(reasons)}.')
    lines.append('A detail answer copied from context is still factual support: '
                 'use SUPPORTED_PARAPHRASE, not SUPPORTED_CONTEXTUAL_DEFINITION. '
                 'The latter is reserved for vocabulary contextual sense. '
                 'Never change a verdict merely to fit a reason code.')
    return '\n'.join(lines)
