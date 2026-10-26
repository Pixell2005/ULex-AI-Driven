"""Server-only Speaking receipt state over existing JSONB/text fields."""
from contextlib import asynccontextmanager
import asyncio
import hashlib
import threading
import uuid
from fastapi import HTTPException
from app.core.authorization import _get_profile

KEY = '_ulex_speaking_stt_v1'
FILTER = 'answers->' + KEY + '->>receipt'
COLS = 'id,student_id,skill,score,writing_text,answers'
_locks = {}
_guard = threading.Lock()

def uuid_text(value):
    try: return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, 'Invalid Speaking identifier.') from None

def require_owner(user, row):
    profile = _get_profile(user.user_id)
    if profile.get('role') != 'student' or str(row.get('student_id')) != user.user_id:
        raise HTTPException(403, 'Speaking is available to the Student owner only.')
    if row.get('skill') != 'speaking':
        raise HTTPException(400, 'This session is not a Speaking practice.')
    from app.services.speaking_lifecycle import require_active
    require_active(row)

def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def state(row):
    answers = row.get('answers')
    item = answers.get(KEY) if isinstance(answers, dict) else None
    text = row.get('writing_text')
    if item is None: return None
    try:
        valid = (isinstance(item, dict) and item.get('provider') in {'whisper-1','gpt-transcribe'}
                 and type(item.get('version')) is int and 1 <= item['version'] <= 1000
                 and isinstance(text, str) and bool(text.strip()) and len(text) <= 10000
                 and item.get('text_sha256') == digest(text)
                 and isinstance(item.get('audio_sha256'), str) and len(item['audio_sha256']) == 64
                 and all(c in '0123456789abcdef' for c in item['audio_sha256'])
                 and uuid_text(item.get('receipt')) == item['receipt']
                 and uuid_text(item.get('request_id')) == item['request_id'])
    except HTTPException: valid = False
    if not valid: raise HTTPException(409, 'Speaking transcript state is unavailable. Start a new practice.')
    return item

def authoritative(row, receipt, answer=None):
    saved = state(row)
    if not saved: raise HTTPException(409, 'Transcribe your recording before evaluating Speaking.')
    if not receipt or str(receipt) != saved['receipt']:
        raise HTTPException(409, 'Speaking transcript changed. Reload before retrying.')
    if answer is not None and answer.strip() != row['writing_text']:
        raise HTTPException(409, 'Speaking answer does not match the saved transcript.')
    return row['writing_text']

def public_state(row):
    saved = state(row)
    return {'success': True, 'session_id': str(row['id']), 'completed': row.get('score') is not None,
            'transcript': row['writing_text'] if saved else None,
            'receipt': saved['receipt'] if saved else None, 'version': saved['version'] if saved else 0}

@asynccontextmanager
async def session_lock(session_id):
    """Bounded process/loop lock; cross-worker correctness uses database receipt CAS."""
    key = (id(asyncio.get_running_loop()), uuid_text(session_id))
    with _guard:
        if key not in _locks:
            if len(_locks) >= 256: raise HTTPException(503, 'Speaking is busy. Please retry shortly.')
            _locks[key] = [asyncio.Lock(), 0]
        entry = _locks[key]
        if entry[1] >= 8: raise HTTPException(503, 'Speaking is busy. Please retry shortly.')
        entry[1] += 1
    try:
        async with entry[0]: yield
    finally:
        with _guard:
            entry[1] -= 1
            if not entry[1]: _locks.pop(key, None)
