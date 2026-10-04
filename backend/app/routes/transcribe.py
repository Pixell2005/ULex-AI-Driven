"""
ULex Backend — Speech transcription route.

POST /api/ai/transcribe

Accepts a multipart/form-data audio upload and returns the transcript
produced by OpenAI Whisper.  The audio is processed entirely in memory;
it is NOT stored to disk or Supabase.

Security:
  - OpenAI API key stays server-side — never appears in any response.
  - Audio bytes are not logged.
  - Maximum upload size is enforced before the bytes reach OpenAI.
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel

from app.services.openai_service import (
    transcribe_audio,
    WHISPER_MAX_BYTES,
    WHISPER_SUPPORTED_TYPES,
)
from app.core.auth import AuthenticatedUser
from app.core.authorization import require_active_user

router = APIRouter(prefix="/api/ai", tags=["AI"])

# FastAPI enforces this at the HTTP layer — rejects the body before it
# reaches our handler.  Set to Whisper's hard limit + a small buffer.
_MAX_UPLOAD_BYTES = WHISPER_MAX_BYTES + 512


# ── Response schema ───────────────────────────────────────────────────────────

class TranscribeResponse(BaseModel):
    success: bool
    transcript: str
    filename: str
    size_bytes: int


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_audio_endpoint(
    audio: UploadFile = File(
        ...,
        description=(
            "Audio file to transcribe. "
            f"Accepted types: {', '.join(sorted(WHISPER_SUPPORTED_TYPES))}. "
            f"Maximum size: {WHISPER_MAX_BYTES // 1_048_576} MB."
        ),
    ),
    _user: AuthenticatedUser = Depends(require_active_user),
) -> TranscribeResponse:
    """
    Transcribe spoken audio using OpenAI Whisper.

    Accepts multipart/form-data with a single field named 'audio'.

    Returns:
        {
          "success": true,
          "transcript": "...",
          "filename": "recording.webm",
          "size_bytes": 12345
        }

    Errors:
        400 — missing file, empty file, unsupported type
        413 — file too large (>25 MB)
        502 — OpenAI Whisper API failure
    """

    # ── Read upload ───────────────────────────────────────────────────────────
    if audio is None or not audio.filename:
        raise HTTPException(status_code=400, detail="No audio file was uploaded.")

    content_type: str = audio.content_type or "application/octet-stream"
    filename: str = audio.filename or "recording.bin"

    # Read all bytes — we validate size inside the service layer.
    # Reading fully ensures the connection is consumed even on validation errors.
    try:
        audio_bytes: bytes = await audio.read()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read uploaded file: {exc}")
    finally:
        await audio.close()

    # Enforce size limit early (before hitting OpenAI) for a clearer error.
    if len(audio_bytes) > _MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Audio file is too large ({len(audio_bytes) / 1_048_576:.1f} MB). "
                f"Maximum allowed size is {WHISPER_MAX_BYTES // 1_048_576} MB."
            ),
        )

    # ── Transcribe via Whisper ────────────────────────────────────────────────
    try:
        transcript = await transcribe_audio(
            audio_bytes=audio_bytes,
            filename=filename,
            content_type=content_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return TranscribeResponse(
        success=True,
        transcript=transcript,
        filename=filename,
        size_bytes=len(audio_bytes),
    )
