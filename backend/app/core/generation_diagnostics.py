"""Bounded metadata-only traces. Never retain request/provider/private text."""
from contextvars import ContextVar
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from time import perf_counter
import json
import logging
import re
import threading
import uuid
from app.core import deep_generation_diagnostics as deep
from app.core.generation_failures import GENERATION_FAILURE_MESSAGES

STAGES = frozenset('REQUEST_RECEIVED REQUEST_VALIDATION MATERIAL_VALIDATION MATERIAL_LOAD AUTHORIZATION PROFILE_VALIDATION ACTION_RECOVERY HISTORY_LOAD MATERIAL_LOCATOR PDF_EXTRACTION EMPTY_SOURCE SOURCE_WINDOW PROVIDER_SETUP PROVIDER_CALL PROVIDER_ENVELOPE CANDIDATE_PARSE CANDIDATE_VALIDATION FINAL_SET_VALIDATION SEMANTIC_VERIFIER HISTORY_PREFERENCE PERSISTENCE SUCCESS'.split())
CATEGORIES = frozenset('READING_PASSAGE_NOT_SUITABLE READING_TASK_INSTRUCTION_QUESTION INVALID_STRUCTURE INVALID_REFERENCE PROVIDER_CONTRACT_FAILURE INVALID_QUESTION_COUNT INVALID_OPTIONS INVALID_CORRECT_INDEX EVIDENCE_NOT_IN_SOURCE EVIDENCE_NOT_IN_PASSAGE ANSWER_NOT_SUPPORTED NEGATION_MISMATCH QUESTION_NOT_RELEVANT BLUEPRINT_MISMATCH DIFFICULTY_MISMATCH DUPLICATE_WITHIN_SET MALFORMED_PROVIDER_ENVELOPE OTHER_VALIDATION_FAILURE'.split())
REFERENCE_REASONS = frozenset('REFERENCE_MISSING REFERENCE_MALFORMED REFERENCE_DUPLICATE REFERENCE_UNKNOWN REFERENCE_NON_ADJACENT REFERENCE_TYPE_NOT_ALLOWED REFERENCE_EXPLICIT_QUOTE_CONFLICT REFERENCE_CARDINALITY_INVALID'.split())
CODES = frozenset('request_validation material_unreadable material_insufficient material_unavailable generation_invalid generation_unavailable practice_unavailable practice_unconfirmed generation_coordination_unavailable generation_in_progress generation_recovery_required generation_claim_lost generation_deadline http_rejected unexpected_failure'.split())
ANSWER_REASONS = frozenset('ANSWER_ENTITY_MISMATCH ANSWER_NUMBER_MISMATCH ANSWER_POLARITY_MISMATCH ANSWER_ANCHOR_MISSING ANSWER_LEXICAL_SUPPORT_LOW'.split())
_current = ContextVar('generation_trace', default=None)
OUTPUT = Path(__file__).resolve().parents[2] / '.diagnostics' / 'generation.jsonl'
_logger = None
_lock = threading.Lock()

