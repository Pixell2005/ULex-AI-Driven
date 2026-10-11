"""Canonical cardinality only; semantic context/adjacency rules stay separate."""
from types import MappingProxyType

REFERENCE_CARDINALITY = MappingProxyType({
    'detail': (1, 1), 'vocabulary': (1, 1), 'main_idea': (1, 2),
    'cause_effect': (1, 2), 'inference': (1, 2), 'sequence': (1, 1),
    'purpose': (1, 1), 'interpretation': (1, 1), 'implication': (1, 1),
})
MAX_EVIDENCE_UNITS = max(maximum for _, maximum in REFERENCE_CARDINALITY.values())


def reference_limits(kind):
    # Preserve the resolver's prior fail-closed one-unit limit for unknown types;
    # actual generation/preparation separately rejects unknown blueprint types.
    return REFERENCE_CARDINALITY.get(kind, (1, 1))


def reference_rules(kinds):
    return {kind: {'minItems': reference_limits(kind)[0],
                   'maxItems': reference_limits(kind)[1],
                   'multi_unit_allowed': reference_limits(kind)[1] > 1}
            for kind in kinds}


def reference_instructions(kinds):
    rules = []
    for kind, limits in reference_rules(kinds).items():
        minimum, maximum = limits['minItems'], limits['maxItems']
        cardinality = f'EXACTLY {minimum}' if minimum == maximum else f'{minimum} to {maximum}'
        rules.append(f'{kind}: {cardinality} evidence_ids')
    return 'Evidence cardinality by question_type: ' + '; '.join(rules) + '. '
