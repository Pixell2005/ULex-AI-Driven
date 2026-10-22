"""Owned Speaking STT; transient audio, durable server transcript/receipt."""
import hashlib
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from app.core.auth import AuthenticatedUser
from app.core.authorization import require_active_user
from app.services.openai_service import transcribe_audio
from app.services.speaking_media import bounded_read
from app.services.speaking_stt import model as stt_model
from app.services.supabase_service import supabase_get_one, supabase_update_one
from app.services import speaking_state as speaking
from app.core import transcription_diagnostics as diagnostics

router = APIRouter(prefix='/api/ai', tags=['AI'])


def load_owned(session_id, user):
    session_id = speaking.uuid_text(session_id)
    try: row = supabase_get_one('practice_sessions', {'id': session_id}, speaking.COLS)
    except Exception: raise HTTPException(502, 'Could not load Speaking transcript.') from None
    if not row: raise HTTPException(404, 'Practice session not found.')
    speaking.require_owner(user, row)
    return row


@router.get('/transcribe/session/{session_id}')
async def recover_transcript(session_id: str, user: AuthenticatedUser = Depends(require_active_user)):
    return speaking.public_state(load_owned(session_id, user))


@router.post('/transcribe')
@diagnostics.traced
async def transcribe_audio_endpoint(
    session_id: str = Form(...), request_id: str = Form(...),
    expected_receipt: str | None = Form(None), audio: UploadFile = File(...),
    user: AuthenticatedUser = Depends(require_active_user),
):
    try:
        session_id = speaking.uuid_text(session_id)
        request_id = speaking.uuid_text(request_id)
        expected = speaking.uuid_text(expected_receipt) if expected_receipt else None
        async with speaking.session_lock(session_id):
            row = load_owned(session_id, user)
            if row.get('score') is not None:
                raise HTTPException(409, 'Completed Speaking transcripts cannot be replaced.')
            prior = speaking.state(row)
            diagnostics.observe(stage='MEDIA_READ')
            body = await bounded_read(audio)
            audio_hash = hashlib.sha256(body).hexdigest()
            if prior and prior['request_id'] == request_id:
                if prior['audio_sha256'] != audio_hash:
                    raise HTTPException(409, 'Speaking transcription request conflicts with saved audio.')
                diagnostics.observe(recovered=True)
                return speaking.public_state(row)
            if expected != (prior['receipt'] if prior else None):
                raise HTTPException(409, 'Speaking transcript changed. Reload before retrying.')
            if prior and prior['version'] >= 1000:
                raise HTTPException(409, 'Speaking transcript state is unavailable. Start a new practice.')
            if not audio.filename: raise HTTPException(400, 'No audio file was uploaded.')
            try:
                text = await transcribe_audio(body, audio.filename, audio.content_type or 'application/octet-stream')
            except ValueError as error: raise HTTPException(400, str(error)) from None
            except RuntimeError: raise HTTPException(502, 'Speaking transcription is temporarily unavailable.') from None
            if (not isinstance(text, str) or not text.strip() or len(text.strip()) > 10000
                    or text.strip().casefold() in {'no speech detected', '(no speech detected)'}):
                diagnostics.observe(stage='TRANSCRIPT_VALIDATE',transcript_category='TRANSCRIPT_RESPONSE_INVALID')
                raise HTTPException(422, 'Speaking transcript could not be validated.')
            text = text.strip()
            item = {'receipt': str(uuid.uuid4()), 'request_id': request_id, 'provider': stt_model(),
                    'version': prior['version'] + 1 if prior else 1,
                    'audio_sha256': audio_hash, 'text_sha256': speaking.digest(text)}
            payload = {'writing_text': text, 'answers': {**(row.get('answers') or {}), speaking.KEY: item}}
            diagnostics.observe(stage='PERSISTENCE',persistence_reached=True)
            try:
                from app.services.speaking_lifecycle import FILTER as lifecycle_filter
                saved = supabase_update_one(table='practice_sessions',
                    filters={'id': session_id, 'student_id': user.user_id, 'skill': 'speaking', 'score': None,
                             speaking.FILTER: expected,lifecycle_filter:None}, data=payload)
            except Exception: saved = None
            if saved and str(saved.get('id')) == session_id:
                diagnostics.observe(persistence_succeeded=True)
                return speaking.public_state({**row, **payload})
            winner = load_owned(session_id, user)
            current = speaking.state(winner)
            if current and current['request_id'] == request_id and current['audio_sha256'] == audio_hash:
                diagnostics.observe(persistence_succeeded=True,recovered=True)
                return speaking.public_state(winner)
            if winner.get('score') is not None or (current['receipt'] if current else None) != expected:
                raise HTTPException(409, 'Speaking transcript changed. Reload before retrying.')
            raise HTTPException(502, 'Could not confirm the saved Speaking transcript. Retry the same recording.')
    finally:
        await audio.close()