SPEAKING_CATEGORIES = frozenset('GENERATION_ENVELOPE_INVALID GENERATION_JSON_INVALID SCHEMA_FIELD_SET_INVALID TEXT_TYPE_INVALID TEXT_EMPTY TEXT_LENGTH_INVALID TEXT_CONTROL_INVALID QUOTE_NOT_FOUND QUOTE_NOT_UNIQUE LOCAL_NON_ENGLISH LOCAL_NOT_PRODUCTIVE LOCAL_YES_NO_ONLY SEMANTIC_REJECTED SEMANTIC_RESPONSE_INVALID SOURCE_UNUSABLE OTHER_VALIDATION_FAILURE NO_VALID_SPEAKING_CANDIDATE'.split())
SPEAKING_CATEGORIES = SPEAKING_CATEGORIES | {'EVIDENCE_ID_INVALID'}
TASK_CATEGORIES = frozenset('TASK_MODE_INVALID CONTEXT_REQUIREMENT_INVALID MODE_CONTEXT_MISMATCH CONTEXT_ID_SET_INVALID CONTEXT_PRIMARY_EVIDENCE_MISSING CONTEXT_IDS_OUT_OF_ORDER CONTEXT_TOO_LONG CONTEXT_SOURCE_ARTIFACT CONTEXT_CONSTRUCTION_FAILED SELF_CONTAINED_DEPENDENCY_INVALID SNAPSHOT_V2_INVALID OTHER_TASK_VALIDATION_FAILURE'.split())
SPEAKING_CATEGORIES = SPEAKING_CATEGORIES | TASK_CATEGORIES
TASK_VALIDATION_STAGES = frozenset('CONTRACT_ENUMS MODE_CONTEXT SELF_DEPENDENCY CONTEXT_IDS CONTEXT_BUILD CONTEXT_COMPACTION SNAPSHOT_V2 TASK_VALID'.split())
TASK_MODES = frozenset('PERSONAL_DESCRIPTION PERSONAL_REFLECTION CONTEXT_EXPLANATION CONTEXT_PERSONAL_COMPARISON OPINION SCENARIO_ROLEPLAY PROBLEM_SOLVING ORAL_SUMMARY DIALOGUE_RESPONSE'.split())
SPEAKING_FIELDS = frozenset(('question','instruction','source_quote','evidence_id','expected_response_context','task_mode','context_requirement','context_evidence_ids'))
SPEAKING_CHECKS = ('task_grounded','evidence_supports_task','english_suitable','cefr_suitable','speaking_suitable','answerable_from_material','not_trivia_only','not_yes_no_only','no_unsupported_source_claim','visible_context_sufficient')
VERIFIER_CATEGORIES = frozenset('VERIFIER_ENVELOPE_INVALID VERIFIER_JSON_INVALID VERIFIER_KEY_SET_INVALID VERIFIER_INDEX_INVALID VERIFIER_BOOLEAN_TYPE_INVALID VERIFIER_REASON_INVALID VERIFIER_BOOLEAN_CONSISTENCY_INVALID VERIFIER_ACCEPTED_CONSISTENCY_INVALID VERIFIER_OTHER_INVALID'.split())
VERIFIER_FIELDS = frozenset(('candidate_index','reason_code',*SPEAKING_CHECKS))
SPEAKING_REASONS = frozenset('ACCEPTED UNGROUNDED NON_ENGLISH CEFR_MISMATCH NOT_PRODUCTIVE UNANSWERABLE UNSUPPORTED_FACT INVENTED_ERROR INVALID_CORRECTION ACOUSTIC_CLAIM IRRELEVANT_EXAMPLE SCORE_MISMATCH UNSUPPORTED_PRAISE UNCERTAIN'.split())
SPEAKING_STAGES = frozenset('SPEAKING_SOURCE_SELECTION SPEAKING_GENERATION SPEAKING_GENERATION_ENVELOPE SPEAKING_GENERATION_JSON SPEAKING_LOCAL_VALIDATION SPEAKING_SEMANTIC_VERIFIER SPEAKING_CANDIDATE_ACCEPTED SPEAKING_ALTERNATIVE SPEAKING_NO_VALID_CANDIDATE'.split())
STAGES = STAGES | SPEAKING_STAGES
STAGES = STAGES | {'SPEAKING_EVIDENCE_VALID','SPEAKING_TASK_PREPARATION','SPEAKING_TASK_VALID'}
STAGES = STAGES | frozenset('RESPONSE_ENVELOPE JSON_PARSE TOP_LEVEL_FIELDS SNAPSHOT_FIELDS CANONICAL_BINDING SCRIPT_CONTENT SCRIPT_FORMAT QUESTIONS EVIDENCE KEY BLUEPRINT VERIFIER_CONTRACT VERIFIER_VERDICT SNAPSHOT_ENCODE'.split())


def speaking_observe(event, **facts):
    """One failure boundary for Speaking observation, including legacy counters.
    No arbitrary objects, exceptions or text are copied into trace output.
    """
    try:
        if event == 'attempt': begin_attempt(facts.get('number'))
        if event == 'provider_start': provider(started=True)
        if event == 'provider_return': provider(returned=True,status='success')
        _speaking_event(event,facts)
    except Exception:
        pass  # Observation cannot affect acceptance, calls, errors or persistence.


