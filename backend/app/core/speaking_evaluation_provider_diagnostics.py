"""Speaking Evaluation call metadata only. Never inspect or retain private prose."""
from datetime import datetime, timezone
import re
from app.core import evaluation_diagnostics as diag

ROLES=frozenset(('evaluation','feedback_verifier'))
STATES=frozenset(('ABSENT','NULL','INVALID','ZERO','VALID'))
REASONS=frozenset(('NOT_RETURNED','RESPONSE_SHAPE_INVALID','CHOICES_MISSING','CHOICES_TYPE_INVALID',
    'CHOICES_EMPTY','CHOICE_INVALID','MESSAGE_MISSING','MESSAGE_INVALID','REFUSAL',
    'FINISH_LENGTH','FINISH_CONTENT_FILTER','FINISH_REASON_INVALID','FINISH_REASON_ABSENT','FINISH_REASON_NULL','FINISH_NONFINAL','CONTENT_MISSING','CONTENT_NULL','CONTENT_TYPE_INVALID',
    'CONTENT_EMPTY','CONTENT_WHITESPACE','NO_REJECTION_OBSERVED','ENVELOPE_ACCESS_ERROR'))
FINISH=frozenset(('stop','length','content_filter','tool_calls','function_call','OTHER'))
USAGE=('input_tokens','output_tokens','total_tokens','reasoning_tokens')
MISSING=object()


def now():return datetime.now(timezone.utc).isoformat()


def harmless(fn):
    def wrapped(*args,**kwargs):
        try:return fn(*args,**kwargs)
        except Exception:return None
    return wrapped


def field(obj,key):
    if obj is MISSING:return MISSING
    if obj is None:return None
    return obj.get(key,MISSING) if type(obj) is dict else getattr(obj,key,MISSING)


def number(value):
    if value is MISSING:return {'state':'ABSENT'}
    if value is None:return {'state':'NULL'}
    if type(value) is not int or not 0<=value<=1000000:return {'state':'INVALID'}
    return {'state':'ZERO' if value==0 else 'VALID','value':value}


def observation(response, *, strict_finish=False):
    usage=field(response,'usage')
    result={'usage':{name:number(field(usage,key)) for name,key in (
        ('input_tokens','prompt_tokens'),('output_tokens','completion_tokens'),('total_tokens','total_tokens'))}}
    result['usage']['reasoning_tokens']=number(field(field(usage,'completion_tokens_details'),'reasoning_tokens'))
    result.update(finish_reason=None,finish_reason_state='ABSENT',envelope_subreason='ENVELOPE_ACCESS_ERROR')
    try:
        # Match the active SDK attribute-based parser; dicts are not SDK envelopes.
        if response is None or type(response) is dict:reason='RESPONSE_SHAPE_INVALID'
        else:
            choices=getattr(response,'choices',MISSING)
            if choices is MISSING:reason='CHOICES_MISSING'
            elif type(choices) not in (list,tuple):reason='CHOICES_TYPE_INVALID'
            elif not choices:reason='CHOICES_EMPTY'
            else:
                choice=choices[0];finish=field(choice,'finish_reason')
                result['finish_reason_state']=('ABSENT' if finish is MISSING else 'NULL' if finish is None
                    else 'VALID' if type(finish) is str else 'INVALID')
                if type(finish) is str:result['finish_reason']=finish if finish in FINISH else 'OTHER'
                message=getattr(choice,'message',MISSING)
                if choice is None or type(choice) is dict:reason='CHOICE_INVALID'
                elif message is MISSING:reason='MESSAGE_MISSING'
                elif message is None or type(message) is dict:reason='MESSAGE_INVALID'
                elif getattr(message,'refusal',None):reason='REFUSAL'
                elif finish is not MISSING and finish is not None and type(finish) is not str:reason='FINISH_REASON_INVALID'
                elif finish=='length':reason='FINISH_LENGTH'
                elif finish=='content_filter':reason='FINISH_CONTENT_FILTER'
                elif strict_finish and finish is MISSING:reason='FINISH_REASON_ABSENT'
                elif strict_finish and finish is None:reason='FINISH_REASON_NULL'
                elif strict_finish and finish!='stop':reason='FINISH_NONFINAL'
                else:
                    content=getattr(message,'content',MISSING)
                    reason=('CONTENT_MISSING' if content is MISSING else 'CONTENT_NULL' if content is None
                        else 'CONTENT_TYPE_INVALID' if type(content) is not str else 'CONTENT_EMPTY' if not content
                        else 'CONTENT_WHITESPACE' if not content.strip() else 'NO_REJECTION_OBSERVED')
        result['envelope_subreason']=reason
    except Exception:pass
    return result


def current(role):
    trace=diag._current.get()
    if trace is None:return None
    return next((c for c in reversed(trace.get('speaking_provider_calls',[])) if c['role']==role),None)


@harmless
def started(role,limit):
    trace=diag._current.get()
    if trace is None or role not in ROLES:return
    calls=trace.setdefault('speaking_provider_calls',[])
    if len(calls)>=4:return
    calls.append({'ordinal':len(calls)+1,'attempt':trace.get('attempt'),'role':role,
        'configured_max_output_tokens':limit,'started_at_utc':now(),'returned':False,
        'transport_failed':False,'envelope_subreason':'NOT_RETURNED'})


@harmless
def returned(role,response):
    call=current(role)
    if call is not None:call.update(returned=True,returned_at_utc=now(),**observation(response,strict_finish=role=='feedback_verifier'))


@harmless
def transport_failed(role):
    call=current(role)
    if call is not None:call.update(transport_failed=True,finished_at_utc=now())


def project(calls):
    """Defensive final projection: reject injected text, invalid enums and counts."""
    out=[]
    for call in (calls if type(calls) is list else [])[:4]:
        if type(call) is not dict or type(call.get('role')) is not str or call['role'] not in ROLES:continue
        row={'role':call['role']}
        for name,allowed in (('ordinal',range(1,5)),('attempt',(1,2)),('configured_max_output_tokens',(4000,600,1600))):
            value=call.get(name);row[name]=value if type(value) is int and value in allowed else None
        for name in ('started_at_utc','returned_at_utc','finished_at_utc'):
            value=call.get(name)
            if type(value) is str and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?\+00:00',value):row[name]=value
        for name in ('returned','transport_failed'):row[name]=call.get(name) is True
        for name,allowed in (('envelope_subreason',REASONS),('finish_reason',FINISH),('finish_reason_state',STATES)):
            value=call.get(name);row[name]=value if type(value) is str and value in allowed else None
        usage=call.get('usage');usage=usage if type(usage) is dict else {}
        row['usage']={}
        for name in USAGE:
            value=usage.get(name);value=value if type(value) is dict else {}
            state=value.get('state');safe={'state':state if type(state) is str and state in STATES else 'ABSENT'}
            if safe['state'] in ('VALID','ZERO'):safe=number(value.get('value',MISSING))
            row['usage'][name]=safe
        out.append(row)
    return out
