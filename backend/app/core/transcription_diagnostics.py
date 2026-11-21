"""Opt-in metadata only. Never retain audio, hashes, transcripts or exceptions."""
from contextvars import ContextVar
from functools import wraps
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import threading
import uuid
from fastapi import HTTPException
from app.core.config import settings

OUTPUT=Path(__file__).resolve().parents[2]/'.diagnostics/transcription.jsonl'
_current=ContextVar('transcription_trace',default=None)
_logger=None
_lock=threading.Lock()
MEDIA=frozenset(('MEDIA_'+name) for name in 'EMPTY TOO_LARGE MIME_UNSUPPORTED CONTAINER_HEADER_INVALID CONTAINER_STRUCTURE_INVALID FORMAT_MISMATCH STREAM_COUNT_INVALID VIDEO_PRESENT CODEC_UNSUPPORTED PACKET_LIMIT_EXCEEDED PACKET_CORRUPT FRAME_INVALID SAMPLE_RATE_INVALID CHANNEL_COUNT_INVALID TIMESTAMP_DISCONTINUITY DECLARED_DURATION_MISMATCH TOO_SHORT TOO_LONG DECODE_FAILED OTHER_INVALID'.split())
TRANSCRIPT=frozenset('TRANSCRIPT_EMPTY TRANSCRIPT_TOO_LONG TRANSCRIPT_NO_SPEECH TRANSCRIPT_LANGUAGE_INVALID TRANSCRIPT_RESPONSE_INVALID STT_PROVIDER_UNAVAILABLE'.split())
ENUMS={
    'stage':frozenset('TRANSCRIBE_REQUEST MEDIA_READ MEDIA_VALIDATE MEDIA_VALID STT_PROVIDER STT_PROVIDER_RETURNED TRANSCRIPT_VALIDATE TRANSCRIPT_VALID PERSISTENCE SUCCESS'.split()),
    'media_category':MEDIA,'transcript_category':TRANSCRIPT,
    'mime':frozenset('audio/webm audio/mp4 audio/m4a audio/mpeg audio/mp3 audio/wav audio/x-wav UNSUPPORTED'.split()),
    'container':frozenset('webm mp4 mp3 wav UNKNOWN'.split()),
    'codec':frozenset('opus vorbis aac alac mp3 mp3float pcm_s16le pcm_s24le pcm_s32le pcm_f32le pcm_f64le pcm_u8 UNKNOWN'.split()),
    'byte_bucket':frozenset('EMPTY LE_64K LE_1M LE_5M LE_20M GT_20M'.split()),
    'duration_bucket':frozenset('LT_2 LE_10 LE_30 LE_120 GT_120'.split()),
    'rate_bucket':frozenset('LOW LE_48K LE_192K HIGH'.split()),
    'discontinuity_direction':frozenset('NONE FORWARD_GAP BACKWARD_RESET'.split()),
    'discontinuity_bucket':frozenset('ZERO LE_10_MS LE_250_MS LE_1S GT_1S'.split()),
    'discontinuity_count_bucket':frozenset('ZERO ONE TWO_TO_FIVE MORE_THAN_FIVE'.split()),
}
FLAGS=frozenset('media_valid provider_started provider_returned persistence_reached persistence_succeeded recovered'.split())
COUNTS={'channel_count':8,'packet_count':20000,'frame_count':20000}


def observe(**facts):
    try:_observe(facts)
    except Exception:pass


def _observe(facts):
    trace=_current.get()
    if trace is None:return
    for key,value in facts.items():
        if key in ENUMS and type(value) is str and value in ENUMS[key]:
            trace[key]=value
            if key=='stage' and len(trace['stages'])<16:trace['stages'].append(value)
        elif key in FLAGS and type(value) is bool:trace[key]=value
        elif key in COUNTS and type(value) is int:trace[key]=min(COUNTS[key],max(0,value))


def byte_bucket(count):
    return 'EMPTY' if count==0 else 'LE_64K' if count<=65536 else 'LE_1M' if count<=1048576 else 'LE_5M' if count<=5242880 else 'LE_20M' if count<=20971520 else 'GT_20M'


def duration_bucket(seconds):
    return 'LT_2' if seconds<2 else 'LE_10' if seconds<=10 else 'LE_30' if seconds<=30 else 'LE_120' if seconds<=120 else 'GT_120'


def gap_bucket(seconds):
    return 'ZERO' if seconds==0 else 'LE_10_MS' if seconds<=.01 else 'LE_250_MS' if seconds<=.25 else 'LE_1S' if seconds<=1 else 'GT_1S'


def _emit(trace):
    global _logger
    with _lock:
        if _logger is None:
            OUTPUT.parent.mkdir(parents=True,exist_ok=True)
            logger=logging.getLogger('ulex.transcription.metadata');logger.propagate=False;logger.setLevel(logging.INFO)
            handler=RotatingFileHandler(OUTPUT,maxBytes=65536,backupCount=3,encoding='utf-8')
            handler.setFormatter(logging.Formatter('%(message)s'));logger.addHandler(handler);_logger=logger
    _logger.info(json.dumps(trace,separators=(',',':')))


def traced(function):
    @wraps(function)
    async def wrapper(*args,**kwargs):
        try:enabled=settings.GENERATION_DIAGNOSTICS and settings.APP_ENV.strip().lower() in {'development','test'}
        except Exception:enabled=False
        if not enabled:return await function(*args,**kwargs)
        trace={'version':1,'request_id':str(uuid.uuid4()),'stages':[],
            'provider_started':False,'provider_returned':False,'media_valid':False,
            'persistence_reached':False,'persistence_succeeded':False,'recovered':False}
        for key,input_name in [('operation_id','request_id'),('session_id','session_id')]:
            try:trace[key]=str(uuid.UUID(kwargs.get(input_name)))
            except (ValueError,TypeError,AttributeError):pass
        token=_current.set(trace);observe(stage='TRANSCRIBE_REQUEST')
        try:
            result=await function(*args,**kwargs)
            trace['http_class']='HTTP_200';trace['result']='RECOVERED' if trace['recovered'] else 'SUCCESS'
            observe(stage='SUCCESS')
            return result
        except HTTPException as error:
            trace['http_class']='HTTP_'+str(error.status_code) if error.status_code in {400,403,404,409,413,422,502,503} else 'HTTP_OTHER'
            trace['result']='REJECTED';raise
        except Exception:
            trace['http_class']='HTTP_500';trace['result']='FAILED';raise
        finally:
            try:_emit(trace)
            except Exception:pass
            finally:_current.reset(token)
    return wrapper