def _speaking_event(event, facts):
    trace=_current.get()
    if not trace or trace.data.get('skill')!='speaking':return
    allowed={'source_start','source_result','source_failure','attempt','provider_start','provider_return','provider_error',
        'envelope','json','prepare_start','prepare_valid','rejection_detail','rejected','semantic_start','semantic_result',
        'accepted','alternative','exhausted','fallback','quote','catalog','evidence',
        'verifier_verdict','verifier_invalid','verifier_transport','verifier_fallback',
        'task_start','task_facts','task_valid','task_failure','source_choice','alternative_hint'}
    if event not in allowed:return
    record=trace.data.setdefault('speaking',{'version':1,'calls':[],'local_rejection_count':0,
        'semantic_rejection_count':0,'generation_call_count':0,'verifier_call_count':0,'candidate_attempt_count':0})
    def bounded(key,maximum):
        value=facts.get(key)
        return max(0,min(maximum,value)) if type(value) is int else None
    category=facts.get('category')
    if not isinstance(category,str) or category not in SPEAKING_CATEGORIES:category='OTHER_VALIDATION_FAILURE'
    field=facts.get('field')
    if not isinstance(field,str) or field not in SPEAKING_FIELDS:field=None
    attempt=trace.attempt.get('speaking') if trace.attempt else None
    number=trace.attempt.get('number') if trace.attempt else None
    stage_for={'source_start':'SPEAKING_SOURCE_SELECTION','attempt':'SPEAKING_GENERATION',
        'prepare_start':'SPEAKING_LOCAL_VALIDATION','semantic_start':'SPEAKING_SEMANTIC_VERIFIER',
        'accepted':'SPEAKING_CANDIDATE_ACCEPTED','alternative':'SPEAKING_ALTERNATIVE','exhausted':'SPEAKING_NO_VALID_CANDIDATE'}
    if event in stage_for:stage(stage_for[event])
    if event=='source_start':
        record['source']={'source_outer_length':bounded('outer_length',50000),'usable_source':False}
    elif event=='source_result':
        record.setdefault('source',{}).update(speaking_block_length=bounded('block_length',4000),
            eligible_block_count=bounded('eligible_count',12000),usable_source=True)
    elif event=='source_failure':
        record.setdefault('source',{}).update(usable_source=False,source_failure_category=category)
        record['final_category']=category
    elif event=='catalog':record['catalog_item_count']=bounded('count',24)
    elif event=='source_choice':
        value=facts.get('kind')
        if type(value) is str and value in {'SPEAKING_PRACTICE','DIALOGUE','NARRATIVE','GRAMMAR_COMMUNICATIVE','VOCABULARY_COMMUNICATIVE','OTHER_USABLE'}:
            record['source_selection']={'kind':value,'candidate_count':bounded('count',64),'history_count':bounded('history_count',40)}
    elif event=='attempt' and type(number) is int and 1<=number<=2:
        record['candidate_attempt_count']=min(2,record['candidate_attempt_count']+1)
        trace.attempt['speaking']={'number':number,'provider_call_kind':'GENERATION','provider_started':False,
            'provider_returned':False,'provider_status_class':None,'envelope_valid':False,'json_valid':False,
            'local_prepare_reached':False,'local_prepare_valid':False,'rejection_category':None,'field':None,
            'task_prepare_reached':False,'task_prepare_valid':False,'task_validation_stage':None,
            'context_auto_promoted':False,
            'context_compaction_attempted':False,'context_compaction_succeeded':False,
            'canonical_context_length_bucket':'NONE',
            'snapshot_v2_reached':False,'snapshot_v2_valid':False,
            'quote_occurrence':'UNKNOWN','semantic_reached':False,'semantic_returned':False,
            'semantic_result':'NOT_REACHED','semantic_reason_code':None,'failed_checks':[], 'accepted_candidate':False,
            'verifier_envelope_valid':False,'verifier_json_valid':False,'verifier_verdict_reached':False,
            'verifier_verdict_valid':False,'verifier_invalid_category':None,'verifier_invalid_field':None,'verifier_transport_failed':False}
    kind=facts.get('kind')
    if kind not in ('GENERATION','TASK_VERIFIER'):kind=None
    if event=='provider_start' and kind and number in (1,2) and len(record['calls'])<4:
        record['calls'].append({'attempt':number,'call_kind':kind,'provider_started':True,'provider_returned':False,'provider_status_class':None})
        key='generation_call_count' if kind=='GENERATION' else 'verifier_call_count'
        record[key]=min(2,record[key]+1)
        if attempt and kind=='GENERATION':attempt['provider_started']=True
    elif event in ('provider_return','provider_error') and kind:
        last=next((c for c in reversed(record['calls']) if c['attempt']==number and c['call_kind']==kind),None)
        status='success' if event=='provider_return' else 'error'
        if last:last.update(provider_returned=event=='provider_return',provider_status_class=status)
        if attempt and kind=='GENERATION':attempt.update(provider_returned=event=='provider_return',provider_status_class=status)
        if attempt and kind=='TASK_VERIFIER' and event=='provider_return':attempt['semantic_returned']=True
    if not attempt:return
    if event in ('envelope','json') and kind=='GENERATION':
        stage('SPEAKING_GENERATION_ENVELOPE' if event=='envelope' else 'SPEAKING_GENERATION_JSON')
        if type(facts.get('valid')) is bool:attempt['envelope_valid' if event=='envelope' else 'json_valid']=facts['valid']
    elif event in ('envelope','json') and kind=='TASK_VERIFIER':
        if type(facts.get('valid')) is bool:attempt['verifier_envelope_valid' if event=='envelope' else 'verifier_json_valid']=facts['valid']
    elif event=='verifier_verdict':
        for key in ('reached','valid'):
            if type(facts.get(key)) is bool:attempt['verifier_verdict_'+key]=facts[key]
    elif event=='verifier_transport':attempt['verifier_transport_failed']=True
    elif event=='verifier_fallback':
        if not attempt['verifier_transport_failed'] and not attempt['verifier_invalid_category']:
            attempt['verifier_invalid_category']='VERIFIER_OTHER_INVALID'
    elif event=='verifier_invalid':
        value=facts.get('category');name=facts.get('field')
        attempt['verifier_invalid_category']=value if type(value) is str and value in VERIFIER_CATEGORIES else 'VERIFIER_OTHER_INVALID'
        attempt['verifier_invalid_field']=name if type(name) is str and name in VERIFIER_FIELDS else None
    elif event=='prepare_start':attempt['local_prepare_reached']=True
    elif event=='prepare_valid':
        attempt['local_prepare_valid']=True
        stage('SPEAKING_EVIDENCE_VALID')
    elif event in ('task_start','task_facts','task_valid','task_failure'):
        if event=='task_start':
            attempt['task_prepare_reached']=True
            stage('SPEAKING_TASK_PREPARATION')
        elif event=='task_valid':
            attempt['task_prepare_valid']=True
            stage('SPEAKING_TASK_VALID')
        elif event=='task_failure' and not attempt['rejection_category']:
            attempt.update(rejection_category='OTHER_TASK_VALIDATION_FAILURE',field=None)
        value=facts.get('stage')
        if type(value) is str and value in TASK_VALIDATION_STAGES:attempt['task_validation_stage']=value
        for key,values in [('task_mode',TASK_MODES),('context_requirement',{'SELF_CONTAINED','CONTEXT_GROUNDED'}),
                           ('context_length_bucket',{'EMPTY','WITHIN_LIMIT','OVER_LIMIT'}),
                           ('full_context_length_bucket',{'WITHIN_LIMIT','OVER_LIMIT'}),
                           ('canonical_context_length_bucket',{'WITHIN_LIMIT','OVER_LIMIT','NONE'}),
                           ('context_id_set_reason',{'WRONG_TYPE','COUNT_INVALID','MEMBER_TYPE_INVALID','UNKNOWN_ID','DUPLICATE','SELF_NOT_EMPTY'})]:
            value=facts.get(key)
            if type(value) is str and value in values:attempt[key]=value
        for key in ('context_ids_known','context_ids_unique','primary_evidence_included','context_ids_ordered',
                    'context_ids_adjacent','context_anchor_gap_present','context_auto_promoted',
                    'context_compaction_attempted','context_compaction_succeeded',
                    'required_anchor_coverage_valid',
                    'antecedent_expansion_used','artifact_detected','snapshot_v2_reached','snapshot_v2_valid'):
            if type(facts.get(key)) is bool:attempt[key]=facts[key]
        if type(facts.get('context_id_count')) is int:
            # 5 is the bounded overflow bucket (5+), not an exact raw count.
            attempt['context_id_count']=bounded('context_id_count',5)
            attempt['context_id_count_overflow']=facts['context_id_count']>4
        for key,maximum in [('provider_anchor_count',4),('canonical_anchor_count',4),('anchors_dropped_count',3)]:
            value=facts.get(key)
            if type(value) is int:attempt[key]=max(1 if key!='anchors_dropped_count' else 0,min(maximum,value))
    elif event=='evidence':
        if type(facts.get('valid')) is bool:attempt['evidence_id_valid']=facts['valid']
        for key,maximum in [('length',800),('index',24)]:
            if type(facts.get(key)) is int:attempt['selected_evidence_'+key]=bounded(key,maximum)
    elif event=='rejection_detail':
        attempt.update(rejection_category=category,field=field)
    elif event=='alternative_hint':
        if facts.get('hint')=='NARROW_SOURCE_REQUIREMENT':attempt['alternative_hint']='NARROW_SOURCE_REQUIREMENT'
    elif event=='rejected':
        if not attempt['rejection_category']:attempt['rejection_category']='OTHER_VALIDATION_FAILURE'
        record['local_rejection_count']=min(2,record['local_rejection_count']+1)
    elif event=='semantic_start':attempt['semantic_reached']=True
    elif event=='semantic_result':
        result=facts.get('result')
        if result not in ('ACCEPTED','REJECTED','INVALID'):return
        attempt['semantic_result']=result
        reason=facts.get('reason')
        attempt['semantic_reason_code']=None
        if result!='INVALID' and attempt['verifier_verdict_valid'] and isinstance(reason,str) and reason in SPEAKING_REASONS:attempt['semantic_reason_code']=reason
        failed=facts.get('failed_checks')
        attempt['failed_checks']=[]
        if result!='INVALID' and attempt['verifier_verdict_valid'] and isinstance(failed,(list,tuple)):
            attempt['failed_checks']=[key for key in SPEAKING_CHECKS if key in failed]
        if result!='ACCEPTED':
            attempt['rejection_category']='SEMANTIC_REJECTED' if result=='REJECTED' else 'SEMANTIC_RESPONSE_INVALID'
            if result=='REJECTED':record['semantic_rejection_count']=min(2,record['semantic_rejection_count']+1)
    elif event=='accepted':attempt['accepted_candidate']=True
    elif event=='exhausted':record['final_category']='NO_VALID_SPEAKING_CANDIDATE'
    elif event=='fallback':record['fallback_used']=True
    occurrence=facts.get('quote_occurrence')
    if isinstance(occurrence,str) and occurrence in ('ZERO','ONE','MULTIPLE','UNKNOWN'):attempt['quote_occurrence']=occurrence


