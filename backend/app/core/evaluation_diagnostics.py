"""Local opt-in evaluation metadata; never capture content or exception text."""
from contextvars import ContextVar
from functools import wraps
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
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
CATEGORIES=CATEGORIES|TEXT_CATEGORIES
FLAGS=frozenset('context_present transcript_present receipt_present owner_match provider_started provider_returned persistence_reached persistence_succeeded feedback_parsed semantic_accepted'.split())
VERIFIER_FLAGS=frozenset('verifier_started verifier_returned verifier_envelope_valid verifier_json_valid verifier_verdict_reached verifier_verdict_valid'.split())
FLAGS=FLAGS|VERIFIER_FLAGS
SCHEMA_FAILURES=frozenset('FEEDBACK_VERIFIER_KEYS_INVALID FEEDBACK_VERIFIER_INDEX_INVALID FEEDBACK_VERIFIER_CHECK_TYPE_INVALID FEEDBACK_VERIFIER_REASON_INVALID'.split())

def observe(**facts):
    try:
        trace=_current.get()
        if trace is None:return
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

def traced(function):
    @wraps(function)
    async def wrapper(*args,**kwargs):
        try:enabled=settings.GENERATION_DIAGNOSTICS and settings.APP_ENV.strip().lower() in {'development','test'}
        except Exception:enabled=False
        if not enabled:return await function(*args,**kwargs)
        trace={'version':1,'request_id':str(uuid.uuid4()),'timestamp_utc':datetime.now(timezone.utc).isoformat(),
               'stages':[], 'provider_started':False,'provider_returned':False,'persistence_reached':False,'persistence_succeeded':False}
        try:
            body=kwargs.get('body',args[0] if args else None)
            session_id=getattr(body,'session_id',None)
            if type(session_id) is str:trace['session_id']=str(uuid.UUID(session_id))
        except (ValueError,TypeError,AttributeError):pass
        token=_current.set(trace);observe(stage='EVALUATE_REQUEST')
        try:
            result=await function(*args,**kwargs);trace['http_status']=200;return result
        except HTTPException as exc:
            trace['http_status']=exc.status_code;raise
        except Exception:
            trace['http_status']=500;raise
        finally:
            try:
                trace['completed_at_utc']=datetime.now(timezone.utc).isoformat()
                _emit(trace)
            except Exception:pass
            finally:_current.reset(token)
    return wrapper
