"""Startup-only internal evidence. No disk fingerprint, endpoint or network IO."""
from datetime import datetime, timezone
import hashlib
import inspect
import json
import logging
import os
import sys
from types import CodeType

MARKER='ULEX_STARTUP_ATTESTATION'
ALGORITHM='sha256-python-code-v1'


def _constant(value):
    if value is None or type(value) in (bool,int,str):return value
    if type(value) is CodeType:return {'code':_code(value)}
    if type(value) is bytes:return {'bytes':value.hex()}
    if type(value) is tuple:return {'tuple':[_constant(v) for v in value]}
    if type(value) is frozenset:
        return {'frozenset':sorted((_constant(v) for v in value),key=_json)}
    if type(value) is float:return {'float':value.hex()}
    if type(value) is complex:return {'complex':[value.real.hex(),value.imag.hex()]}
    if value is Ellipsis:return {'ellipsis':True}
    raise TypeError('Unsupported code constant')


def _code(code):
    # Paths/line numbers are excluded; executable constants and nested code are
    # included. No live globals, closure contents, settings dump or repr is read.
    return {'bytecode':code.co_code.hex(),'constants':[_constant(v) for v in code.co_consts],
        'names':code.co_names,'variables':code.co_varnames,'freevars':code.co_freevars,
        'cellvars':code.co_cellvars,'name':code.co_name,
        'signature':[code.co_argcount,code.co_posonlyargcount,code.co_kwonlyargcount,
                     code.co_nlocals,code.co_stacksize,code.co_flags],
        'exceptions':getattr(code,'co_exceptiontable',b'').hex()}


def _json(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)


def fingerprint(function,*,unwrap=True):
    if unwrap:function=inspect.unwrap(function)
    code=getattr(function,'__code__',None)
    if type(code) is not CodeType:raise TypeError('Loaded function code unavailable')
    return hashlib.sha256(_json(_code(code)).encode('ascii')).hexdigest()


def build_record(app):
    # Import already-registered route objects; importing Singleflight/native
    # functions is harmless and does not authorize or execute Generation.
    from app.core.config import settings
    from app.routes import ai
    from app.services import generation_singleflight as sf, listening_generation_v3, listening_native
    routes=[r for r in app.routes if getattr(r,'path',None)=='/api/ai/exercise'
            and 'POST' in (getattr(r,'methods',None) or ())]
    if len(routes)!=1:raise ValueError('Generation route is not unique')
    endpoint=routes[0].dependant.call
    functions={
        'generation.endpoint':fingerprint(endpoint,unwrap=False),
        'generation.dispatcher':fingerprint(endpoint),
        'generation.coordination':fingerprint(ai._generate_with_coordination),
        'generation.authorized':fingerprint(ai._generate_authorized),
        'generation.listening_v3':fingerprint(listening_generation_v3.generate),
        'singleflight.guard_wrapper':fingerprint(sf.guard,unwrap=False),
        **{'singleflight.'+name:fingerprint(getattr(sf,name))
           for name in ('guard','invoke','problem','unavailable','status_is')},
        **{'singleflight.Claim.'+name:fingerprint(getattr(sf.Claim,name))
           for name in ('parameters','call','start_provider','persist')},
    }
    flags={'GENERATION_SINGLE_FLIGHT_ENABLED':ai.settings.GENERATION_SINGLE_FLIGHT_ENABLED,
           'LISTENING_NEW_GENERATION_DISABLED':ai.settings.LISTENING_NEW_GENERATION_DISABLED,
           'LISTENING_HYBRID_PILOT':listening_native.settings.LISTENING_HYBRID_PILOT}
    if any(type(value) is not bool for value in flags.values()):raise TypeError('Invalid runtime flag type')
    return {'version':1,'pid':os.getpid(),'timestamp_utc':datetime.now(timezone.utc).isoformat(),
        'flags':flags,'settings_binding_match':ai.settings is settings and listening_native.settings is settings,
        'python':{'version':'.'.join(map(str,sys.version_info[:3])),
                  'cache_tag':sys.implementation.cache_tag,'optimize':sys.flags.optimize},
        'algorithm':ALGORITHM,'functions':functions,
        'code_sha256':hashlib.sha256(_json(functions).encode('ascii')).hexdigest()}


def emit_startup_attestation(app):
    logger=logging.getLogger('uvicorn.error')
    try:
        logger.info('%s %s',MARKER,_json(build_record(app)))
    except Exception:
        # Observation/logging failure must not break application startup, and
        # must never expose an exception, object, credential or raw code.
        try:logger.warning('ULEX_STARTUP_ATTESTATION_UNAVAILABLE')
        except Exception:pass