def _emit(data):
    if type(data) is dict and data.get('skill')=='listening' and 'listening_native' in data:
        from app.core.listening_metadata import project
        data={**data,'listening_native':project(data['listening_native'])}
    global _logger
    with _lock:
        if _logger is None:
            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            logger = logging.getLogger('ulex.generation.metadata')
            logger.propagate = False
            logger.setLevel(logging.INFO)
            handler = RotatingFileHandler(OUTPUT, maxBytes=65536, backupCount=3, encoding='utf-8')
            handler.setFormatter(logging.Formatter('%(message)s'))
            logger.addHandler(handler)
            _logger = logger
    _logger.info(json.dumps(data, separators=(',', ':')))


class Trace:
    def __init__(self, *, full_staging=False):
        self.data = {'timestamp': datetime.now(timezone.utc).isoformat(), 'request_id': str(uuid.uuid4()),
                     'provider_call_count': 0, 'attempts': [], 'stages': [],
                     'recovery_checked': False, 'durable_action_found': False,
                     'persistence_reached': False, 'persistence_succeeded': False,
                     'hard_valid_fallback_existed': False, 'fallback_used': False}
        self.full_staging = full_staging
        if full_staging:
            self.data['environment'] = 'staging-full'
        self.attempt = None

    def note(self, fields):
        # Explicit field/type allow-list, including values supplied by validation
        # errors. Unknown fields and arbitrary strings are never stored.
        for key, value in fields.items():
            if key in ('action_id', 'material_id'):
                if self.full_staging:
                    continue
                try:
                    self.data[key] = str(uuid.UUID(str(value)))
                except (ValueError, TypeError, AttributeError):
                    pass
            elif key == 'skill' and value in ('reading','listening','writing','speaking'):
                self.data[key] = value
            elif key == 'cefr' and value in ('A1','A2','B1','B2','C1','C2'):
                self.data[key] = value
            elif key == 'verifier_failure_scope':
                if type(value) is str and value in ('QUESTIONS', 'TEXT', 'SET', 'SOURCE', 'UNKNOWN'):
                    self.data[key] = value
                else:
                    self.data.pop(key, None)
            elif key == 'generation_failure_reason' and type(value) is str and value in GENERATION_FAILURE_MESSAGES:
                self.data[key] = value
            elif key in ('extracted_characters','window_start','window_end','window_length','history_sessions','history_questions','history_scores') and type(value) is int:
                self.data[key] = max(0, min(value, 1000000))
            elif key in ('recovery_checked','durable_action_found','persistence_reached','persistence_succeeded','hard_valid_fallback_existed','fallback_used') and type(value) is bool:
                self.data[key] = value


