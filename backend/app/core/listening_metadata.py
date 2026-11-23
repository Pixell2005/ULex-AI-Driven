"""Listening v2 primitive-only observation. Never retain provider/candidate objects."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import json
import hashlib
import re
import uuid
from app.core import generation_diagnostics as diag

MAX_BYTES=16384
STAGES=frozenset('PROVIDER_CALL RESPONSE_ENVELOPE JSON_PARSE TOP_LEVEL_FIELDS SNAPSHOT_FIELDS CANONICAL_BINDING SCRIPT_CONTENT SCRIPT_FORMAT QUESTIONS EVIDENCE KEY BLUEPRINT VERIFIER_CONTRACT VERIFIER_VERDICT SNAPSHOT_ENCODE PERSISTENCE'.split())
OUTCOMES=frozenset(('RUNNING','REJECTED','ERROR','ACCEPTED','CANCELLED'))
FIELD_STATES=frozenset(('ABSENT','NULL','INVALID','ZERO','VALID'))
CONTAINER_STATES=FIELD_STATES-{'ZERO'}
VALUE_STATES=frozenset(('NOT_REACHED','RUNNING','PASS','FAIL'))
COMPLETIONS=frozenset(('NOT_OBSERVED','COMPLETE','INCOMPLETE','ERROR','INVALID','UNKNOWN','CANCELLED','QUEUED','IN_PROGRESS'))
MAPPINGS=frozenset(('RAW_EXACT','WHITESPACE_ONLY_MAPPED','NO_CONTIGUOUS_MATCH','INVALID_INPUT','OVER_LIMIT'))
TEXT_BUCKETS=frozenset(('NOT_OBSERVED','BELOW_1000','FROM_1000_TO_3999','FROM_4000_TO_7999','FROM_8000_TO_15999','FROM_16000_TO_32767','AT_LEAST_32768'))
CONTENT_FIELDS=frozenset(('objective','script'))
CONTENT_REASONS=frozenset(('TYPE_INVALID','EMPTY','TOO_LONG','CONTROL_CHARACTER','BARE_CR','UNKNOWN'))
SCRIPT_POINTS=frozenset(('PARSED_SCRIPT','FROZEN_INPUT','FROZEN_OUTPUT'))
CONTRACT_HASHES=('prompt_sha256','schema_sha256','pedagogy_sha256','loaded_code_sha256','config_sha256')
VERIFIER_REASON_CHECKS = {
    'CEFR_TOO_EASY': 'cefr_suitable',
    'CEFR_TOO_HARD': 'cefr_suitable',
    'DISTRACTORS_OVERLAP': 'distractors_distinct',
}
MAX_VERIFIER_REASONS = 18  # Three codes at five question positions or set level.
_MISSING=object()
_validating=ContextVar('listening_metadata_validation',default=False)

def harmless(fn):
    @wraps(fn)
    def wrapper(*args,**kwargs):
        try:return fn(*args,**kwargs)
        except Exception:return None
    return wrapper

def _state():
    trace=diag._current.get()
    if trace is None or trace.data.get('skill')!='listening':return None,None
    record=trace.data.get('listening_native')
    if type(record) is not dict:return None,None
    number=(trace.attempt or {}).get('number')
    attempt=next((a for a in record.get('attempts',[]) if a.get('attempt')==number),None)
    return record,attempt

@harmless
def initialize():
    r,a=_state()
    if r is None:return
    r['version']=2;r.setdefault('calls',[]);r.setdefault('overflow',False)
    if a is not None:
        for key,value in {'first_failed_stage':None,'last_reached_stage':None,'terminal_outcome':'RUNNING',
                          'schema_validation_scope':'LEGACY_MARKER_NOT_FULL_VALIDATION',
                          'top_level_fields_status':'NOT_REACHED','local_validation_status':'NOT_REACHED',
                          'verifier_contract_status':'NOT_REACHED','script_preserved':None,
                          'events':[],'evidence':[],'verifier_failed_questions':[]}.items():a.setdefault(key,value)

@harmless
def stage(value,question=None):
    r,a=_state()
    if a is None or value not in STAGES:return
    a['last_reached_stage']=value
    a['current_question']=f'Q{question}' if type(question) is int and 1<=question<=5 else None
    # First-occurrence history; call records retain ordered role/ordinal status.
    if value not in a['events']:
        if len(a['events'])<24:a['events'].append(value)
        else:r['overflow']=True
    diag.stage(value)

@harmless
def validation_stage(value,question=None):
    if _validating.get():stage(value,question)

@contextmanager
def validating():
    token=_validating.set(True)
    try:
        yield
    finally:_validating.reset(token)

@harmless
def local_passed():
    _,a=_state()
    if a is not None:a['local_validation_status']='PASS'

@harmless
def failed(outcome='REJECTED'):
    r,a=_state()
    if a is None:return
    value=a.get('last_reached_stage')
    if a['first_failed_stage'] is None:a['first_failed_stage']=value if value in STAGES else None
    a['terminal_outcome']=outcome if outcome in OUTCOMES else 'ERROR'
    if value in ('SNAPSHOT_FIELDS','CANONICAL_BINDING','SCRIPT_CONTENT','SCRIPT_FORMAT','QUESTIONS','EVIDENCE','KEY','BLUEPRINT','SNAPSHOT_ENCODE'):a['local_validation_status']='FAIL'
    if value=='TOP_LEVEL_FIELDS':a['top_level_fields_status']='FAIL'
    if value=='VERIFIER_CONTRACT':a['verifier_contract_status']='FAIL'
    if value=='EVIDENCE':
        for row in a['evidence']:
            if row['ordinal']==a.get('current_question'):row['failure_stage']='EVIDENCE'

@harmless
def accepted():
    _,a=_state()
    if a is not None:a['terminal_outcome']='ACCEPTED'

@harmless
def top_passed():
    _,a=_state()
    if a is not None:a['top_level_fields_status']='PASS'

@harmless
def contract_passed(rows):
    _,a=_state()
    if a is None:return
    a['verifier_contract_status']='PASS'
    a['verifier_failed_questions']=[{'ordinal':f'Q{i+1}','failed':[k for k in ('supported','audible_answer') if row[k] is False]}
        for i,row in enumerate(rows[:5]) if any(row[k] is False for k in ('supported','audible_answer'))]

def _safe_verifier_reasons(rows, failed_checks):
    if type(rows) is not list:
        return []
    seen = set()
    safe = []
    for row in rows[:MAX_VERIFIER_REASONS]:
        if type(row) is not dict or row.keys() != {'reason_code', 'question_index'}:
            continue
        code, index = row['reason_code'], row['question_index']
        check = VERIFIER_REASON_CHECKS.get(code) if type(code) is str else None
        if check is None or check not in failed_checks:
            continue
        if index is not None and (type(index) is not int or not 0 <= index < 5):
            continue
        pair = (code, index)
        if pair not in seen:
            seen.add(pair)
            safe.append({'reason_code': code, 'question_index': index})
    return safe


@harmless
def verifier_rejection_reasons(rows, failed_checks):
    _, attempt = _state()
    if attempt is not None:
        reasons = _safe_verifier_reasons(rows, failed_checks)
        if reasons:
            attempt['verifier_failure_reasons'] = reasons


def _path(value,*keys):
    for key in keys:
        if value is _MISSING or value is None:return value
        if type(value) is not dict:return False  # Invalid parent, never a numeric zero.
        value=value.get(key,_MISSING)
    return value

def number(value):
    if value is _MISSING:return {'state':'ABSENT'}
    if value is None:return {'state':'NULL'}
    if type(value) is not int or not 0<=value<=1000000:return {'state':'INVALID'}
    return {'state':'ZERO' if value==0 else 'VALID','value':value}

def presence(value):
    return 'ABSENT' if value is _MISSING else 'NULL' if value is None else 'VALID' if type(value) is dict else 'INVALID'

def _call(r,a,role):
    return next((c for c in reversed(r['calls']) if c['attempt']==a['attempt'] and c['role']==role),None)

@harmless
def begin_call(role,limit,*,phase=None):
    r,a=_state()
    if a is None or role not in ('generation','verifier'):return
    stage('PROVIDER_CALL')
    if len(r['calls'])>=4:r['overflow']=True;return
    trace=diag._current.get()
    try:request_id=str(uuid.UUID(trace.data['request_id']))
    except (ValueError,TypeError,KeyError):request_id=None
    r['calls'].append({'request_id':request_id,'attempt':a['attempt'],'role':role,'ordinal':len(r['calls'])+1,
        'configured_max_output_tokens':limit,'completion_status':'NOT_OBSERVED','completion_status_state':'ABSENT',
        'incomplete_reason':{'state':'ABSENT','category':'UNKNOWN'},'usage_state':'ABSENT',
        'usage':{k:{'state':'ABSENT'} for k in ('input_tokens','output_tokens','total_tokens','reasoning_tokens')},
        'output_text_length_bucket':'NOT_OBSERVED','output_text_state':'ABSENT','envelope_status':'NOT_REACHED','parse_status':'NOT_REACHED'})
    if phase in ('SCRIPT','QUESTIONS','FINAL_VERIFIER'):r['calls'][-1]['phase']=phase

@harmless
def provider_response(role,response):
    r,a=_state()
    if a is None:return
    c=_call(r,a,role)
    if c is None:return
    stage('RESPONSE_ENVELOPE')
    status=_path(response,'status')
    c['completion_status_state']='ABSENT' if status is _MISSING else 'NULL' if status is None else 'VALID' if type(status) is str and status in ('completed','incomplete','failed','cancelled','queued','in_progress') else 'INVALID'
    c['completion_status']={'completed':'COMPLETE','incomplete':'INCOMPLETE','failed':'ERROR','cancelled':'CANCELLED','queued':'QUEUED','in_progress':'IN_PROGRESS'}.get(status,'UNKNOWN') if type(status) is str else 'UNKNOWN'
    reason=_path(response,'incomplete_details','reason')
    c['incomplete_reason']={'state':'ABSENT' if reason is _MISSING else 'NULL' if reason is None else 'VALID' if type(reason) is str else 'INVALID',
         'category':{'max_output_tokens':'MAX_OUTPUT_TOKENS','content_filter':'CONTENT_FILTER'}.get(reason,'OTHER') if type(reason) is str else 'UNKNOWN'}
    usage=_path(response,'usage');c['usage_state']=presence(usage)
    c['usage']={k:number(_path(usage,k)) for k in ('input_tokens','output_tokens','total_tokens')}
    c['usage']['reasoning_tokens']=number(_path(usage,'output_tokens_details','reasoning_tokens'))
    output=_path(response,'output')
    c['output_text_state']=('ABSENT' if output is _MISSING else 'NULL' if output is None else 'INVALID') if type(output) is not list else 'ABSENT'
    total=0;found=False;invalid=False;null=False
    if type(output) is list:
        if len(output)>16:r['overflow']=True;invalid=True
        for item in output[:16]:
            if type(item) is not dict:continue
            parts=item.get('content')
            if type(parts) is not list:continue
            if len(parts)>16:r['overflow']=True;invalid=True
            for part in parts[:16]:
                if type(part) is not dict or part.get('type')!='output_text':continue
                value=part.get('text',_MISSING)
                if value is None:null=True
                elif type(value) is not str:invalid=True
                else:found=True;total+=len(value)
        c['output_text_state']='INVALID' if invalid else 'NULL' if null else ('ZERO' if total==0 else 'VALID') if found else 'ABSENT'
        if found:c['output_text_length_bucket']=_text_bucket(total)

@harmless
def call_status(event,role,status):
    from app.core.listening_generation_diagnostics import STATUSES
    r,a=_state()
    if a is None or status not in STATUSES:return
    c=_call(r,a,role)
    if c is not None:c['envelope_status' if event=='envelope' else 'parse_status']=status

@harmless
def output_size(role,text):
    r,a=_state()
    if a is None or type(text) is not str:return
    c=_call(r,a,role)
    if c is None:return
    c['output_text_length_bucket']=_text_bucket(len(text))


@harmless
def content_rejected(field,subreason):
    _,a=_state()
    if a is not None and field in CONTENT_FIELDS and subreason in CONTENT_REASONS:
        a['content_invalid_field']=field;a['content_invalid_subreason']=subreason


@harmless
def script_checkpoint(point,script):
    from app.services.listening_spoken import script_shape
    _,a=_state()
    if a is None or point not in SCRIPT_POINTS:return
    rows=a.setdefault('script_checkpoints',[])
    if len(rows)>=3:return
    length,ending=script_shape(script)
    rows.append({'point':point,'characters':len(script) if type(script) is str and len(script)<=1000000 else None,
                 'length_bucket':length,'ending_category':ending})


@harmless
def hybrid_request(role,payload,packet):
    """Fingerprint actual outbound public contract + loaded code, never lesson data.

    Hashes exclude PDF, script, objective, evidence, identities and recent history.
    Repair metadata is projected separately; no exception or arbitrary value survives.
    """
    from app.core.runtime_attestation import fingerprint
    from app.services import listening_hybrid as hybrid, listening_native as native
    from app.services.listening_spoken import validate_script
    r,a=_state()
    if a is None:return
    c=_call(r,a,role)
    if c is None or c.get('phase') not in ('SCRIPT','QUESTIONS','FINAL_VERIFIER'):return
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')).hexdigest()
    code={name:fingerprint(fn) for name,fn in (
        ('generate',hybrid.generate),('freeze',hybrid.FrozenScript.create),('content',hybrid._content),
        ('repair',hybrid._rejected),('request',native.request),('parse',native.strict),
        ('text',native.text),('script_validation',validate_script))}
    contract={'prompt_sha256':digest(payload['instructions']),
              'schema_sha256':digest(payload['text']['format']),
              'pedagogy_sha256':digest(packet['pedagogy']),
              'loaded_code_sha256':digest(code)}
    contract['config_sha256']=digest({**contract,'model':payload['model'],
        'max_output_tokens':payload['max_output_tokens'],'reasoning':payload['reasoning'],
        'truncation':payload['truncation'],'store':payload['store']})
    c['hybrid_contract']=contract
    c['repair_metadata']=_repair(packet.get('previous_rejection'))


def _repair(value):
    from app.core.listening_generation_diagnostics import CODES,SCRIPT_REASONS,PARSER_REASONS,LENGTH_BUCKETS,ENDING_CATEGORIES
    if type(value) is not dict:return None
    allowed={'code':CODES,'script_validation_reason':SCRIPT_REASONS,'script_parser_reason':PARSER_REASONS,
             'script_length_bucket':LENGTH_BUCKETS,'script_ending_category':ENDING_CATEGORIES,
             'content_invalid_field':CONTENT_FIELDS,'content_invalid_subreason':CONTENT_REASONS}
    return {k:value[k] for k,options in allowed.items() if type(value.get(k)) is str and value[k] in options}

def _text_bucket(size):
    return ('BELOW_1000' if size<1000 else 'FROM_1000_TO_3999' if size<4000 else 'FROM_4000_TO_7999' if size<8000 else 'FROM_8000_TO_15999' if size<16000 else 'FROM_16000_TO_32767' if size<32768 else 'AT_LEAST_32768')

@harmless
def evidence(original,canonical):
    r,a=_state()
    if a is None:return
    before=original.get('script');after=canonical.get('script')
    a['script_preserved']=(before==after) if type(before) is str and type(after) is str else None
    old=original.get('questions');new=canonical.get('questions')
    if type(old) is not list or type(new) is not list:return
    a['evidence']=[]
    for i,(raw,fixed) in enumerate(zip(old[:5],new[:5])):
        quote=raw.get('evidence') if type(raw) is dict else None
        final=fixed.get('evidence') if type(fixed) is dict else None
        valid=all(type(v) is str for v in (before,after,quote,final))
        raw_exact=quote in before if valid else None;canonical_exact=final in after if valid else None
        mapping=('INVALID_INPUT' if not valid else 'RAW_EXACT' if raw_exact and canonical_exact else
                 'WHITESPACE_ONLY_MAPPED' if canonical_exact else 'OVER_LIMIT' if len(final)>600 or len(after)>3000 else 'NO_CONTIGUOUS_MATCH')
        a['evidence'].append({'ordinal':f'Q{i+1}','raw_exact':raw_exact,'canonical_exact':canonical_exact,'mapping':mapping,'failure_stage':None})
    if len(old)>5 or len(new)>5:r['overflow']=True

@harmless
def cancelled():
    r,a=_state()
    if a is None:return
    failed('CANCELLED')
    if r['calls'] and r['calls'][-1]['attempt']==a['attempt']:r['calls'][-1]['envelope_status']='CANCELLED'


def project(record):
    """Final defensive Listening-only allowlist. No historical data is rewritten."""
    from app.core.listening_generation_diagnostics import STATUSES,CODES,CHECKS,SCRIPT_REASONS,PARSER_REASONS,LENGTH_BUCKETS,ENDING_CATEGORIES
    if type(record) is not dict:return {'version':2,'overflow':True,'attempts':[],'calls':[]}
    out={'version':2 if record.get('version')==2 else 1,'overflow':record.get('overflow') is True,
         'total_provider_calls':record.get('total_provider_calls') if type(record.get('total_provider_calls')) is int and 0<=record['total_provider_calls']<=4 else None,
         'persistence_reached':record.get('persistence_reached') is True,'attempts':[],'calls':[]}
    enums={'model_role':{'generation','verifier'},'schema_validation_status':STATUSES,
           'local_validation_rejection_code':CODES,'script_validation_reason':SCRIPT_REASONS,'script_parser_reason':PARSER_REASONS,
           'script_length_bucket':LENGTH_BUCKETS,'script_ending_category':ENDING_CATEGORIES,
           'content_invalid_field':CONTENT_FIELDS,'content_invalid_subreason':CONTENT_REASONS,
           'first_failed_stage':STAGES,'last_reached_stage':STAGES,'terminal_outcome':OUTCOMES,
           'top_level_fields_status':VALUE_STATES,'local_validation_status':VALUE_STATES,'verifier_contract_status':VALUE_STATES}
    for role in ('generator','verifier'):
        for key in ('envelope_status','parse_status'):enums[role+'_'+key]=STATUSES
    enums['verifier_verdict_category']=STATUSES
    attempts=record.get('attempts') if type(record.get('attempts')) is list else []
    seen=set()
    for a in attempts[:2]:
        if type(a) is not dict or type(a.get('attempt')) is not int or a['attempt'] not in (1,2) or a['attempt'] in seen:continue
        seen.add(a['attempt']);p={'attempt':a['attempt']}
        if out['version']==2:p['schema_validation_scope']='LEGACY_MARKER_NOT_FULL_VALIDATION'
        for key,allowed in enums.items():
            value=a.get(key);p[key]=value if type(value) is str and value in allowed else None
        for key in ('generator_call_started','verifier_call_started','accepted','script_preserved'):
            p[key]=a.get(key) if type(a.get(key)) is bool else None
        if type(a.get('script_checkpoints')) is list:
            p['script_checkpoints']=[]
            for row in a['script_checkpoints'][:3]:
                if type(row) is not dict or type(row.get('point')) is not str or row['point'] not in SCRIPT_POINTS:continue
                size=row.get('characters');length=row.get('length_bucket');ending=row.get('ending_category')
                p['script_checkpoints'].append({'point':row['point'],
                    'characters':size if type(size) is int and 0<=size<=1000000 else None,
                    'length_bucket':length if type(length) is str and length in LENGTH_BUCKETS else None,
                    'ending_category':ending if type(ending) is str and ending in ENDING_CATEGORIES else None})
        flags=a.get('verifier_failed_check_category');p['verifier_failed_check_category']=[k for k in sorted(CHECKS) if type(flags) is list and k in flags]
        reasons = _safe_verifier_reasons(a.get('verifier_failure_reasons'), p['verifier_failed_check_category'])
        if reasons:
            p['verifier_failure_reasons'] = reasons
        events=a.get('events');p['events']=[v for v in events[:24] if type(v) is str and v in STAGES] if type(events) is list else []
        if type(events) is list and len(events)>24:out['overflow']=True
        for key in ('evidence','verifier_failed_questions'):
            if type(a.get(key)) is list and len(a[key])>5:out['overflow']=True
        p['evidence']=[]
        for e in (a.get('evidence') if type(a.get('evidence')) is list else [])[:5]:
            if type(e) is not dict or type(e.get('ordinal')) is not str or e['ordinal'] not in ('Q1','Q2','Q3','Q4','Q5'):continue
            p['evidence'].append({'ordinal':e['ordinal'],'raw_exact':e.get('raw_exact') if type(e.get('raw_exact')) is bool else None,
                'canonical_exact':e.get('canonical_exact') if type(e.get('canonical_exact')) is bool else None,
                'mapping':e.get('mapping') if type(e.get('mapping')) is str and e['mapping'] in MAPPINGS else None,
                'failure_stage':'EVIDENCE' if e.get('failure_stage')=='EVIDENCE' else None})
        p['verifier_failed_questions']=[]
        for q in (a.get('verifier_failed_questions') if type(a.get('verifier_failed_questions')) is list else [])[:5]:
            if type(q) is dict and type(q.get('ordinal')) is str and q['ordinal'] in ('Q1','Q2','Q3','Q4','Q5'):
                p['verifier_failed_questions'].append({'ordinal':q['ordinal'],'failed':[k for k in ('supported','audible_answer') if type(q.get('failed')) is list and k in q['failed']]})
        out['attempts'].append(p)
    calls=record.get('calls') if type(record.get('calls')) is list else []
    for c in calls[:4]:
        if type(c) is not dict or type(c.get('role')) is not str or c['role'] not in ('generation','verifier') or type(c.get('attempt')) is not int or c['attempt'] not in (1,2):continue
        try:request_id=str(uuid.UUID(c.get('request_id')))
        except (ValueError,TypeError,AttributeError):request_id=None
        ordinal=c.get('ordinal')
        p={'request_id':request_id,'attempt':c['attempt'],'role':c['role'],
           'ordinal':ordinal if type(ordinal) is int and 1<=ordinal<=4 else None}
        phase=c.get('phase')
        if type(phase) is str and phase in ('SCRIPT','QUESTIONS','FINAL_VERIFIER'):p['phase']=phase
        if type(c.get('hybrid_contract')) is dict:
            p['hybrid_contract']={k:v for k in CONTRACT_HASHES
                if type(v:=c['hybrid_contract'].get(k)) is str and re.fullmatch('[0-9a-f]{64}',v)}
        if 'repair_metadata' in c:p['repair_metadata']=_repair(c['repair_metadata'])
        limit=c.get('configured_max_output_tokens');p['configured_max_output_tokens']=limit if type(limit) is int and limit in (7000,3000,2000,5000,4500,5500) else None
        for key,allowed in (('completion_status',COMPLETIONS),('completion_status_state',CONTAINER_STATES),('usage_state',CONTAINER_STATES),('output_text_state',FIELD_STATES),
                            ('envelope_status',STATUSES|{'CANCELLED'}),('parse_status',STATUSES),('output_text_length_bucket',TEXT_BUCKETS)):
            value=c.get(key);p[key]=value if type(value) is str and value in allowed else None
        reason=c.get('incomplete_reason');reason=reason if type(reason) is dict else {}
        p['incomplete_reason']={'state':reason.get('state') if type(reason.get('state')) is str and reason['state'] in CONTAINER_STATES else 'INVALID',
            'category':reason.get('category') if type(reason.get('category')) is str and reason['category'] in ('MAX_OUTPUT_TOKENS','CONTENT_FILTER','OTHER','UNKNOWN') else 'UNKNOWN'}
        usage=c.get('usage');usage=usage if type(usage) is dict else {};p['usage']={}
        for key in ('input_tokens','output_tokens','total_tokens','reasoning_tokens'):
            u=usage.get(key);u=u if type(u) is dict else {};state=u.get('state')
            clean={'state':state if type(state) is str and state in FIELD_STATES else 'INVALID'}
            if clean['state'] in ('VALID','ZERO'):
                clean=number(u.get('value',_MISSING))
            p['usage'][key]=clean
        out['calls'].append(p)
    if len(attempts)>2 or len(calls)>4:out['overflow']=True
    if len(json.dumps(out,separators=(',',':')).encode())>MAX_BYTES:
        out['overflow']=True
        for a in out['attempts']:a['events']=[]
        if len(json.dumps(out,separators=(',',':')).encode())>MAX_BYTES:
            out={'version':out['version'],'overflow':True,'total_provider_calls':out['total_provider_calls'],
                 'persistence_reached':out['persistence_reached'],'attempts':[],'calls':[]}
    return out
