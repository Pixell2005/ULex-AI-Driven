"""
ULex Backend — Evaluation route.

POST /api/ai/evaluate

Evaluates a submitted exercise answer against the stored practice_sessions record.
The correct answer remains entirely server-side; it is never returned to the client.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
import json
from pydantic import BaseModel, Field

from app.services.supabase_service import supabase_get_one, supabase_update_one, supabase_select
from app.services.openai_service import evaluate_writing, evaluate_speaking, EvaluationResult
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import require_session_owner

router = APIRouter(prefix="/api/ai", tags=["AI"])


# ── Request / Response schemas ─────────────────────────────────────────────────

class EvaluateRequest(BaseModel):
    session_id: str = Field(..., description="UUID of the practice_sessions row to evaluate")
    answer: Optional[str] = Field(None, min_length=1, max_length=10_000, description="Student's submitted answer text")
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

def _score_objective(correct_count: int, total: int) -> EvaluationResult:
    score = round(correct_count / total * 100)
    return EvaluationResult(
        score=score, feedback=f'You answered {correct_count} of {total} questions correctly.',
        strengths=['Good comprehension.'] if correct_count else [],
        improvements=['Review the passage or replay the audio and focus on the question details.'] if correct_count < total else [],
        score_breakdown={'comprehension': score},
    )


async def reject_duplicate_keys(request: Request) -> None:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    try:
        json.loads(await request.body(), object_pairs_hook=unique)
    except ValueError:
        raise HTTPException(400, 'Malformed answer payload or duplicate question index.')


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/evaluate", response_model=EvaluateResponse, dependencies=[Depends(reject_duplicate_keys)])
async def evaluate_session(
    body: EvaluateRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> EvaluateResponse:
    """
    Evaluate a submitted answer for an existing practice session.

    Pipeline:
      1. Validate session_id (400)
      2. Fetch practice_sessions row (404 / 502)
      3. Verify ownership and supported skill
      4. Fetch all objective questions or the productive task (404 / 502)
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
    SESSION_COLS = "id,student_id,skill,cefr_level_at_session,writing_text,question_count"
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

    # Objective evaluation loads every indexed question, not only position zero.
    try:
        if skill in ('reading', 'listening'):
            question_rows = supabase_select('exercise_questions', {
                'session_id': f'eq.{body.session_id}',
                'select': 'question_index,question_text,correct_index,options',
                'order': 'question_index.asc',
            })
            question_row = question_rows[0] if question_rows else None
        else:
            question_row = supabase_get_one('exercise_questions', {'session_id': body.session_id, 'question_index': '0'}, 'id,question_text')
    except (ValueError, RuntimeError):
        raise HTTPException(502, 'Could not retrieve stored exercise questions.')
    if question_row is None:
        raise HTTPException(404, 'No exercise questions found for this session.')
    question_text = question_row.get('question_text', '')

    if skill == "speaking":
        # Speaking — OpenAI subjective evaluation from Whisper transcript.
        # Evaluation is restricted to text-observable criteria; pronunciation
        # and audio quality are explicitly excluded from the prompt.
        transcript = (body.answer or '').strip()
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

    elif skill in ('reading', 'listening'):
        total = len(question_rows)
        if [q.get('question_index') for q in question_rows] != list(range(total)) or session_row.get('question_count') not in (None, total):
            raise HTTPException(422, 'Stored exercise question set is inconsistent.')
        selections = body.answers
        # Preserve old one-question sessions without permitting a five-question bypass.
        if selections is None and total == 1 and body.answer in ('0', '1', '2', '3'):
            selections = {'0': int(body.answer)}
        if not isinstance(selections, dict) or set(selections) != {str(i) for i in range(total)}:
            raise HTTPException(400, 'Answer every question exactly once using its question index.')
        correct_count = 0
        for i, question in enumerate(question_rows):
            options, key, selected = question.get('options'), question.get('correct_index'), selections[str(i)]
            if not isinstance(options, list) or len(options) < 2 or type(key) is not int or not 0 <= key < len(options):
                raise HTTPException(422, 'Stored objective question is invalid.')
            if type(selected) is not int or not 0 <= selected < len(options):
                raise HTTPException(400, 'Selections must be valid integer option indexes.')
            correct_count += selected == key
        evaluation = _score_objective(correct_count, total)
        body.answers = selections  # Persist only the validated complete answer map.

    else:
        # Writing — OpenAI subjective evaluation
        if not (body.answer or '').strip():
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
