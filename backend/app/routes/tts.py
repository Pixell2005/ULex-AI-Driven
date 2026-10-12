"""
ULex Backend — Text-to-Speech route.

POST /api/ai/tts

Converts a listening script to playable MP3 audio using OpenAI TTS.
The audio is returned directly in the response body (not stored in Supabase).
The OpenAI API key is never exposed.
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.services.openai_service import generate_tts, TTS_MAX_CHARS
from app.services.listening_audio import generate_listening_audio, AudioFailure
from app.core import listening_tts_diagnostics as tts_diagnostics
from app.core.config import settings
from app.core.auth import AuthenticatedUser
from app.core.authorization import require_active_user, require_session_owner
from app.services.supabase_service import supabase_get_one
import uuid

router = APIRouter(prefix="/api/ai", tags=["AI"])

_VALID_LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}


@router.post('/tts/session/{session_id}', response_class=Response)
async def session_audio(session_id: str, user: AuthenticatedUser = Depends(require_active_user)) -> Response:
    """Synthesize the stored script without disclosing it to the browser."""
    try:
        uuid.UUID(session_id)
    except ValueError:
        raise HTTPException(400, 'Invalid session ID.')
    try:
        session = supabase_get_one('practice_sessions', {'id': session_id}, 'id,student_id,skill,cefr_level_at_session')
        if not session:
            raise HTTPException(404, 'Practice session not found.')
        require_session_owner(user, session)
        if session.get('skill') != 'listening':
            raise HTTPException(400, 'This session is not a Listening practice.')
        question = supabase_get_one('exercise_questions', {'session_id': session_id, 'question_index': '0'}, 'reading_passage')
        if not question or not question.get('reading_passage'):
            raise HTTPException(422, 'Listening audio source is unavailable.')
        from app.services.listening_source import validate_script
        validate_script(question['reading_passage'])
        audio = await generate_listening_audio(question['reading_passage'], session.get('cefr_level_at_session') or 'B1', generate_tts)
    except ValueError:
        raise HTTPException(422, 'Listening audio source is invalid.')
    except RuntimeError as error:
        if not isinstance(error, AudioFailure): tts_diagnostics.load_failure()
        raise HTTPException(502, 'Listening audio could not be generated.')
    return Response(content=audio, media_type='audio/mpeg', headers={'Cache-Control': 'no-store'})


# ── Request schema ────────────────────────────────────────────────────────────

class TTSRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=TTS_MAX_CHARS,
        description="Listening script to synthesise into speech.",
    )
    level: str = Field(
        ...,
        pattern=r"^(A1|A2|B1|B2|C1|C2)$",
        description="Student CEFR level (A1–C2). Used for future level-aware voice tuning.",
    )


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post(
    "/tts",
    response_class=Response,
    responses={
        200: {
            "content": {"audio/mpeg": {}},
            "description": "MP3 audio of the synthesised listening script.",
        },
        400: {"description": "Invalid input (empty text, invalid CEFR, text too long)."},
        401: {"description": "Missing or invalid Supabase access token."},
        502: {"description": "OpenAI TTS API failure."},
    },
)
async def text_to_speech(
    body: TTSRequest,
    _user: AuthenticatedUser = Depends(require_active_user),
) -> Response:
    """
    Convert a listening script into MP3 audio via OpenAI TTS.

    Request body:
        {
          "text":  "...",   // Listening script (1 – 3,000 characters)
          "level": "B1"     // CEFR level of the student
        }

    Response:
        Content-Type: audio/mpeg
        Body: raw MP3 bytes — play directly in an <audio> element or
              via the Web Audio API.

    Security:
        - OpenAI API key stays server-side only.
        - Audio is generated in-memory and never written to disk or Supabase.

    Notes:
        - Voice and model are configurable via OPENAI_TTS_VOICE / OPENAI_TTS_MODEL
          environment variables (defaults: alloy / tts-1).
        - CEFR level is accepted for future use; TTS currently has no per-level
          API parameter.
    """
    try:
        audio_bytes = await generate_tts(text=body.text, level=body.level)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={
            # Instruct browser to play inline rather than download.
            "Content-Disposition": "inline; filename=\"listening.mp3\"",
            # Expose size so clients can show progress.
            "Content-Length": str(len(audio_bytes)),
            # Allow frontend (different origin) to read the audio.
            "Access-Control-Allow-Origin": "*",
        },
    )
