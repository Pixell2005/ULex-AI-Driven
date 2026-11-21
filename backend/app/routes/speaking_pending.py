"""Owned, transcribed Speaking recovery. GET never calls any provider."""
from fastapi import APIRouter, Depends, Header, HTTPException
from typing import Annotated
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import _get_profile, require_material_access
from app.core.config import settings
from app.core import evaluation_diagnostics as diag
from app.services import speaking_state as stt, speaking_source as source
from app.services.supabase_service import supabase_get_one, supabase_select
from app.services.speaking_semantics import CEFR
from app.services import speaking_lifecycle as lifecycle
from app.services import generation_singleflight as coordination
from pydantic import BaseModel, ConfigDict
from uuid import UUID
from app.core import speaking_lifecycle_diagnostics as lifecycle_diag

router=APIRouter()
COLS='id,student_id,material_id,skill,score,cefr_level_at_session,writing_text,answers,created_at'
LIMIT=20

def student(user):
    if _get_profile(user.user_id).get('role')!='student':
        raise HTTPException(403,'Speaking is available to the Student owner only.')

def material(user,material_id):
    row=supabase_get_one('materials',{'id':material_id},'id,title,class_id,added_by,deletion_state')
    if not row:raise HTTPException(404,'Material not found.')
    require_material_access(user,row)

def recover(row,user,material_id,*,completed=False):
    """Recheck returned rows; service-role queries are not an ownership boundary."""
    if (str(row.get('student_id'))!=user.user_id or row.get('skill')!='speaking'
        or str(row.get('material_id'))!=material_id or (row.get('score') is not None and not completed)):
        return None
    try:
        if lifecycle.abandoned(row):return None
    except HTTPException:return None
    level=row.get('cefr_level_at_session')
    if level not in CEFR:return None
    try:
        stt.uuid_text(row.get('id'))
        saved=stt.state(row)
        if saved:transcript=stt.authoritative(row,saved['receipt'])
        elif row.get('writing_text') or (isinstance(row.get('answers'),dict) and stt.KEY in row['answers']):return None
        else:transcript=None
    except HTTPException:return None
    question=supabase_get_one('exercise_questions',{'session_id':str(row['id']),'question_index':'0'},'question_text')
    task=question.get('question_text') if isinstance(question,dict) else None
    if not isinstance(task,str) or not task.strip():return None
    actions=supabase_select('practice_generation_actions',{'session_id':f"eq.{row['id']}",
        'owner_id':f'eq.{user.user_id}','skill':'eq.speaking',
        'select':'action_id,owner_id,session_id,material_id,skill,cefr_level,safe_response','limit':'2'})
    if len(actions)!=1:return None
    action=actions[0];response=action.get('safe_response')
    if (str(action.get('owner_id'))!=user.user_id or str(action.get('session_id'))!=str(row['id'])
        or str(action.get('material_id'))!=material_id or action.get('skill')!='speaking'
        or action.get('cefr_level')!=level or not isinstance(response,dict)
        or response.get('session_id')!=str(row['id']) or response.get('material_id')!=material_id
        or response.get('skill')!='speaking' or response.get('question')!=task or response.get('level')!=level):return None
    try:snapshot=source.decode(response.get('instruction'),task,level)
    except ValueError:return None
    if not snapshot:return None  # Legacy without a validated action is not resumable.
    if snapshot['version']==3 and (snapshot['owner_id']!=user.user_id or snapshot['material_id']!=material_id or snapshot['action_id']!=action.get('action_id')):return None
    context=snapshot.get('public_context') if snapshot['version'] in (2,3) else None
    return {'session_id':str(row['id']),'material_id':material_id,'skill':'speaking','level':level,
        'question':task,'instruction':snapshot['instruction'],'speaking_context':{'text':context,**({'kind':'MODEL_PARAPHRASE'} if snapshot['version']==3 else {})} if context else None,
        'transcript':transcript,'evaluation_state':'pending' if transcript else 'generated'}

def pending_snapshot(user, material_id):
    rows=supabase_select('practice_sessions',{'student_id':f'eq.{user.user_id}',
        'material_id':f'eq.{material_id}','skill':'eq.speaking','score':'is.null',
        'or':f'({lifecycle.FILTER}.is.null,{lifecycle.FILTER}.neq.ABANDONED)',
        'select':COLS,'order':'created_at.desc,id.desc','limit':str(LIMIT)})
    rows=sorted(rows[:LIMIT],key=lambda r:(str(r.get('created_at','')),str(r.get('id',''))),reverse=True)
    for row in rows:
        payload=recover(row,user,material_id)
        if payload:return payload, str(rows[0]['id'])
    if len(rows)==LIMIT:
        # Older valid work may exist beyond the bounded window.
        raise HTTPException(409,'Could not confirm your saved practice. Retry this same practice action.')
    return None, None


@router.get('/speaking/pending/{material_id}')
async def pending_speaking(material_id:str,user:AuthenticatedUser=Depends(get_current_user)):
    material_id=stt.uuid_text(material_id);student(user)
    try:
        material(user,material_id)
        pending, _ = pending_snapshot(user, material_id)
        return {'success':True,'pending':pending}
    except (RuntimeError,ValueError):
        raise HTTPException(502,'Could not load Speaking transcript.') from None