def note(**fields):
    try:
        trace = _current.get()
        if trace:
            trace.note(fields)
    except Exception:
        pass  # Diagnostics must never change application behavior.


@deep.harmless
def passage_selection(**fields):
    """Top-level bounded selection metadata; never source text or identifiers."""
    from app.services.reading_suitability import REASONS
    trace=_current.get()
    if trace is None:return
    record={}
    enums={'selected_window_score_bucket':{'LOW','MEDIUM','HIGH'},
           'instruction_density_bucket':{'NONE','LOW','HIGH'},
           'prose_density_bucket':{'LOW','MEDIUM','HIGH'},
           'passage_selection_reason':{'SCORED_SUITABLE_CONTENT','NO_SUITABLE_CONTENT'},
           'content_type':{'PROSE','DIALOGUE'},'blueprint_support_bucket':{'LIMITED','STRONG'}}
    for key,value in fields.items():
        if key in enums and type(value) is str and value in enums[key]:record[key]=value
        elif key in ('candidate_window_count','suitable_window_count') and type(value) is int:
            record[key]=min(4096,max(0,value))
        elif key=='selected_passage_suitable' and type(value) is bool:record[key]=value
        elif key in ('passage_rejection_reason_counts','excluded_source_unit_reason_counts') and isinstance(value,dict):
            record[key]={k:min(12000,max(0,v)) for k,v in value.items() if type(k) is str and k in REASONS and type(v) is int}
    trace.data['passage_selection']=record


@deep.harmless
def passage_variety(**fields):
    trace = _current.get()
    if not trace: return
    record = {}
    for key in ('recent_passage_count', 'exact_recent_match_count', 'near_duplicate_candidate_count'):
        value = fields.get(key)
        if type(value) is int: record[key] = min(8 if key == 'recent_passage_count' else 4096, max(0, value))
    for key in ('passage_variety_checked', 'selected_passage_reused'):
        if type(fields.get(key)) is bool: record[key] = fields[key]
    enums = {'selected_passage_novelty_bucket': {'FRESH', 'MODERATE_OVERLAP', 'HIGH_OVERLAP_REUSE'},
             'selection_reason': {'FRESH_SUITABLE_CONTENT', 'BEST_AVAILABLE_SIMILAR_CONTENT', 'ONLY_SUITABLE_CONTENT_REUSED'}}
    for key, values in enums.items():
        if type(fields.get(key)) is str and fields[key] in values: record[key] = fields[key]
    trace.data['passage_variety'] = record


def stage(value):
    trace = _current.get()
    if trace and value in STAGES:
        trace.data['final_stage'] = value
        if len(trace.data['stages']) < 64:
            trace.data['stages'].append(value)
        if trace.attempt is not None:
            trace.attempt['last_stage'] = value


def error(code):
    trace = _current.get()
    if trace and code in CODES:
        trace.data['application_error_code'] = code


def at_stage(value):
    trace = _current.get()
    return trace is not None and trace.data.get('final_stage') == value


