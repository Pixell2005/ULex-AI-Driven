"""Opt-in fixed Start-New metadata, including failures before model validation."""
from contextvars import ContextVar
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import uuid
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from app.core.config import settings

OUTPUT=Path(__file__).resolve().parents[2]/'.diagnostics/speaking_lifecycle.jsonl'
_current=ContextVar('speaking_lifecycle_trace',default=None)
_logger=None
STAGES=frozenset('REQUEST_VALIDATION ACTIVE_STUDENT MATERIAL_VALIDATION MATERIAL_AUTHORIZATION PENDING_DISCOVERY UNFINISHED_SCAN ACTION_VALIDATION RETIREMENT CANONICAL_AUTHORIZATION SUCCESS'.split())
CATEGORIES=frozenset('REQUEST_INVALID REQUEST_BODY_FORMAT_INVALID ACTION_ID_INVALID EXPECTED_SESSION_INVALID MATERIAL_INVALID ACTIVE_STUDENT_REQUIRED AUTHENTICATION_FAILED MATERIAL_FORBIDDEN MATERIAL_NOT_FOUND EXPECTED_SESSION_MISSING EXPECTED_SESSION_STALE ACTION_ALREADY_USED UNFINISHED_SCAN_FAILED UNFINISHED_SCAN_LIMIT LIFECYCLE_METADATA_INVALID LIFECYCLE_STATE_CONFLICT CAS_RETIRE_FAILED CAS_RETIRE_AMBIGUOUS CANONICAL_ACTION_INVALID REPLACEMENT_AUTH_FAILED BUSY OTHER_LIFECYCLE_FAILURE SUCCESS'.split())
FLAGS=frozenset('material_present expected_session_present action_id_present pending_found pending_match retirement_started retirement_completed replacement_authorized'.split())
BUCKETS=frozenset({'NOT_SCANNED','0','1','2-20','21-100','101-2000','OVER_LIMIT'})


def observe(**facts):
    try:
        trace=_current.get()
        if trace is None:return
        for key,value in facts.items():
            if (key in FLAGS and type(value) is bool or key=='stage' and value in STAGES
                or key=='category' and value in CATEGORIES or key=='unfinished_count_bucket' and value in BUCKETS):
                trace[key]=value
    except Exception:pass


def count(number):
    observe(unfinished_count_bucket='0' if number==0 else '1' if number==1 else
        '2-20' if number<=20 else '21-100' if number<=100 else '101-2000' if number<=2000 else 'OVER_LIMIT')


def reject(status,category,message):
    observe(category=category)
    raise HTTPException(status,message)


def failure(category):
    try:
        trace=_current.get()
        if trace is not None and 'category' not in trace:observe(category=category)
    except Exception:pass


def _emit(trace):
    global _logger
    if _logger is None:
        OUTPUT.parent.mkdir(parents=True,exist_ok=True)
        logger=logging.getLogger('ulex.speaking.lifecycle.metadata');logger.propagate=False;logger.setLevel(logging.INFO)
        handler=RotatingFileHandler(OUTPUT,maxBytes=65536,backupCount=3,encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(message)s'));logger.addHandler(handler);_logger=logger
    _logger.info(json.dumps(trace,separators=(',',':')))


class LifecycleRoute(APIRoute):
    def get_route_handler(self):
        handler=super().get_route_handler()
        async def traced(request):
            if not (settings.GENERATION_DIAGNOSTICS and settings.APP_ENV.strip().lower() in {'development','test'}):
                return await handler(request)
            trace={'request_id':str(uuid.uuid4()),'stage':'REQUEST_VALIDATION','unfinished_count_bucket':'NOT_SCANNED',
                   **{key:False for key in FLAGS},'material_present':bool(request.path_params.get('material_id'))}
            token=_current.set(trace)
            try:
                try:
                    payload=await request.json()
                    if isinstance(payload,dict):observe(expected_session_present=payload.get('expected_session_id') is not None,
                                                       action_id_present=payload.get('action_id') is not None)
                except Exception:pass
                response=await handler(request)
                trace['http_status']=response.status_code
                return response
            except RequestValidationError as error:
                category='REQUEST_INVALID'
                media=request.headers.get('content-type','').split(';')[0].strip().lower()
                locations=[tuple(item.get('loc',())) for item in error.errors()]
                if ('body',) in locations and media and media!='application/json' and not media.endswith('+json'):
                    category='REQUEST_BODY_FORMAT_INVALID'
                elif ('body','action_id') in locations:category='ACTION_ID_INVALID'
                elif ('body','expected_session_id') in locations:category='EXPECTED_SESSION_INVALID'
                observe(category=category);trace['http_status']=422;raise
            except HTTPException as error:
                trace['http_status']=error.status_code
                if 'category' not in trace:
                    category=('AUTHENTICATION_FAILED' if error.status_code==401 else
                        'ACTIVE_STUDENT_REQUIRED' if trace['stage']=='ACTIVE_STUDENT' and error.status_code==403 else
                        'MATERIAL_FORBIDDEN' if trace['stage']=='MATERIAL_AUTHORIZATION' and error.status_code==403 else
                        'MATERIAL_NOT_FOUND' if error.status_code==404 else 'BUSY' if error.status_code==503 else 'OTHER_LIFECYCLE_FAILURE')
                    observe(category=category)
                raise
            except Exception:
                trace['http_status']=500;observe(category='OTHER_LIFECYCLE_FAILURE');raise
            finally:
                try:_emit(trace)
                except Exception:pass
                finally:_current.reset(token)
        return traced