class StartSpeaking(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action_id:UUID
    expected_session_id:UUID|None=None
    fresh:bool=False


start_router=APIRouter(route_class=lifecycle_diag.LifecycleRoute)

@start_router.post('/speaking/start-new/{material_id}')
async def start_new_speaking(material_id:str,body:StartSpeaking,user:AuthenticatedUser=Depends(get_current_user)):
    lifecycle_diag.observe(stage='MATERIAL_VALIDATION')
    try:material_id=stt.uuid_text(material_id)
    except HTTPException:lifecycle_diag.reject(400,'MATERIAL_INVALID','Invalid Speaking identifier.')
    lifecycle_diag.observe(stage='ACTIVE_STUDENT');student(user)
    if not settings.GENERATION_SINGLE_FLIGHT_ENABLED:
        raise coordination.unavailable()
    try:
        lifecycle_diag.observe(stage='MATERIAL_AUTHORIZATION')
        material(user,material_id)
        expected = str(body.expected_session_id) if body.expected_session_id else None
        observed_head = None
        if expected and not body.fresh:
            lifecycle_diag.observe(stage='PENDING_DISCOVERY')
            pending, observed_head = pending_snapshot(user, material_id)
            if pending and pending['session_id'] != expected:
                lifecycle_diag.reject(409, 'EXPECTED_SESSION_STALE', 'Unfinished practice changed. Choose again.')
        lifecycle_diag.observe(stage='CANONICAL_AUTHORIZATION')
        result = await coordination.invoke('prepare_speaking_generation', {
            'p_owner': user.user_id, 'p_material': material_id, 'p_action': str(body.action_id),
            'p_expected': expected, 'p_fresh': body.fresh, 'p_observed_head': observed_head,
        })
        coordination.reject_speaking_scope(result)
        if coordination.status_is(result, 'CONFLICT'):
            lifecycle_diag.reject(409, 'EXPECTED_SESSION_STALE', 'Unfinished practice changed. Choose again.')
        if (type(result) is not dict or set(result) != {'version','status','action_id','retired'}
            or type(result['version']) is not int or result['version'] != 1 or result['status'] != 'READY'
            or type(result['retired']) is not int or not 0 <= result['retired'] <= 2000):
            raise coordination.unavailable()
        try:
            action = str(UUID(result['action_id']))
        except (ValueError, AttributeError, TypeError):
            raise coordination.unavailable() from None
        lifecycle_diag.count(result['retired'])
        lifecycle_diag.observe(stage='SUCCESS',category='SUCCESS',replacement_authorized=True,
            retirement_started=result['retired'] > 0, retirement_completed=result['retired'] > 0,
            pending_found=result['retired'] > 0, pending_match=result['retired'] > 0 and body.expected_session_id is not None)
        return {'success':True,'action_id':action}
    except (RuntimeError,ValueError):
        lifecycle_diag.failure('REPLACEMENT_AUTH_FAILED')
        raise HTTPException(502,'Could not confirm Start New Practice. Please retry.') from None

router.include_router(start_router)

class SpeakingResume(BaseModel):
    model_config = ConfigDict(extra='forbid')
    transcription_receipt: UUID


@router.post('/evaluate/speaking-resume/{session_id}')
@diag.traced
async def evaluate_resumed_speaking(
    session_id: str, body: SpeakingResume, user: AuthenticatedUser = Depends(get_current_user),
    retry_ticket: Annotated[str | None, Header(alias='X-Evaluation-Retry')] = None,
):
    """Only evaluate the saved transcript identified by the confirmed receipt."""
    session_id=stt.uuid_text(session_id);student(user)
    receipt = str(body.transcription_receipt)
    try:
        row=supabase_get_one('practice_sessions',{'id':session_id,'student_id':user.user_id,'skill':'speaking'},COLS)
        if not row or str(row.get('student_id'))!=user.user_id or str(row.get('id'))!=session_id:raise HTTPException(404,'Practice session not found.')
        material_id=stt.uuid_text(row.get('material_id'));material(user,material_id)
        stt.authoritative(row, receipt)
        recovered=recover(row,user,material_id,completed=True)
        if not recovered or not recovered['transcript']:
            raise HTTPException(409,'Speaking transcript state is unavailable. Start a new practice.')
    except (RuntimeError,ValueError):
        raise HTTPException(502,'Could not load Speaking transcript.') from None
    from app.routes.evaluate import _evaluate_session, EvaluateRequest
    # Preserve the client-confirmed receipt across the shared owner check, claim,
    # dispatch and completion. Never substitute a newly loaded receipt.
    request = EvaluateRequest(session_id=session_id, transcription_receipt=receipt)
    return await _evaluate_session(request, user, retry_ticket=retry_ticket)


@router.post('/speaking/abandon/{session_id}')
async def abandon_speaking(session_id:str,user:AuthenticatedUser=Depends(get_current_user)):
    """Explicit leave: owner-only, unscored CAS; no transcript returned or provider call."""
    session_id=stt.uuid_text(session_id);student(user)
    try:
        row=supabase_get_one('practice_sessions',{'id':session_id},COLS)
        if not row or str(row.get('id'))!=session_id or str(row.get('student_id'))!=user.user_id or row.get('skill')!='speaking':
            raise HTTPException(404,'Practice session not found.')
        material_id=stt.uuid_text(row.get('material_id'));material(user,material_id)
        async with lifecycle.lock(user.user_id,material_id):
            from uuid import uuid4
            lifecycle.retire(user.user_id,material_id,session_id,str(uuid4()))
        return {'success':True}
    except (RuntimeError,ValueError):
        raise HTTPException(502,'Could not leave this practice. Please retry.') from None
