"""Server-owned no-migration Speaking lifecycle. No provider calls here."""
from functools import wraps
from contextlib import asynccontextmanager
import asyncio
import threading
import time
import uuid
from fastapi import HTTPException
from app.services import speaking_state as stt
from app.services.supabase_service import supabase_select, supabase_get_one, supabase_update_one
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


def active_rows(owner,material):
    result=[]
    for offset in range(0,2000,100):
        rows=supabase_select('practice_sessions',{'student_id':'eq.'+owner,'material_id':'eq.'+material,
            'skill':'eq.speaking','score':'is.null','select':COLS,'order':'created_at.desc,id.desc',
            'or':f'({FILTER}.is.null,{FILTER}.neq.ABANDONED)','limit':'100','offset':str(offset)})
        for row in rows:
            if (str(row.get('student_id'))!=owner or str(row.get('material_id'))!=material
                or row.get('skill')!='speaking' or row.get('score') is not None):continue
            if not abandoned(row):result.append(row)
        if len(rows)<100:return sorted(result,key=lambda r:(str(r.get('created_at','')),str(r.get('id',''))),reverse=True)
    diag.count(2001)
    diag.reject(409,'UNFINISHED_SCAN_LIMIT','Too much unfinished practice to confirm safely. Contact your administrator.')


def newest(owner,material):
    rows=supabase_select('practice_sessions',{'student_id':'eq.'+owner,'material_id':'eq.'+material,
        'skill':'eq.speaking','select':COLS,'order':'created_at.desc,id.desc','limit':'1'})
    if not rows:return None
    row=rows[0]
    if str(row.get('student_id'))!=owner or str(row.get('material_id'))!=material or row.get('skill')!='speaking':
        diag.reject(409,'LIFECYCLE_STATE_CONFLICT','Practice context changed.')
    return row


def prepare(owner,material,expected,action,*,current_id=None):
    """Caller holds material lock; retire every legacy active row before authorization."""
    diag.observe(stage='UNFINISHED_SCAN')
    try:rows=active_rows(owner,material)
    except (RuntimeError,ValueError):
        diag.failure('UNFINISHED_SCAN_FAILED');raise
    diag.count(len(rows))
    if not rows:
        last=newest(owner,material)
        if last and last.get('score') is None and abandoned(last):
            marker=last['answers'][KEY]
            if expected is not None and str(last['id'])!=expected:
                diag.reject(409,'EXPECTED_SESSION_STALE','Practice changed. Check unfinished practice again.')
            diag.observe(stage='CANONICAL_AUTHORIZATION')
            try:canonical=stt.uuid_text(marker.get('replacement_action'))
            except HTTPException:diag.reject(400,'CANONICAL_ACTION_INVALID','Invalid Speaking identifier.')
            diag.observe(retirement_completed=True)
            return canonical
        if expected is not None:diag.reject(409,'EXPECTED_SESSION_STALE','Practice changed. Check unfinished practice again.')
        return action
    if expected is None or not any(str(r['id'])==expected for r in rows):
        diag.reject(409,'EXPECTED_SESSION_MISSING' if expected is None else 'EXPECTED_SESSION_STALE','Unfinished practice changed. Choose Resume or Start New again.')
    diag.observe(stage='ACTION_VALIDATION')
    if supabase_select('practice_generation_actions',{'action_id':'eq.'+action,'select':'action_id','limit':'1'}):
        diag.reject(409,'ACTION_ALREADY_USED','This practice action was already used. Choose Start New again.')
    # A stale confirmation must never abandon a newer tab's practice.
    boundary=next(r for r in rows if str(r['id'])==expected)
    if current_id!=expected and any((str(r.get('created_at','')),str(r['id']))>(str(boundary.get('created_at','')),expected) for r in rows):
        diag.reject(409,'EXPECTED_SESSION_STALE','Unfinished practice changed. Choose Resume or Start New again.')
    # Oldest first: retain canonical retry behavior on ambiguous writes.
    for candidate in reversed(rows):
        retire(owner,material,str(candidate['id']),action)
    diag.observe(retirement_completed=True)
    return action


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


def prepare_fresh(owner,material,action):
    """Explicit new start; no saved task/transcript recovery and no provider work."""
    # A retry of an already persisted start must not retire its own new session.
    used=supabase_select('practice_generation_actions',{'action_id':'eq.'+action,
        'select':'owner_id,material_id,skill,session_id','limit':'1'})
    if used:
        entry=used[0]
        if (str(entry.get('owner_id'))!=owner or str(entry.get('material_id'))!=material or entry.get('skill')!='speaking'):
            raise HTTPException(409,'Practice action is unavailable.')
        row=supabase_get_one('practice_sessions',{'id':str(entry.get('session_id'))},COLS)
        if not row or str(row.get('student_id'))!=owner or str(row.get('material_id'))!=material or row.get('skill')!='speaking':
            raise HTTPException(409,'Practice action is unavailable.')
        require_active(row)
        if row.get('score') is not None:raise HTTPException(409,'Practice action is already complete.')
        return action
    rows=active_rows(owner,material)
    expected=str(rows[0]['id']) if rows else None
    return prepare(owner,material,expected,action,current_id=expected)


def before_generation(owner,material,action,existing=None):
    if existing:
        row=supabase_get_one('practice_sessions',{'id':existing['session_id'],'student_id':owner},COLS)
        if (not row or str(row.get('student_id'))!=owner or str(row.get('material_id'))!=material
            or row.get('skill')!='speaking'):raise HTTPException(409,'Practice unavailable.')
        require_active(row)
        return
    if active_rows(owner,material):raise HTTPException(409,'An unfinished Speaking practice exists. Choose Resume or Start New.')
    last=newest(owner,material)
    if last and last.get('score') is None and abandoned(last) and last['answers'][KEY].get('replacement_action')!=action:
        raise HTTPException(409,'Start New authorization changed. Return to Practice.')


def generation_guard(function):
    @wraps(function)
    async def wrapped(body,_user):
        if body.skill!='speaking':return await function(body,_user)
        body=body.model_copy(update={'material_id':stt.uuid_text(body.material_id)})
        async with lock(_user.user_id,body.material_id):
            return await function(body,_user)
    return wrapped
