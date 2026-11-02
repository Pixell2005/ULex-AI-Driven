"""Opt-in fixed metadata for two Reading/Listening outbound boundaries only."""
from contextlib import contextmanager
from pathlib import Path
from logging.handlers import RotatingFileHandler
import asyncio
import json
import logging
import threading
from time import perf_counter
import uuid
import httpx
from app.core.config import settings
from app.core import generation_diagnostics as generation

OUTPUT = Path(__file__).resolve().parents[2] / '.diagnostics' / 'outbound_transport.jsonl'
OPERATIONS = {'SUPABASE_METADATA': 'MATERIAL_LOAD', 'SUPABASE_STORAGE_DOWNLOAD': 'PDF_EXTRACTION'}
_logger = None
_lock = threading.Lock()


class _QuietHandler(RotatingFileHandler):
    def handleError(self, record):
        # Do not let logging print sink errors, paths or exception messages.
        pass


def _emit(record):
    global _logger
    with _lock:
        if _logger is None:
            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            logger = logging.getLogger('ulex.outbound_transport.safe')
            logger.propagate = False
            logger.setLevel(logging.INFO)
            handler = _QuietHandler(OUTPUT, maxBytes=65536, backupCount=3, encoding='utf-8')
            handler.setFormatter(logging.Formatter('%(message)s'))
            logger.addHandler(handler)
            _logger = logger
    _logger.info(json.dumps(record, separators=(',', ':')))


def _context(operation):
    if not (settings.GENERATION_DIAGNOSTICS and settings.APP_ENV.strip().lower() in {'development', 'test'}):
        return None
    if operation not in OPERATIONS:
        return None
    trace = generation._current.get()
    if trace is None:
        return None
    # Project only three independently validated fields. Never copy trace.data.
    data = trace.data
    # Native PDF downloads run inside the locator stage; legacy extraction
    # keeps its existing stage. The operation span itself proves Storage I/O.
    stages = {OPERATIONS[operation]}
    if operation == 'SUPABASE_STORAGE_DOWNLOAD': stages.add('MATERIAL_LOCATOR')
    if data.get('skill') not in {'reading', 'listening'} or data.get('final_stage') not in stages:
        return None
    if type(data.get('request_id')) is not str:
        return None
    identifier = str(uuid.UUID(data['request_id']))
    return {'request_id': identifier, 'skill': data['skill'], 'stage': data['final_stage'],
            'operation_category': operation, 'client_scope': 'PER_CALL_CONTEXT_MANAGER', 'attempt': 1}


def _elapsed(seconds):
    return ('LT_250MS' if seconds < .25 else '250MS_1S' if seconds < 1 else
            '1S_5S' if seconds < 5 else '5S_10S' if seconds < 10 else '10S_PLUS')


def _exception(error):
    # Never use str/repr(error) or an arbitrary subclass's name.
    if isinstance(error, asyncio.CancelledError):
        return 'CancelledError'
    for kind in (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout,
                 httpx.ConnectError, httpx.ReadError, httpx.WriteError,
                 httpx.RemoteProtocolError, httpx.LocalProtocolError, httpx.TimeoutException,
                 httpx.TransportError, httpx.HTTPError):
        if isinstance(error, kind):
            return kind.__name__
    return 'OTHER_EXCEPTION'


class _Event:
    def __init__(self, record=None):
        self.record = record

    def response(self, status):
        try:
            if self.record is not None and type(status) is int and 100 <= status < 600:
                self.record['http_status_class'] = str(status // 100) + 'XX'
                self.record['outcome'] = 'HTTP_SUCCESS' if status == 200 else 'HTTP_ERROR'
        except Exception:
            pass


@contextmanager
def span(operation):
    """Observe only; preserve the exact outbound call, cleanup and exception."""
    record = None
    try:
        record = _context(operation)
        started = perf_counter() if record is not None else None
        if record is not None:
            record.update(outcome='EXCEPTION', exception_class=None)
    except Exception:
        record = None
        started = None
    event = _Event(record)
    try:
        yield event
    except BaseException as error:
        try:
            if record is not None:
                record['exception_class'] = _exception(error)
                record['outcome'] = 'CANCELLED' if isinstance(error, asyncio.CancelledError) else 'EXCEPTION'
        except Exception:
            pass
        raise
    finally:
        try:
            if record is not None:
                record['elapsed_bucket'] = _elapsed(max(0.0, perf_counter() - started))
                _emit(record)
        except Exception:
            pass  # Observation/sink failure cannot mask return, error or cleanup.
