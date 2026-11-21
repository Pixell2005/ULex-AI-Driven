"""Reading transport schema and authoritative mechanical candidate guards.

No repairs, coercion, semantic relaxation, or additional provider requests.
"""
from app.core import generation_diagnostics as diag
from app.services.reading_reference_contract import REFERENCE_CARDINALITY, reference_limits

OPTION_COUNT = 4
CANDIDATE_COUNT = 10
# Explicit known compatible base models; unknown/fine-tuned models keep JSON
# mode and the same authoritative local guards. Never probe a paid endpoint.
STRICT_MODELS = frozenset(('gpt-4o-mini', 'gpt-4o-mini-2024-07-18',
                          'gpt-4o', 'gpt-4o-2024-08-06', 'gpt-4o-2024-11-20'))


def response_format(model, selection, kinds, band):
    if model not in STRICT_MODELS:
        return {'type': 'json_object'}
    def obj(properties):
        return {'type':'object', 'properties':properties,
                'required':list(properties), 'additionalProperties':False}
    def question_branch(branch_kinds, minimum, maximum):
        return obj({
        'question_index':{'type':'integer','minimum':0,'maximum':9},
        'question_type':{'type':'string','enum':branch_kinds},
        'difficulty':{'type':'string','enum':[band]},
        'question':{'type':'string','pattern':r'\S'},
        'options':{'type':'array','minItems':OPTION_COUNT,'maxItems':OPTION_COUNT,
                   'items':{'type':'string','pattern':r'\S'}},
        'correct_index':{'type':'integer','minimum':0,'maximum':OPTION_COUNT-1},
        'evidence':obj({
            'evidence_ids':{'type':'array','minItems':minimum,'maxItems':maximum,
                            'items':{'type':'string','enum':[u['id'] for u in selection.catalog]}},
            'answer_support':{'type':'string','pattern':r'^[\s\S]{1,500}$'},
        }),
        })
    groups = {}
    for kind in kinds:
        if kind not in REFERENCE_CARDINALITY:
            raise diag.invalid('Invalid Reading blueprint','BLUEPRINT_MISMATCH')
        groups.setdefault(reference_limits(kind), []).append(kind)
    if not groups:
        raise diag.invalid('Invalid Reading blueprint','BLUEPRINT_MISMATCH')
    question = {'anyOf': [question_branch(branch_kinds, minimum, maximum)
                         for (minimum, maximum), branch_kinds in groups.items()]}
    # Cardinality is enforced per type on the wire. Normalized uniqueness,
    # adjacency and text bounds stay local; no unsupported conditionals.
    schema = obj({'questions':{'type':'array','minItems':1,'maxItems':CANDIDATE_COUNT,'items':question}})
    return {'type':'json_schema','json_schema':{'name':'ulex_reading_candidates','strict':True,'schema':schema}}


def validate_candidate(row, band):
    """Run before evidence resolution so option defects cannot be masked by IDs.

    Legacy quote fixtures remain a safe resolver compatibility path. Newly
    requested provider output always has the strict local-ID evidence schema.
    """
    from app.services.exercise_design import normalize
    options = row.get('options')
    if (not isinstance(options,list) or len(options)!=OPTION_COUNT
        or any(not isinstance(v,str) or not normalize(v) or len(v)>500 for v in options)
        or len({normalize(v) for v in options})!=OPTION_COUNT):
        raise diag.invalid('Reading provider options contract failed','INVALID_OPTIONS')
    key=row.get('correct_index')
    if type(key) is not int or not 0<=key<OPTION_COUNT:
        raise diag.invalid('Reading provider key contract failed','INVALID_CORRECT_INDEX')
    if row.get('difficulty')!=band:
        raise diag.invalid('Reading provider difficulty contract failed','DIFFICULTY_MISMATCH')
    question=row.get('question')
    if not isinstance(question,str) or not normalize(question) or len(question)>1000:
        raise diag.invalid('Reading provider question contract failed','INVALID_STRUCTURE')
    from app.services.reading_suitability import task_question
    if task_question(question):
        raise diag.invalid('Reading comprehension question required','READING_TASK_INSTRUCTION_QUESTION')
    evidence=row.get('evidence')
    if isinstance(evidence,dict) and 'answer_support' in evidence:
        support=evidence['answer_support']
        if not isinstance(support,str) or not normalize(support) or len(support)>500:
            raise diag.invalid('Reading provider support contract failed','INVALID_STRUCTURE')
