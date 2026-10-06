"""
ULex Backend — AI routes.

POST /api/ai/test      — OpenAI connectivity test (dev only).
POST /api/ai/exercise  — Generate one structured practice exercise from a PDF material.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.openai_service import generate_test_question, generate_exercise
from app.services.supabase_service import supabase_get_one, supabase_insert, supabase_delete, supabase_insert_many, extract_storage_path
from app.services.pdf_service import extract_from_private_storage
from app.services.exercise_design import load_recent_context, LEVELS
from app.routes.admin import require_admin
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import require_material_access

router = APIRouter(prefix="/api/ai", tags=["AI"])

_MATERIAL_COLS = "id,chapter_id,class_id,title,description,file_name,file_size_bytes,file_url,added_by"


# ── /test ─────────────────────────────────────────────────────────────────────

class AITestRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=200, examples=["introducing yourself"])
    level: str = Field(..., pattern=r"^(A1|A2|B1|B2|C1|C2)$", examples=["A1"])


class AITestResponse(BaseModel):
    success: bool
    model: str
    question: str


def require_development() -> None:
    if settings.APP_ENV.strip().lower() != "development":
        raise HTTPException(404, "Not found.")


def require_dev_admin(
    _development: None = Depends(require_development),
    user: AuthenticatedUser = Depends(require_admin),
) -> AuthenticatedUser:
    return user


@router.post("/test", response_model=AITestResponse)
async def ai_test(body: AITestRequest, _user: AuthenticatedUser = Depends(require_dev_admin)) -> AITestResponse:
    """
    OpenAI connectivity test (developer use only).
    The API key is never returned in any response.
    """
    try:
        question = await generate_test_question(topic=body.topic, level=body.level)
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return AITestResponse(success=True, model=settings.OPENAI_MODEL, question=question)


# ── /exercise ─────────────────────────────────────────────────────────────────

class ExerciseRequest(BaseModel):
    material_id: str = Field(..., examples=["74b8069b-7f05-42d1-9969-c9ec0e13ccf0"])
    level: str       = Field(..., pattern=r"^(A1|A2|B1|B2|C1|C2)$", examples=["B1"])
    skill: str       = Field(..., pattern=r"^(reading|writing|listening|speaking)$", examples=["reading"])


class SafeQuestion(BaseModel):
    question_index: int
    question: str
    options: list[str]


class ExerciseResponse(BaseModel):
    """
    Public API response for a generated exercise.

    Security: correct_index (answer key) is intentionally excluded.
    - It is persisted server-side in exercise_questions.correct_index when the
      exercise is generated (backend writes it with the service-role key).
    - The evaluator reads it from Supabase; it is never returned to the browser.

    session_id identifies the practice_sessions row created for this exercise;
    the client sends it back to /api/ai/evaluate on submit.
    """
    success:       bool
    session_id:    str
    material_id:   str
    level:         str
    skill:         str
    instruction:   str
    question:      str
    options:       Optional[list[str]]
    passage:       Optional[str]
    script:        Optional[str] = None  # never return the listening transcript
    questions:     list[SafeQuestion] = Field(default_factory=list)


@router.post("/exercise", response_model=ExerciseResponse)
async def generate_exercise_endpoint(
    body: ExerciseRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> ExerciseResponse:
    """
    Generate one personalized practice (five MCQs or one productive task) from a PDF material.

    Pipeline:
      1. Validate material_id as UUID (400)
      2. Fetch material metadata from Supabase (404 / 502)
      3. Download & extract PDF text (422 / 502)
      4. Generate exercise via OpenAI JSON mode (422 / 502)
      5. Return structured JSON

    The OpenAI API key and Supabase service-role key are never returned.
    """
    # ── Step 1: UUID validation ───────────────────────────────────────────────
    try:
        uuid.UUID(body.material_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="material_id must be a valid UUID.")

    # ── Step 2: Fetch material from Supabase ──────────────────────────────────
    try:
        row = supabase_get_one(
            table="materials",
            filters={"id": body.material_id},
            columns=_MATERIAL_COLS,
        )
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    if row is None:
        raise HTTPException(status_code=404, detail=f"Material '{body.material_id}' not found.")

    # ── Step 2b: Authorization — must happen BEFORE PDF download/OpenAI ───────
    # 404 fires above so unauthorized users do not learn a material doesn't exist.
    # require_material_access raises 403 for unauthorized roles/enrollment.
    require_material_access(user=_user, material_row=row)

    # CEFR comes from the verified profile, never a browser-provided Student ID/level.
    try:
        profile = supabase_get_one('profiles', {'id': _user.user_id}, 'id,role,status,cefr_level')
        if not profile or profile.get('status') != 'Active':
            raise HTTPException(403, 'An active profile is required.')
        level = profile.get('cefr_level')
        if level not in LEVELS:
            if profile.get('role') == 'student':
                raise HTTPException(409, 'Your CEFR level must be assigned before practice.')
            level = body.level  # Existing authorized Teacher/Admin previews.
        recent_questions, recent_scores = load_recent_context(_user.user_id, body.material_id, body.skill)
    except (ValueError, RuntimeError):
        raise HTTPException(502, 'Could not load personalized practice context.')

    # ── Step 3: Download + extract PDF text ───────────────────────────────────
    try:
        object_path = extract_storage_path(row["file_url"], "materials")
        pdf_result = extract_from_private_storage("materials", object_path)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"PDF parse error: {exc}")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    if not pdf_result.text.strip():
        raise HTTPException(
            status_code=422,
            detail="PDF contains no extractable text. Cannot generate an exercise."
        )

    # ── Step 4: Generate exercise via OpenAI ──────────────────────────────────
    try:
        exercise = await generate_exercise(
            material_text=pdf_result.text,
            level=level,
            skill=body.skill,
            recent_questions=recent_questions,
            recent_scores=recent_scores,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Exercise generation error: {exc}")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    # ── Step 5: Persist practice_sessions + exercise_questions (server-side) ──
    # student_id comes ONLY from the verified Supabase JWT, never the request body.
    # The answer key is written here and never leaves the server.
    is_objective = body.skill in ("reading", "listening")
    if is_objective and (len(exercise.questions) != 5 or any(type(q.correct_index) is not int or not 0 <= q.correct_index < 4 or len(q.options) != 4 for q in exercise.questions)):
        raise HTTPException(502, 'Generated question set is invalid; please try again.')

    try:
        session_row = supabase_insert(
            "practice_sessions",
            {
                "student_id":            _user.user_id,
                "material_id":           body.material_id,
                "skill":                 body.skill,
                "cefr_level_at_session": level,
                "question_count":        5 if is_objective else None,
            },
        )
        session_id = session_row["id"]
    except (RuntimeError, KeyError):
        raise HTTPException(status_code=502, detail="Failed to create practice session.")

    try:
        if is_objective:
            supabase_insert_many('exercise_questions', [
                {'session_id': session_id, 'skill': body.skill, 'question_index': i,
                 'question_text': q.question, 'options': q.options, 'correct_index': q.correct_index,
                 'reading_passage': exercise.passage if body.skill == 'reading' else exercise.script}
                for i, q in enumerate(exercise.questions)
            ])
        else:
            supabase_insert('exercise_questions', {
                'session_id': session_id, 'skill': body.skill, 'question_index': 0,
                'question_text': exercise.question, 'options': None, 'correct_index': None,
                'reading_passage': None,
            })
    except RuntimeError:
        # Rollback: exercise_questions cascades from practice_sessions.
        try:
            supabase_delete("practice_sessions", {"id": session_id})
        except RuntimeError:
            pass
        raise HTTPException(status_code=502, detail="Failed to persist exercise question.")

    # ── Step 6: Return structured response (answer key excluded) ──────────────
    return ExerciseResponse(
        success=True,
        session_id=session_id,
        material_id=body.material_id,
        level=level,
        skill=body.skill,
        instruction="Listen to the audio and answer all five questions." if body.skill == "listening" else exercise.instruction,
        question="" if is_objective else exercise.question,
        options=None,
        passage=exercise.passage if body.skill == "reading" else None,
        script=None,
        questions=[SafeQuestion(question_index=i, question=q.question, options=q.options) for i, q in enumerate(exercise.questions)],
    )