def begin_attempt(number):
    deep.attempt(number)
    trace = _current.get()
    if trace and type(number) is int and 1 <= number <= 3:
        trace.attempt = {'number':number, 'provider_started':False, 'provider_returned':False,
                         'candidate_count_returned':0, 'candidate_count_parsed':0,
                         'candidate_count_retained':0, 'history_similar_questions':0,
                         'rejections':{}, 'selection_failures':{}, 'attempt_failures':{},
                         'answer_failures':{}, 'answer_anchor_count':0, 'supported_anchor_count':0}
        trace.attempt.update({key:0 for key in (
            'source_unit_count_available','source_ids_requested_count','source_ids_returned_count',
            'source_ids_valid_count','source_ids_unknown_count','passage_unit_count',
            'passage_ids_returned_count','passage_ids_valid_count','passage_ids_unknown_count',
            'candidate_reference_failures','malformed_reference_count','derived_passage_reference_count')})
        trace.attempt.update({key:0 for key in ('passage_source_unit_count','passage_character_count',
            'candidate_evidence_reference_count','candidate_evidence_reference_valid_count',
            'candidate_evidence_reference_failure_count','candidate_multi_unit_reference_count')})
        trace.attempt.update({key:False for key in (
            'shared_passage_reference_failure','legacy_quote_path_used','evidence_id_path_used')})
        trace.attempt.update(reading_passage_server_selected=False,provider_selects_passage=False)
        trace.attempt.update(reference_failures={}, reference_facts=[])
        trace.attempt['retained_blueprint_types_after_attempt']=[]
        trace.attempt.update(history_variety_checked=False,history_variety_triggered=None,
            pending_candidate_count_before_history_check=0,complete_blueprint_before_history_check=None,
            history_comparison_count=0)
        trace.data['attempts'].append(trace.attempt)


def counts(**fields):
    trace = _current.get()
    if trace and trace.attempt is not None:
        for key, value in fields.items():
            if key in ('candidate_count_returned','candidate_count_parsed','candidate_count_retained','history_similar_questions') and type(value) is int:
                trace.attempt[key] = max(0, min(value, 1000))


def retained_types(kinds):
    """Enum-only normal/private progression; diagnostic failures are harmless."""
    try:
        allowed={'detail','main_idea','vocabulary','cause_effect','inference',
                 'sequence','purpose','interpretation','implication'}
        checked=list(dict.fromkeys(kind for kind in kinds if isinstance(kind,str) and kind in allowed))[:5]
        trace=_current.get()
        if trace and trace.attempt is not None:
            trace.attempt['retained_blueprint_types_after_attempt']=checked
            deep.retained_types(trace.attempt['number'],checked)
    except Exception:pass


def answer_check(total,supported,reason=None):
    trace=_current.get()
    if trace and trace.attempt is not None:
        for key,value in [('answer_anchor_count',total),('supported_anchor_count',supported)]:
            if type(value) is int:trace.attempt[key]=min(1000,trace.attempt[key]+max(0,value))
        if reason in ANSWER_REASONS:
            values=trace.attempt['answer_failures'];values[reason]=min(1000,values.get(reason,0)+1)


def references(**fields):
    """Aggregate-only evidence contract metadata; never store IDs or text."""
    trace = _current.get()
    if not trace or trace.attempt is None:
        return
    additive = {'source_ids_returned_count','source_ids_valid_count','source_ids_unknown_count',
                'passage_ids_returned_count','passage_ids_valid_count','passage_ids_unknown_count',
                'candidate_reference_failures','malformed_reference_count','derived_passage_reference_count',
                'candidate_evidence_reference_count','candidate_evidence_reference_valid_count',
                'candidate_evidence_reference_failure_count','candidate_multi_unit_reference_count'}
    snapshots = {'source_unit_count_available','source_ids_requested_count','passage_unit_count',
                 'passage_source_unit_count','passage_character_count'}
    flags = {'shared_passage_reference_failure','legacy_quote_path_used','evidence_id_path_used',
             'reading_passage_server_selected','provider_selects_passage'}
    for key, value in fields.items():
        if key in additive | snapshots and type(value) is int:
            limit=3000 if key=='passage_character_count' else 12000 if key=='source_unit_count_available' else 1000
            trace.attempt[key] = min(limit, max(0,value) + (trace.attempt.get(key,0) if key in additive else 0))
        elif key in flags and type(value) is bool:
            trace.attempt[key] = trace.attempt.get(key,False) or value
        elif key == 'shared_passage_reference_reason' and value in ('missing','malformed','unknown','duplicate','too_long'):
            trace.attempt[key] = value


def reference_result(reason=None, **facts):
    """Fixed bounded structure only. No IDs, text, or caller-supplied strings."""
    checked={}
    if type(facts.get('reference_count')) is int:
        checked['reference_count']=max(0,min(1000,facts['reference_count']))
    for key in ('duplicate_reference_flag','adjacent_reference_flag',
                'multi_unit_allowed_for_type','explicit_quote_present','explicit_quote_consistent'):
        if type(facts.get(key)) is bool:checked[key]=facts[key]
    if reason in REFERENCE_REASONS:checked['subreason']=reason
    deep.reference_result(checked)
    trace=_current.get()
    if trace and trace.attempt is not None:
        if len(trace.attempt['reference_facts'])<10:trace.attempt['reference_facts'].append(checked)
        if reason in REFERENCE_REASONS:
            counts=trace.attempt['reference_failures']
            counts[reason]=min(1000,counts.get(reason,0)+1)


def provider(started=False, returned=False, status=None):
    trace = _current.get()
    if trace and trace.attempt is not None:
        if started:
            trace.data['provider_call_count'] += 1
            trace.attempt['provider_started'] = True
        if returned:
            trace.attempt['provider_returned'] = True
        if status in ('success','timeout','rate_limited','server_error','authentication_error','api_error','malformed_response'):
            trace.attempt['provider_status_class'] = status


