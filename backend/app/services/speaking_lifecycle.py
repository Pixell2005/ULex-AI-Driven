"""Saved Speaking lifecycle checks and explicit abandon. No provider calls here."""
from contextlib import asynccontextmanager
import asyncio
import threading
import time
from fastapi import HTTPException
from app.services import speaking_state as stt
from app.services.supabase_service import supabase_get_one, supabase_update_one
from app.core import speaking_lifecycle_diagnostics as diag

KEY='_ulex_speaking_lifecycle_v1'
FILTER='answers->'+KEY+'->>state'
COLS='id,student_id,material_id,skill,score,answers,created_at'
_locks={}
_guard=threading.Lock()


def abandoned(row):
    answers=row.get('answers')
    marker=answers.get(KEY) if isinstance(answers,dict) else None
    if marker is None:return False
    if not isinstance(marker,dict) or type(marker.get('version')) is not int or marker.get('version')!=1 or marker.get('state')!='ABANDONED':
        diag.reject(409,'LIFECYCLE_METADATA_INVALID','Practice lifecycle is unavailable.')
    return True


def require_active(row):
    if row.get('score') is None and abandoned(row):
        raise HTTPException(409,'This unfinished practice was superseded. Return to Practice.')


@asynccontextmanager
async def lock(owner,material):
    """Serialize all event loops in one process; bounded waiters, no blocking IO thread."""
    key=(owner,material);acquired=False
    with _guard:
        if key not in _locks:
            if len(_locks)>=256:raise HTTPException(503,'Speaking is busy. Please retry.')
            _locks[key]=[threading.Lock(),0]
        entry=_locks[key]
        if entry[1]>=8:raise HTTPException(503,'Speaking is busy. Please retry.')
        entry[1]+=1
    try:
        deadline=time.monotonic()+30
        while not entry[0].acquire(blocking=False):
            if time.monotonic()>deadline:raise HTTPException(503,'Speaking is busy. Please retry.')
            await asyncio.sleep(.025)
        acquired=True
        yield
    finally:
        with _guard:
            if acquired:entry[0].release()
            entry[1]-=1
            if not entry[1]:_locks.pop(key,None)


def retire(owner,material,session_id,action):
    candidate={'id':session_id}
    row=supabase_get_one('practice_sessions',{'id':str(candidate['id'])},COLS+',writing_text')
    if (not row or str(row.get('id'))!=session_id or str(row.get('student_id'))!=owner or str(row.get('material_id'))!=material
        or row.get('skill')!='speaking' or row.get('score') is not None):
        diag.reject(409,'LIFECYCLE_STATE_CONFLICT','Practice changed. Check unfinished practice again.')
    if abandoned(row):return
    answers=row.get('answers') or {}
    if not isinstance(answers,dict):diag.reject(409,'LIFECYCLE_METADATA_INVALID','Practice lifecycle is unavailable.')
    saved_stt=answers.get(stt.KEY)
    receipt=saved_stt.get('receipt') if isinstance(saved_stt,dict) else None
    marker={'version':1,'state':'ABANDONED','replacement_action':action}
    diag.observe(stage='RETIREMENT',retirement_started=True)
    try:
        saved=supabase_update_one('practice_sessions',{'id':str(row['id']),'student_id':owner,
            'material_id':material,'skill':'speaking','score':None,FILTER:None,stt.FILTER:receipt},
            {'answers':{**answers,KEY:marker}})
    except (RuntimeError,ValueError):
        diag.failure('CAS_RETIRE_AMBIGUOUS');raise
    if (not saved or str(saved.get('id'))!=str(row['id']) or saved.get('score') is not None
        or (saved.get('answers') or {}).get(KEY)!=marker):
        diag.reject(409,'CAS_RETIRE_FAILED','Could not confirm the practice change. Retry Start New.')


def require_recoverable(owner, material, response):
    row = supabase_get_one('practice_sessions', {'id':response['session_id'],'student_id':owner}, COLS)
    if (not row or str(row.get('student_id')) != owner or str(row.get('material_id')) != material
        or row.get('skill') != 'speaking'):
        raise HTTPException(409, 'Practice unavailable.')
    require_active(row)
