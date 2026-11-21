"""Explicit synthetic verifier wire fixtures, never a production validator mock.

Legacy transport tests use SUPPORTED for their invented positive fixtures only.
Grounding tests independently supply negative, uncertain and malformed verdicts.
These wires do not establish model accuracy or Teacher validation.
"""
import json


def supported(count, packet=None):
    # Explicit positive wire fixture, not an entailment oracle. Negative tests
    # deliberately send these same optimistic flags to the real production guard.
    units = json.loads(packet['messages'][1]['content'])['source_units'] if packet else [{'index': 0}]
    return {'verdict': 'SUPPORTED', 'reason_code': 'SUPPORTED',
        'source_substantive': True, 'objective_supported': True, 'answerable': True,
        'cefr_suitable': True, 'english_suitable': True,
        'requirements': [{'index': i, 'verdict': 'SUPPORTED', 'response_origin': 'SOURCE',
                          'unstated_external_knowledge': False, 'support_level': 'SUBSTANTIVE',
                          'evidence_units': [u['index'] for u in units[:8]]} for i in range(count)]}


def is_verifier(packet):
    return 'ULEX_WRITING_GROUNDING_V1' in packet['messages'][0]['content']


def verifier_wire(packet):
    return supported(len(json.loads(packet['messages'][1]['content'])['requirements']), packet)
