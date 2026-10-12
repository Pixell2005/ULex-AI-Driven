"""TTS fixed stages/categories and bounded counts only. No exception strings."""
from contextvars import ContextVar
from dataclasses import dataclass
import logging
import uuid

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
