"""Opt-in evaluation metadata; never capture content or exception text."""
from contextvars import ContextVar
from functools import wraps
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import re
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException
from app.core.config import settings

OUTPUT=Path(__file__).resolve().parents[2]/'.diagnostics/evaluation.jsonl'
_current=ContextVar('evaluation_trace',default=None)
_logger=None
STAGES=frozenset('EVALUATE_REQUEST SESSION_LOAD OWNER_VALIDATE SKILL_VALIDATE STT_AUTHORITY_VALIDATE TASK_LOAD SOURCE_SNAPSHOT_LOAD EVALUATION_INPUT_VALIDATE EVALUATION_PROVIDER EVALUATION_PROVIDER_RETURNED FEEDBACK_PARSE FEEDBACK_VERIFY PERSISTENCE SUCCESS'.split())
CATEGORIES=frozenset('QUESTION_MISSING SOURCE_SNAPSHOT_INVALID CEFR_INVALID FEEDBACK_PARSE_INVALID FEEDBACK_VERIFIER_REJECTED PROVIDER_RESPONSE_INVALID PROVIDER_UNAVAILABLE FEEDBACK_VERIFIER_UNAVAILABLE'.split())
PARSE_REASONS={
    'Invalid evaluation score.':'FEEDBACK_SCORE_INVALID',
    'Invalid corrective feedback text.':'FEEDBACK_TEXT_INVALID',
    'Invalid feedback list.':'FEEDBACK_LIST_INVALID',
    'Invalid rubric.':'FEEDBACK_RUBRIC_INVALID',
    'Missing corrective criteria.':'FEEDBACK_CRITERIA_MISSING',
    'Invalid criterion.':'FEEDBACK_CRITERION_INVALID',
    'Criterion score mismatch.':'FEEDBACK_CRITERION_SCORE_MISMATCH',
    'Feedback quote is not an exact short student fragment.':'FEEDBACK_QUOTE_INVALID',
    'A correction must be grounded in the submitted answer.':'FEEDBACK_CORRECTION_UNGROUNDED',
    'Do not invent corrections for a criterion without an issue.':'FEEDBACK_CORRECTION_WITHOUT_ISSUE',
    'Unsupported audio assessment in transcript feedback.':'FEEDBACK_ACOUSTIC_CLAIM',
    'Speaking feedback is too long.':'FEEDBACK_TOO_LONG',
    'Speaking example answer is unavailable.':'FEEDBACK_EXAMPLE_INVALID',
}
CATEGORIES=CATEGORIES|frozenset(PARSE_REASONS.values())
VERIFIER_CATEGORIES=frozenset('FEEDBACK_VERIFIER_TRANSPORT_FAILURE FEEDBACK_VERIFIER_ENVELOPE_INVALID FEEDBACK_VERIFIER_JSON_INVALID FEEDBACK_VERIFIER_SCHEMA_INVALID FEEDBACK_VERIFIER_VERDICT_INVALID FEEDBACK_VERIFIER_INTERNAL_FAILURE'.split())
CATEGORIES=CATEGORIES|VERIFIER_CATEGORIES
SCORE_CATEGORIES=frozenset('FEEDBACK_OVERALL_SCORE_INVALID FEEDBACK_CRITERION_SCORE_INVALID FEEDBACK_BREAKDOWN_SCORE_INVALID'.split())
CATEGORIES=CATEGORIES|SCORE_CATEGORIES
TEXT_CATEGORIES=frozenset('FEEDBACK_MAIN_TEXT_INVALID FEEDBACK_STRENGTH_INVALID FEEDBACK_IMPROVEMENT_INVALID FEEDBACK_WHAT_WAS_GOOD_INVALID FEEDBACK_ISSUE_TEXT_INVALID FEEDBACK_EVIDENCE_TEXT_INVALID FEEDBACK_CORRECTION_TEXT_INVALID FEEDBACK_EXPLANATION_INVALID FEEDBACK_IMPROVED_EXAMPLE_TEXT_INVALID FEEDBACK_PRACTICE_TIP_INVALID FEEDBACK_IMPROVED_VERSION_TEXT_INVALID'.split())
CATEGORIES=CATEGORIES|TEXT_CATEGORIES|{'WRITING_ANSWER_TOO_SHORT'}
CORRECTION_CATEGORIES = frozenset('FEEDBACK_CORRECTION_' + kind for kind in ('SCHEMA', 'SPAN', 'LIMIT', 'CATALOG'))
CATEGORIES = CATEGORIES | CORRECTION_CATEGORIES
FLAGS=frozenset('context_present transcript_present receipt_present owner_match provider_started provider_returned persistence_reached persistence_succeeded feedback_parsed semantic_accepted'.split())
VERIFIER_FLAGS=frozenset('verifier_started verifier_returned verifier_envelope_valid verifier_json_valid verifier_verdict_reached verifier_verdict_valid'.split())
FLAGS=FLAGS|VERIFIER_FLAGS
SCHEMA_FAILURES=frozenset('FEEDBACK_VERIFIER_KEYS_INVALID FEEDBACK_VERIFIER_INDEX_INVALID FEEDBACK_VERIFIER_CHECK_TYPE_INVALID FEEDBACK_VERIFIER_REASON_INVALID'.split())