def invalid(message, category):
    # Preserve the preexisting exception type/message; fixed metadata only.
    exc = ValueError(message)
    exc.diagnostic_category = category if category in CATEGORIES else 'OTHER_VALIDATION_FAILURE'
    return exc


def reject(category, scope='candidate'):
    if scope=='candidate':deep.rejected(category if category in CATEGORIES else 'OTHER_VALIDATION_FAILURE')
    trace = _current.get()
    if trace and trace.attempt is not None:
        category = category if category in CATEGORIES else 'OTHER_VALIDATION_FAILURE'
        key = {'candidate':'rejections', 'selection':'selection_failures', 'attempt':'attempt_failures'}.get(scope, 'attempt_failures')
        values = trace.attempt[key]
        values[category] = min(values.get(category,0) + 1, 1000)


def rejected_exception(exc, scope='candidate'):
    # No str(exc), repr(exc), provider body, or traceback is recorded.
    reject(getattr(exc, 'diagnostic_category', 'OTHER_VALIDATION_FAILURE'), scope)


@deep.harmless
def renewal(started_at, started, *, status, exception_category=None, http_status=None):
    trace = _current.get()
    if trace is None or status not in ('RENEWED', 'LOST', 'INVALID_RESPONSE', 'ERROR', 'CANCELLED'):
        return
    events = trace.data.setdefault('singleflight_renewals', [])
    # The 600-second request deadline and 20-second interval permit fewer than 32 renewals.
    if len(events) >= 32:
        return
    events.append({
        'started_at': started_at.isoformat(),
        'duration_ms': max(0, round((perf_counter() - started) * 1000)),
        'rpc_status': status,
        'exception_category': exception_category if exception_category in (
            None, 'TIMEOUT', 'TRANSPORT_ERROR', 'CONTEXT_REJECTED',
            'INVALID_RESPONSE', 'RPC_HTTP_ERROR', 'OTHER_EXCEPTION',
        ) else 'OTHER_EXCEPTION',
        'http_status': http_status if type(http_status) is int and 100 <= http_status <= 599 else None,
        'cancelled_by_renewal': status in ('LOST', 'INVALID_RESPONSE', 'ERROR'),
    })


def _safe_failed_checks(checks, allowed):
    if type(checks) is list:
        return sorted({key for key in checks[:len(allowed)] if type(key) is str and key in allowed})
    return None


def _production_summary(trace, railway_request_id):
    data = trace.data
    skill = data.get('skill')
    stage_name = data.get('final_stage')
    call_count = data['provider_call_count']
    reason = verdict = question_index = None
    verifier_details = {}
    if skill in ('reading', 'listening'):
        if skill == 'reading':
            from app.core.reading_generation_diagnostics import CHECKS as allowed_checks, CODES as reasons
        else:
            from app.core.listening_generation_diagnostics import CHECKS as allowed_checks, CODES as reasons, SCRIPT_REASONS, PARSER_REASONS
            from app.core.listening_metadata import _safe_verifier_reasons

        attempts = data.get(f'{skill}_native', {}).get('attempts', [])
        if attempts:
            attempt = attempts[-1]
            stage_name = attempt.get('first_failed_stage') or stage_name
            candidate = attempt.get('local_validation_rejection_code')
            if candidate in reasons:
                reason = candidate
            verdict = attempt.get('verifier_verdict_category')
            if stage_name == 'VERIFIER_VERDICT':
                verifier_details['failed_checks'] = _safe_failed_checks(
                    attempt.get('verifier_failed_check_category'), allowed_checks)
                if 'verifier_failure_scope' in data:
                    verifier_details['failure_scope'] = data['verifier_failure_scope']
            if skill == 'reading':
                index = attempt.get('question_index')
                if stage_name == 'VERIFIER_VERDICT' and type(index) is int and 0 <= index < 5:
                    question_index = index
            else:
                ordinal = attempt.get('current_question')
                if ordinal in ('Q1', 'Q2', 'Q3', 'Q4', 'Q5'):
                    question_index = int(ordinal[1]) - 1
                for key, allowed in (('script_parser_reason', PARSER_REASONS), ('script_validation_reason', SCRIPT_REASONS)):
                    if stage_name in ('SCRIPT_CONTENT', 'SCRIPT_FORMAT') and attempt.get(key) in allowed:
                        reason = attempt[key]
                        break
                if stage_name == 'VERIFIER_VERDICT':
                    details = _safe_verifier_reasons(attempt.get('verifier_failure_reasons'),
                                                     verifier_details['failed_checks'] or [])
                    if details:
                        reason = details[0]['reason_code']
                        question_index = details[0]['question_index']
                    elif attempt.get('verifier_failed_questions'):
                        ordinal = attempt['verifier_failed_questions'][0].get('ordinal')
                        if ordinal in ('Q1', 'Q2', 'Q3', 'Q4', 'Q5'):
                            question_index = int(ordinal[1]) - 1
    elif skill in ('writing', 'speaking'):
        facts = data.get(f'{skill}_native_pdf', {})
        if skill == 'writing':
            from app.services.writing_pdf import REQUIREMENT_END_INCOMPLETE, REASONS, VERIFIER_FLAGS
            reasons = (*REASONS, REQUIREMENT_END_INCOMPLETE)
            allowed_checks = VERIFIER_FLAGS
        else:
            from app.services.speaking_pdf import CHECKS as allowed_checks, REASONS as reasons
        indexes = facts.get('failed_requirement_indexes')
        verifier_details = {
            'failed_checks': _safe_failed_checks(facts.get('failed_checks'), allowed_checks),
            'failed_requirement_indexes': sorted({index for index in indexes[:4]
                                                  if type(index) is int and 1 <= index <= 4})
            if type(indexes) is list else None,
        }
        candidate = facts.get('reason')
        if candidate in reasons or candidate in ('TASK_INVALID', 'VERIFIER_CHECKS_FAILED'):
            reason = candidate
        verdict = facts.get('reported_verdict')
    reason = data.get('generation_failure_reason', reason)
    if reason is None:
        reason = {
            'PROVIDER_SETUP': 'PROVIDER_SETUP_INVALID',
            'RESPONSE_ENVELOPE': 'PROVIDER_ENVELOPE_INVALID',
            'JSON_PARSE': 'JSON_INVALID',
            'CANDIDATE_VALIDATION': 'TASK_INVALID',
            'VERIFIER_CONTRACT': 'VERIFIER_SCHEMA_INVALID',
        }.get(stage_name, 'UNKNOWN_VALIDATION')
    return {
        'event': 'ulex_generation_invalid',
        'request_id': data['request_id'],
        'railway_request_id': railway_request_id if re.fullmatch(r'[A-Za-z0-9_-]{22}', railway_request_id) else None,
        'action_id': data.get('action_id'),
        'skill': skill,
        'cefr': data.get('cefr'),
        'stage': stage_name if stage_name in STAGES else None,
        'reason_code': reason,
        'verifier_verdict': verdict if verdict in ('SUPPORTED', 'UNSUPPORTED', 'UNCERTAIN') else None,
        'question_index': question_index,
        'provider_call_count': call_count,
        **verifier_details,
    }


