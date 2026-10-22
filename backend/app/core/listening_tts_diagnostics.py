"""TTS fixed stages/categories and bounded counts only. No exception strings."""
from contextvars import ContextVar
from dataclasses import dataclass
import logging
import uuid
import httpx
import openai

STAGES = frozenset('LISTENING_TTS_PARSE LISTENING_TTS_SETUP LISTENING_TTS_PROVIDER LISTENING_TTS_MEDIA LISTENING_TTS_SEGMENT_DECODE LISTENING_TTS_DURATION_CHECK LISTENING_TTS_RESAMPLE LISTENING_TTS_COMBINE LISTENING_TTS_FINAL_ENCODE LISTENING_TTS_FINAL_VALIDATE LISTENING_TTS_LOAD'.split())
CATEGORIES = frozenset('SOURCE CONFIG CODEC PROVIDER MEDIA FRAME_INTEGRITY DECODE SAMPLE_COUNT RESAMPLE COMBINE ENCODE FINAL_VALIDATE TIMEOUT LOAD INTERNAL SUCCESS'.split())
logger = logging.getLogger(__name__)


@dataclass
class Trace:
    run_id: str
    stage: str = 'LISTENING_TTS_PARSE'
    turn_index: int = 0
    turn_count: int = 0
    delivery_mode: str = 'DIALOGUE'
    narration_chunk_count: int = 0
    sentence_pause_count: int = 0
    paragraph_pause_count: int = 0


current: ContextVar[Trace | None] = ContextVar('listening_tts_trace', default=None)


def stage(value, *, turn_index=None, turn_count=None):
    trace = current.get()
    if trace is None: return
    if type(value) is str and value in STAGES: trace.stage = value
    if type(turn_index) is int: trace.turn_index = max(0,min(24,turn_index))
    if type(turn_count) is int: trace.turn_count = max(0,min(24,turn_count))


def result(category):
    trace = current.get()
    if trace is None: return
    try:
        category = category if type(category) is str and category in CATEGORIES else 'INTERNAL'
        log = logger.info if category == 'SUCCESS' else logger.warning
        log('listening_tts run=%s stage=%s category=%s turn_index=%d turn_count=%d',
            trace.run_id, trace.stage, category, trace.turn_index, trace.turn_count)
        if category == 'SUCCESS':
            logger.info('listening_delivery mode=%s narration_chunks=%d sentence_pauses=%d paragraph_pauses=%d',
                trace.delivery_mode,trace.narration_chunk_count,trace.sentence_pause_count,trace.paragraph_pause_count)
    except Exception:
        pass  # Diagnostic availability must never affect synthesis.


def begin():
    return current.set(Trace(str(uuid.uuid4())))


def delivery(mode, chunks=0, sentence_pauses=0, paragraph_pauses=0):
    trace=current.get()
    if trace is None: return
    if type(mode) is str and mode in {'NARRATOR','DIALOGUE'}: trace.delivery_mode=mode
    for field,value in [('narration_chunk_count',chunks),('sentence_pause_count',sentence_pauses),('paragraph_pause_count',paragraph_pauses)]:
        if type(value) is int: setattr(trace,field,max(0,min(6,value)))


def load_failure():
    token = begin()
    try:
        stage('LISTENING_TTS_LOAD'); result('LOAD')
    finally:
        current.reset(token)


# Output names are literals, never runtime class names or provider data.
_TRANSPORT_FAILURES = (
    (httpx.ConnectTimeout, 'CONNECT_TIMEOUT', 'ConnectTimeout'),
    (httpx.ReadTimeout, 'READ_TIMEOUT', 'ReadTimeout'),
    (httpx.WriteTimeout, 'WRITE_TIMEOUT', 'WriteTimeout'),
    (httpx.PoolTimeout, 'POOL_TIMEOUT', 'PoolTimeout'),
)
_SDK_FAILURES = (
    (openai.APITimeoutError, 'API_TIMEOUT', 'APITimeoutError'),
    (openai.APIConnectionError, 'API_CONNECTION', 'APIConnectionError'),
    (openai.RateLimitError, 'RATE_LIMIT', 'RateLimitError'),
    (openai.AuthenticationError, 'AUTHENTICATION', 'AuthenticationError'),
    (openai.BadRequestError, 'BAD_REQUEST', 'BadRequestError'),
    (openai.PermissionDeniedError, 'PERMISSION', 'PermissionDeniedError'),
    (openai.NotFoundError, 'NOT_FOUND', 'NotFoundError'),
    (openai.ConflictError, 'CONFLICT', 'ConflictError'),
    (openai.UnprocessableEntityError, 'UNPROCESSABLE', 'UnprocessableEntityError'),
)


def classify_provider_failure(error):
    """Inspect known types and bounded SDK causes only; no text/body access."""
    cause = error
    for _ in range(4):
        for kind, category, fixed in _TRANSPORT_FAILURES:
            if isinstance(cause, kind):
                return category, fixed, None
        if not isinstance(cause, openai.APIConnectionError):
            break
        cause = cause.__cause__
    status = None
    if isinstance(error, openai.APIStatusError):
        code = error.status_code
        if type(code) is int:
            status = 'HTTP_4XX' if 400 <= code < 500 else 'HTTP_5XX' if 500 <= code < 600 else None
    for kind, category, fixed in _SDK_FAILURES:
        if isinstance(error, kind):
            return category, fixed, status
    if isinstance(error, openai.APIStatusError):
        category = 'PROVIDER_4XX' if status == 'HTTP_4XX' else 'PROVIDER_5XX' if status == 'HTTP_5XX' else 'OTHER_PROVIDER'
        fixed = 'InternalServerError' if isinstance(error, openai.InternalServerError) else 'APIStatusError'
        return category, fixed, status
    return 'OTHER_PROVIDER', 'APIError' if isinstance(error, openai.APIError) else 'OTHER', None


def elapsed_bucket(seconds):
    for limit, label in ((1, 'LT_1S'), (5, '1S_5S'), (15, '5S_15S'), (30, '15S_30S'), (60, '30S_60S')):
        if seconds < limit:
            return label
    return '60S_PLUS'


def provider_failure(error, elapsed):
    """Supplement the existing fixed-stage log; sink failures remain harmless."""
    try:
        trace = current.get()
        if trace is None or trace.stage != 'LISTENING_TTS_PROVIDER':
            return
        category, fixed, status = classify_provider_failure(error)
        logger.warning(
            'listening_tts_provider run_id=%s stage=LISTENING_TTS_PROVIDER turn_index=%d turn_count=%d provider_failure_category=%s exception_class_fixed=%s elapsed_bucket=%s provider_http_status_class=%s',
            trace.run_id, trace.turn_index, trace.turn_count, category, fixed,
            elapsed_bucket(elapsed), status or 'NONE',
        )
    except Exception:
        pass


def retry(succeeded):
    """One synthesis budget, fixed reason, no provider payload or identifiers."""
    try:
        trace = current.get()
        if trace is None or type(succeeded) is not bool:
            return
        logger.info(
            'listening_tts_retry run_id=%s stage=LISTENING_TTS_PROVIDER turn_index=%d turn_count=%d retry_attempted=true retry_reason=READ_TIMEOUT retry_succeeded=%s',
            trace.run_id, trace.turn_index, trace.turn_count, 'true' if succeeded else 'false',
        )
    except Exception:
        pass