def observe(*, production_only=False, **facts):
    try:
        trace=_current.get()
        if trace is None or production_only and not trace.get('production'):return
        number=facts.get('attempt')
        if type(number) is int and number in (1,2):
            attempts=trace.setdefault('attempts',[])
            if not any(item['number']==number for item in attempts) and len(attempts)<2:
                attempts.append({'number':number,'provider_started':False,'provider_returned':False,
                    'feedback_parsed':False,'semantic_accepted':False,**{key:False for key in VERIFIER_FLAGS}})
                trace.pop('feedback_verifier_reason_code',None)
                trace.pop('feedback_verifier_failed_checks',None)
            trace['attempt']=number
        current=next((item for item in trace.get('attempts',[]) if item['number']==trace.get('attempt')),None)
        for key,value in facts.items():
            allowed=(key=='stage' and value in STAGES or key=='category' and value in CATEGORIES
                     or key=='schema_failure' and value in SCHEMA_FAILURES) if type(value) is str else False
            if allowed:
                trace[key]=value
                if key=='stage' and len(trace['stages'])<48:trace['stages'].append(value)
            elif key in FLAGS and type(value) is bool:trace[key]=value
            elif key=='cefr' and type(value) is str and value in {'A1','A2','B1','B2','C1','C2'}:trace[key]=value
            elif key=='skill' and trace.get('production') and value in ('speaking','writing'):trace[key]=value
            if current is not None:
                if allowed or key in ({'provider_started','provider_returned','feedback_parsed','semantic_accepted'}|VERIFIER_FLAGS) and type(value) is bool:
                    current[key]=value
    except Exception:pass

def feedback_rejection(reason,failed_checks):
    """Fixed metadata from a validated negative verdict; never accept content."""
    try:
        trace=_current.get()
        if trace is None:return
        # Local import avoids a module initialization cycle with the verifier.
        from app.services.speaking_semantics import FEEDBACK_CHECKS,REASONS
        if (type(reason) is not str or reason not in REASONS or reason=='ACCEPTED'
                or type(failed_checks) is not list or not 1<=len(failed_checks)<=len(FEEDBACK_CHECKS)
                or any(type(key) is not str or key not in FEEDBACK_CHECKS for key in failed_checks)
                or len(set(failed_checks))!=len(failed_checks)):
            return
        checks=[key for key in FEEDBACK_CHECKS if key in failed_checks]
        current=next((item for item in trace.get('attempts',[]) if item['number']==trace.get('attempt')),None)
        trace['feedback_verifier_reason_code']=reason
        trace['feedback_verifier_failed_checks']=list(checks)
        if current is not None:
            current['feedback_verifier_reason_code']=reason
            current['feedback_verifier_failed_checks']=list(checks)
    except Exception:pass

def failure(error, stage):
    """Map only known fixed parser reasons; arbitrary messages never leave here."""
    try:
        category=(PARSE_REASONS.get(str(error),'FEEDBACK_PARSE_INVALID') if stage=='FEEDBACK_PARSE'
                  else 'PROVIDER_RESPONSE_INVALID')
        fixed=getattr(error,'category',None)
        if stage=='FEEDBACK_PARSE' and type(fixed) is str and fixed in SCORE_CATEGORIES|TEXT_CATEGORIES:category=fixed
        observe(category=category)
    except Exception:pass