async def middleware(request, call_next):
    from app.core.config import settings
    environment = settings.APP_ENV.strip().lower()
    production = environment == 'production' and settings.GENERATION_PRODUCTION_DIAGNOSTICS
    local = settings.GENERATION_DIAGNOSTICS and environment in ('development', 'test', 'staging-full')
    if request.method != 'POST' or request.url.path != '/api/ai/exercise' or not (production or local):
        return await call_next(request)
    full_staging = environment == 'staging-full'
    trace = Trace(full_staging=full_staging)
    token = _current.set(trace)
    deep_token = None if production or full_staging else deep.start(trace.data['request_id'])
    stage('REQUEST_RECEIVED')
    try:
        response = await call_next(request)
        trace.data['http_result'] = response.status_code
        if response.status_code < 400:
            stage('SUCCESS')
        elif 'application_error_code' not in trace.data:
            error('http_rejected')
        if not production:
            response.headers['X-ULex-Request-ID'] = trace.data['request_id']
        return response
    except Exception:
        trace.data['http_result'] = 500
        error('unexpected_failure')
        raise
    finally:
        if deep_token is not None:
            deep.finish(deep_token)
        try:
            if not production:
                _emit(trace.data)
            elif trace.data.get('http_result') == 422 and trace.data.get('application_error_code') == 'generation_invalid':
                summary = _production_summary(trace, request.headers.get('x-railway-request-id', ''))
                print(json.dumps(summary, separators=(',', ':')), flush=True)
        except Exception:
            # File failure never masks a result or emits private exception data.
            logging.getLogger('ulex').warning('Generation metadata output unavailable')
        _current.reset(token)


@deep.harmless
def semantic_called():
    trace = _current.get()
    if trace:
        trace.data['semantic_verifier'] = {'verifier_called': True, 'candidate_count_verified': 0,
            'supported_count': 0, 'contradicted_count': 0, 'uncertain_count': 0,
            'unique_answer_failure_count': 0, 'reason_code_counts': {},
            'retained_blueprint_types_after_verification': []}


@deep.harmless
def semantic_results(total, summary, reasons, kinds):
    # Imported lazily to avoid circular service imports. No arbitrary text allowed.
    from app.services.reading_semantics import REASONS
    trace = _current.get()
    if trace:
        trace.data.setdefault('semantic_verifier', {}).update({
            'candidate_count_verified': min(20, max(0, total)),
            'supported_count': min(20, summary['SUPPORTED']),
            'contradicted_count': min(20, summary['CONTRADICTED']),
            'uncertain_count': min(20, summary['UNCERTAIN']),
            'unique_answer_failure_count': min(20, summary['unique_failure']),
            'reason_code_counts': {reason: min(20, reasons[reason]) for reason in REASONS if reasons[reason]},
            'retained_blueprint_types_after_verification': list(dict.fromkeys(
                kind for kind in kinds if kind in {'detail','main_idea','vocabulary','cause_effect',
                'inference','sequence','purpose','interpretation','implication'}))[:5]})
