"""Fixed structural facts only. No prose, I/O or semantic decisions."""
from contextvars import ContextVar
from app.core.deep_generation_diagnostics import harmless

TYPES=frozenset('detail main_idea vocabulary cause_effect inference sequence purpose interpretation implication'.split())
STATUSES=frozenset('SUPPORTED CONTRADICTED NOT_SUPPORTED PARTIAL_OR_TOO_NARROW TOO_BROAD WRONG_CONTEXTUAL_SENSE WRONG_CAUSAL_DIRECTION UNSUPPORTED_INFERENCE'.split())
SUBREASONS=frozenset(('SEMANTIC_REVIEW_'+s) for s in (
    'STATUS_TYPE_INCOMPATIBLE','CORRECT_EXPLANATION_STYLE_INCOMPATIBLE','DISTRACTOR_EXPLANATION_STYLE_INCOMPATIBLE',
    'MAIN_IDEA_STYLE_CHECK_FAILED','VOCABULARY_STYLE_CHECK_FAILED','CAUSE_EFFECT_STYLE_CHECK_FAILED',
    'INFERENCE_STYLE_CHECK_FAILED','NARROW_DETAIL_STYLE_CHECK_FAILED','CORRECT_OPTION_STATUS_INVALID',
    'DISTRACTOR_STATUS_INVALID','UNKNOWN_RELATIONSHIP_FAILURE','METADATA_SHAPE_INVALID'))
RULES=frozenset('MAIN_IDEA_MISSING_GLOBAL_SCOPE_CUE MAIN_IDEA_NARROW_DETAIL_EXPLANATION_MISSING_LIMITATION_CUE MAIN_IDEA_NARROW_DETAIL_DENIES_MENTION VOCABULARY_CONTEXT_CUE_MISSING CAUSE_EFFECT_RELATION_CUE_MISSING INFERENCE_CAUTION_CUE_MISSING INFERENCE_DIRECT_STATEMENT_PATTERN_REJECTED GENERAL_EXPLANATION_INVALID'.split())
# Retained only to interpret historical captures. No active acceptance gate emits these.
DEPRECATED_STYLE_RULES=RULES-{'GENERAL_EXPLANATION_INVALID'}
ACTIVE_STYLE_RULES=RULES-DEPRECATED_STYLE_RULES
DEPRECATED_STYLE_SUBREASONS=frozenset('SEMANTIC_REVIEW_'+s for s in ('MAIN_IDEA_STYLE_CHECK_FAILED','VOCABULARY_STYLE_CHECK_FAILED','CAUSE_EFFECT_STYLE_CHECK_FAILED','INFERENCE_STYLE_CHECK_FAILED','NARROW_DETAIL_STYLE_CHECK_FAILED'))
RELATIONSHIPS=frozenset('STATUS_TYPE_INCOMPATIBLE EXPLANATION_STYLE_INCOMPATIBLE CORRECT_OPTION_STATUS_INVALID DISTRACTOR_STATUS_INVALID METADATA_INVALID UNKNOWN_RELATIONSHIP_FAILURE'.split())
GATES=frozenset('TYPE_AND_KEY CORRECT_EXPLANATION OPTION_COUNT OPTION_FIELDS OPTION_INDEX STATUS_ENUM STATUS_MATRIX OPTION_EXPLANATION NARROW_DETAIL_STYLE DISTINCT_EXPLANATIONS KEY_SUPPORTED SOLE_SUPPORTED CORRECT_TYPE_STYLE COMPLETE'.split())
DEPRECATED_GATES=frozenset(('NARROW_DETAIL_STYLE','CORRECT_TYPE_STYLE'))
BUCKETS=frozenset('MISSING NON_STRING BLANK SHORT WITHIN_BOUND OVER_BOUND'.split())
_validation=ContextVar('semantic_review_validation_facts',default=None)

@harmless
def gate(name, index=None, assessment=None):
    state=_validation.get()
    if state is None or name not in GATES:return
    state['gate']=name
    state['option_index']=index if type(index) is int and 0<=index<4 else None
    state['assessment']=assessment if type(assessment) is str and assessment in STATUSES else None
    if len(state['validation_order'])<64:state['validation_order'].append(name)

@harmless
def detail(subreason=None, rule=None, relationship=None):
    state=_validation.get() or {}
    if subreason not in SUBREASONS:
        subreason='SEMANTIC_REVIEW_CORRECT_EXPLANATION_STYLE_INCOMPATIBLE' if state.get('gate')=='CORRECT_EXPLANATION' else 'SEMANTIC_REVIEW_DISTRACTOR_EXPLANATION_STYLE_INCOMPATIBLE' if state.get('gate')=='OPTION_EXPLANATION' else 'SEMANTIC_REVIEW_METADATA_SHAPE_INVALID'
    if relationship not in RELATIONSHIPS:
        relationship='EXPLANATION_STYLE_INCOMPATIBLE' if state.get('gate') in ('CORRECT_EXPLANATION','OPTION_EXPLANATION') else 'METADATA_INVALID'
    return {'subreason':subreason,'style_rule':rule if rule in RULES else 'GENERAL_EXPLANATION_INVALID' if relationship=='EXPLANATION_STYLE_INCOMPATIBLE' else None,
            'relationship':relationship,'option_index':state.get('option_index'),'assessment':state.get('assessment'),
            'validation_order':list(state.get('validation_order',[]))}

def text_shape(value, limit):
    # Shapes only; never retain value or stringify unknown objects.
    if value is None:return {'explanation_present':False,'explanation_length_bucket':'MISSING','explanation_style_check_result':'NOT_CHECKED'}
    if type(value) is not str:return {'explanation_present':True,'explanation_length_bucket':'NON_STRING','explanation_style_check_result':'NOT_CHECKED'}
    bucket='BLANK' if not value.strip() else 'OVER_BOUND' if len(value)>limit else 'SHORT' if len(value.strip())<25 else 'WITHIN_BOUND'
    return {'explanation_present':bool(value.strip()),'explanation_length_bucket':bucket,'explanation_style_check_result':'NOT_CHECKED'}


def safe_failure(facts):
    facts=facts if isinstance(facts,dict) else {}
    enums={'failing_question_type':TYPES,'failing_option_assessment':STATUSES,'failing_style_check':RULES,
           'failing_relationship':RELATIONSHIPS,'failure_subreason':SUBREASONS}
    result={k:v if type(v) is str and v in enums[k] else None for k,v in ((k,facts.get(k)) for k in enums)}
    for key,limit in (('failing_candidate_index',20),('failing_option_index',4)):
        value=facts.get(key);result[key]=value if type(value) is int and 0<=value<limit else None
    order=facts.get('validation_order')
    result['validation_order']=[v for v in order[:64] if type(v) is str and v in GATES] if isinstance(order,list) else []
    return result