def _emit(trace):
    global _logger
    if 'speaking_provider_calls' in trace:
        from app.core.speaking_evaluation_provider_diagnostics import project
        trace={**trace,'speaking_provider_calls':project(trace['speaking_provider_calls'])}
    if _logger is None:
        OUTPUT.parent.mkdir(parents=True,exist_ok=True)
        logger=logging.getLogger('ulex.evaluation.metadata');logger.propagate=False;logger.setLevel(logging.INFO)
        handler=RotatingFileHandler(OUTPUT,maxBytes=65536,backupCount=3,encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(message)s'));logger.addHandler(handler);_logger=logger
    _logger.info(json.dumps(trace,separators=(',',':')))

def input_size(text):
    """Count only the authoritative input without storing any text."""
    try:
        trace = _current.get()
        if trace and trace.get('production') and type(text) is str and len(text) <= 10000:
            from app.services.writing_policy import word_count
            trace['input_chars'] = len(text)
            trace['input_words'] = word_count(text)
    except Exception:
        pass


def _production_summary(trace, railway_id):
    from app.core.safe_errors import EVALUATION_COORDINATION_MESSAGES
    from app.core import speaking_evaluation_provider_diagnostics as speaking, writing_evaluation_diagnostics as writing
    from app.services.speaking_semantics import FEEDBACK_CHECKS, REASONS

    skill = trace.get('skill')
    status = trace.get('http_status', 0)
    if skill not in ('speaking', 'writing') or status < 400:
        return None
    stage = trace.get('stage')
    attempts = trace.get('attempts', [])[:2]
    latest = attempts[-1] if attempts else trace
    error_code = trace.get('error_code')
    category = latest.get('category')
    checks = None
    verifier_reason = None
    if skill == 'speaking':
        calls = speaking.project(trace.get('speaking_provider_calls'))
        call_count = len(calls)
        finish_reason = calls[-1]['finish_reason'] if calls else None
        if stage == 'FEEDBACK_VERIFY':
            reason = latest.get('feedback_verifier_reason_code')
            if reason in REASONS and reason != 'ACCEPTED':
                verifier_reason = reason
                values = latest.get('feedback_verifier_failed_checks', [])
                checks = [check for check in FEEDBACK_CHECKS if check in values]
    else:
        call_count = sum(row.get('provider_started') is True for row in attempts)
        feedback = trace.get('writing_feedback_attempts', [])[:2]
        finish_reason = (feedback[-1].get('finish_reason')
                         if feedback and feedback[-1].get('attempt') == latest.get('number') else None)

    if error_code in EVALUATION_COORDINATION_MESSAGES and error_code != 'speaking_feedback_retryable':
        reason_code = error_code
    elif stage == 'PERSISTENCE':
        reason_code = 'PERSISTENCE_FAILED'
    elif category in CATEGORIES | writing.CATEGORIES:
        reason_code = category
    else:
        reason_code = {
            'STT_AUTHORITY_VALIDATE': 'TRANSCRIPT_STATE_REJECTED',
            'TASK_LOAD': 'TASK_LOAD_FAILED',
            'SOURCE_SNAPSHOT_LOAD': 'SOURCE_SNAPSHOT_LOAD_FAILED',
            'EVALUATION_PROVIDER': 'EVALUATION_PROVIDER_FAILED',
        }.get(stage, 'EVALUATION_FAILED')

    return {
        'event': 'ulex_evaluation_failed',
        'request_id': trace['request_id'],
        'railway_request_id': railway_id if re.fullmatch(r'[A-Za-z0-9_-]{22}', railway_id) else None,
        'session_id': trace.get('session_id'),
        'skill': skill,
        'cefr': trace.get('cefr'),
        'http_status': status,
        'stage': stage if stage in STAGES | writing.STAGES else None,
        'reason_code': reason_code,
        'verifier_reason_code': verifier_reason,
        'failed_checks': checks,
        'input_chars': trace.get('input_chars'),
        'input_words': trace.get('input_words'),
        'provider_call_count': call_count,
        'provider_finish_reason': finish_reason if finish_reason in speaking.FINISH | writing.FINISH_REASONS else None,
    }


def traced(function):
    @wraps(function)
    async def wrapper(*args,**kwargs):
        try:
            environment = settings.APP_ENV.strip().lower()
            production = environment == 'production' and settings.EVALUATION_PRODUCTION_DIAGNOSTICS
            local = settings.GENERATION_DIAGNOSTICS and environment in {'development', 'test'}
        except Exception:
            production = local = False
        if not (production or local):
            return await function(*args, **kwargs)
        trace={'version':1,'request_id':str(uuid.uuid4()),'timestamp_utc':datetime.now(timezone.utc).isoformat(),
               'stages':[], 'provider_started':False,'provider_returned':False,'persistence_reached':False,'persistence_succeeded':False}
        if production:
            trace['production'] = True
        try:
            body=kwargs.get('body',args[0] if args else None)
            session_id=getattr(body,'session_id',None)
            if type(session_id) is str:trace['session_id']=str(uuid.UUID(session_id))
        except (ValueError,TypeError,AttributeError):pass
        token=_current.set(trace);observe(stage='EVALUATE_REQUEST')
        try:
            result=await function(*args,**kwargs);trace['http_status']=200;return result
        except HTTPException as exc:
            trace['http_status'] = exc.status_code
            if production and isinstance(exc.detail, dict):
                from app.core.safe_errors import EVALUATION_COORDINATION_MESSAGES
                code = exc.detail.get('code')
                if type(code) is str and code in EVALUATION_COORDINATION_MESSAGES:
                    trace['error_code'] = code
            raise
        except Exception:
            trace['http_status']=500;raise
        finally:
            try:
                trace['completed_at_utc']=datetime.now(timezone.utc).isoformat()
                if production:
                    request = kwargs.get('request')
                    railway_id = request.headers.get('x-railway-request-id', '') if request is not None else ''
                    summary = _production_summary(trace, railway_id)
                    if summary is not None:
                        print(json.dumps(summary, separators=(',', ':')), flush=True)
                else:
                    _emit(trace)
            except Exception:pass
            finally:_current.reset(token)
    return wrapper
