"""
ULex Backend — Evaluation route.

POST /api/ai/evaluate

Evaluates a submitted exercise answer against the stored practice_sessions record.
The correct answer remains entirely server-side; it is never returned to the client.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.services.supabase_service import supabase_get_one, supabase_update_one
from app.services.openai_service import evaluate_writing, evaluate_speaking, EvaluationResult
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import require_session_owner

router = APIRouter(prefix="/api/ai", tags=["AI"])


# ── Request / Response schemas ─────────────────────────────────────────────────

class EvaluateRequest(BaseModel):
    session_id: str = Field(..., description="UUID of the practice_sessions row to evaluate")
    answer: str     = Field(..., min_length=1, max_length=10_000, description="Student's submitted answer text")
    # Optional submit-time metadata persisted onto the SAME practice_sessions row.
    duration_seconds: Optional[int]  = Field(None, ge=0, le=86_400)
    answers:          Optional[dict] = Field(None, description="Answer payload stored in practice_sessions.answers")


class EvaluateResponse(BaseModel):
    success:        bool
    session_id:     str
    skill:          str
    score:          int
    feedback:       str
    strengths:      Optional[list[str]]
    improvements:   Optional[list[str]]
    score_breakdown: Optional[dict]


# ── Objective scoring helpers ──────────────────────────────────────────────────

def _score_objective(submitted_index: int, correct_index: int) -> EvaluationResult:
    """
    Deterministic scoring for reading/listening.
    Correct answer is stored server-side in exercise_questions.correct_index.
    Client never sends or receives the correct_index.
    """
    is_correct = submitted_index == correct_index
    score = 100 if is_correct else 0

    if is_correct:
        feedback     = "Correct! Well done — your answer matches the expected response."
        strengths    = ["You identified the correct answer.", "Good reading/listening comprehension."]
        improvements = []
    else:
        feedback     = "Incorrect. Review the passage or audio again and try to identify the key information."
        strengths    = []
        improvements = [
            "Re-read or re-listen to the material carefully.",
            "Focus on the specific details asked in the question.",
        ]

    return EvaluationResult(
        score=score,
        feedback=feedback,
        strengths=strengths,
        improvements=improvements,
        score_breakdown={"comprehension": score},
    )


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/evaluate", response_model=EvaluateResponse)
async def evaluate_session(
    body: EvaluateRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> EvaluateResponse:
    """
    Evaluate a submitted answer for an existing practice session.

    Pipeline:
      1. Validate session_id (400)
      2. Fetch practice_sessions row (404 / 502)
      3. Reject speaking skill — transcription not yet implemented (400)
      4. Fetch exercise_questions row (404 / 502)
      5. Evaluate:
           reading/listening → deterministic correct_index comparison
           writing           → OpenAI structured evaluation
      6. UPDATE practice_sessions with score/feedback/strengths/improvements/score_breakdown
      7. Return EvaluateResponse (correct_index is NEVER included)

    Security:
      - correct_index stays server-side; it is never sent to the client.
      - Score is always server-computed; client-provided values are ignored.
      - Service-role key never appears in any response or log line.
    """

    # ── Step 1: UUID validation ───────────────────────────────────────────────
    try:
        uuid.UUID(body.session_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="session_id must be a valid UUID.")

    # ── Step 2: Fetch the practice_sessions row ───────────────────────────────
    # student_id fetched here for ownership check (Phase 15C).
    SESSION_COLS = "id,student_id,skill,cefr_level_at_session,writing_text"
    try:
        session_row = supabase_get_one(
            table="practice_sessions",
            filters={"id": body.session_id},
            columns=SESSION_COLS,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error fetching session: {exc}")

    if session_row is None:
        raise HTTPException(status_code=404, detail=f"Practice session '{body.session_id}' not found.")

    # ── Step 2b: Ownership check — BEFORE OpenAI evaluation ──────────────────
    require_session_owner(user=_user, session_row=session_row)

    skill = session_row.get("skill", "")
    level = session_row.get("cefr_level_at_session") or "B1"

    if skill not in ("reading", "listening", "writing", "speaking"):
        raise HTTPException(status_code=400, detail=f"Unsupported skill for evaluation: '{skill}'.")

    # ── Step 4: Fetch exercise_questions row (question_index = 0) ────────────
    QUESTION_COLS = "id,question_text,correct_index,options,reading_passage"
    try:
        question_row = supabase_get_one(
            table="exercise_questions",
            filters={"session_id": body.session_id, "question_index": "0"},
            columns=QUESTION_COLS,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error fetching question: {exc}")

    if question_row is None:
        raise HTTPException(
            status_code=404,
            detail=f"No exercise question found for session '{body.session_id}'.",
        )

    question_text = question_row.get("question_text", "")
    correct_index = question_row.get("correct_index")   # stays server-side only

    # ── Step 5: Evaluate ──────────────────────────────────────────────────────
    evaluation: EvaluationResult

    if skill == "speaking":
        # Speaking — OpenAI subjective evaluation from Whisper transcript.
        # Evaluation is restricted to text-observable criteria; pronunciation
        # and audio quality are explicitly excluded from the prompt.
        transcript = body.answer.strip()
        if not transcript:
            raise HTTPException(
                status_code=400,
                detail="Speaking transcript cannot be empty. Please transcribe your recording first.",
            )
        if not question_text:
            raise HTTPException(
                status_code=422,
                detail="No speaking prompt found for this session. Cannot evaluate without context.",
            )
        try:
            evaluation = await evaluate_speaking(
                question=question_text,
                transcript=transcript,
                level=level,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"Evaluation parse error: {exc}")
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    elif skill in ("reading", "listening"):
        # Objective evaluation — correct_index comparison
        try:
            submitted_index = int(body.answer)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="For reading/listening, 'answer' must be the 0-based integer index of the chosen option."
            )

        if correct_index is None:
            raise HTTPException(
                status_code=422,
                detail="No correct_index stored for this question. Cannot evaluate objectively.",
            )

        evaluation = _score_objective(submitted_index, int(correct_index))

    else:
        # Writing — OpenAI subjective evaluation
        if not body.answer.strip():
            raise HTTPException(status_code=400, detail="Writing answer cannot be empty.")

        try:
            evaluation = await evaluate_writing(
                question=question_text,
                student_answer=body.answer,
                level=level,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"Evaluation parse error: {exc}")
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    # ── Step 6: UPDATE practice_sessions ─────────────────────────────────────
    update_payload: dict = {
        "score":          evaluation.score,
        "feedback":       evaluation.feedback,
        "strengths":      evaluation.strengths or None,
        "improvements":   evaluation.improvements or None,
        "score_breakdown": evaluation.score_breakdown or None,
    }

    # For writing/speaking, also store the submitted text if not already saved
    if skill in ("writing", "speaking"):
        update_payload["writing_text"] = body.answer

    # Submit-time metadata (previously written by the client at insert time)
    if body.duration_seconds is not None:
        update_payload["duration_seconds"] = body.duration_seconds
    if body.answers is not None:
        update_payload["answers"] = body.answers

    try:
        persisted = supabase_update_one(
            table="practice_sessions",
            filters={"id": body.session_id, "student_id": str(session_row["student_id"])},
            data=update_payload,
        )
        if not persisted or str(persisted.get("id")) != body.session_id:
            raise HTTPException(409, "Practice session changed or disappeared; evaluation was not saved.")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=f"Failed to update practice session: {exc}")

    # ── Step 7: Return response (correct_index excluded) ──────────────────────
    return EvaluateResponse(
        success=True,
        session_id=body.session_id,
        skill=skill,
        score=evaluation.score,
        feedback=evaluation.feedback,
        strengths=evaluation.strengths or None,
        improvements=evaluation.improvements or None,
        score_breakdown=evaluation.score_breakdown or None,
    )
