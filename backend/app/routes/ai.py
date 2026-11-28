"""
ULex Backend — AI routes.

POST /api/ai/test      — OpenAI connectivity test (dev only).
POST /api/ai/exercise  — Generate one structured practice exercise from a PDF material.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_serializer, model_validator

from app.core.config import settings
from app.core import generation_diagnostics as diagnostics
from app.core.generation_failures import GenerationRejected
from app.services.generation_repair import deadline_for_recovery
from app.services.source_windows import select_source
from app.services.openai_service import generate_test_question, generate_exercise
from app.services.supabase_service import supabase_get_one, extract_storage_path
from app.services.pdf_service import extract_from_private_storage
from app.services.exercise_design import load_recent_context, LEVELS
from app.routes.admin import require_admin
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import MATERIAL_ACCESS_COLUMNS, require_material_access, require_open_material
from app.services.generation_persistence import generation_rpc
from app.services.speaking_source import encode as encode_speaking_source, public_response
from app.services.reading_variety import select_for_action, load_recent_passages
from app.services import speaking_lifecycle as lifecycle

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
    action_id: uuid.UUID = Field(..., description='Stable opaque ID for one Start Practice action; reuse on retry.')
    material_id: str = Field(..., examples=["74b8069b-7f05-42d1-9969-c9ec0e13ccf0"])
    level: str       = Field(..., pattern=r"^(A1|A2|B1|B2|C1|C2)$", examples=["B1"])
    skill: str       = Field(..., pattern=r"^(reading|writing|listening|speaking)$", examples=["reading"])


class SafeQuestion(BaseModel):
    question_index: int
    question: str
    options: list[str]


class SpeakingContext(BaseModel):
    text: str = Field(min_length=1,max_length=1200)
    kind: Optional[str] = Field(None,pattern='^MODEL_PARAPHRASE$')

    @model_serializer(mode='wrap')
    def public(self,handler):
        result=handler(self)
        if self.kind is None:result.pop('kind',None)
        return result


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
    speaking_context: Optional[SpeakingContext] = None
    writing_task: Optional[dict] = None
    reading_task: Optional[dict] = None

    @model_validator(mode='before')
    @classmethod
    def writing_public(cls,value):
        if isinstance(value,dict) and value.get('skill')=='writing':
            from app.services.writing_task import public_response as writing_public_response
            return writing_public_response(value)
        if isinstance(value,dict) and value.get('skill')=='reading':
            from app.services.reading_native import public_response as reading_public_response
            return reading_public_response(value)
        return value

    @model_serializer(mode='wrap')
    def serialize(self,handler):
        result=handler(self)
        if self.skill!='speaking' or self.speaking_context is None:result.pop('speaking_context',None)
        if self.skill!='writing' or self.writing_task is None:result.pop('writing_task',None)
        if self.skill!='reading' or self.reading_task is None:result.pop('reading_task',None)
        return result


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
      3. Recover authorized action if already committed; otherwise private PDF extraction
      4. Generate a hard-valid exercise with bounded history preferences
      5. Atomically persist session/questions/action via migration 006 RPC
      6. Return the durable safe response, excluding keys/listening transcript

    The OpenAI API key and Supabase service-role key are never returned.
    """
    repair_deadline = deadline_for_recovery()
    if body.skill == 'speaking':
        from app.services import speaking_state
        body = body.model_copy(update={'material_id': speaking_state.uuid_text(body.material_id)})

    # ── Step 1: UUID validation ───────────────────────────────────────────────
    diagnostics.note(action_id=body.action_id, material_id=body.material_id, skill=body.skill, cefr=body.level)
    diagnostics.stage('MATERIAL_VALIDATION')
    try:
        uuid.UUID(body.material_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="material_id must be a valid UUID.")

    # ── Step 2: Fetch material from Supabase ──────────────────────────────────
    diagnostics.stage('MATERIAL_LOAD')
    try:
        row = supabase_get_one(
            table="materials",
            filters={"id": body.material_id},
            columns=MATERIAL_ACCESS_COLUMNS,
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
    diagnostics.stage('AUTHORIZATION')
    require_material_access(user=_user, material_row=row)
    require_open_material(row)

    # CEFR comes from the verified profile, never a browser-provided Student ID/level.
    diagnostics.stage('PROFILE_VALIDATION')
    try:
        profile = supabase_get_one('profiles', {'id': _user.user_id}, 'id,role,status,cefr_level')
        if not profile or profile.get('status') != 'Active':
            raise HTTPException(403, 'An active profile is required.')
        if settings.APP_ENV == 'staging-full' and profile.get('role') != 'student':
            raise HTTPException(403, 'Full Staging practice requires an active Student profile.')
        level = profile.get('cefr_level')
        if level not in LEVELS:
            if profile.get('role') == 'student':
                raise HTTPException(409, 'Your CEFR level must be assigned before practice.')
            level = body.level  # Existing authorized Teacher/Admin previews.
    except (ValueError, RuntimeError):
        raise HTTPException(502, 'Could not load personalized practice context.')

    if body.skill == 'listening' and settings.LISTENING_NEW_GENERATION_DISABLED:
        # A Singleflight claim can write even on recovery. Leave saved sessions
        # to their existing endpoints while this Generation endpoint is closed.
        raise HTTPException(503, {'code': 'generation_unavailable',
                                  'message': 'Exercise generation is temporarily unavailable. Please retry.'})

    return await _generate_with_coordination(body, _user, profile, row, level, repair_deadline=repair_deadline)


async def _generate_with_coordination(body, _user, profile, row, level, *, repair_deadline=None):
    from app.services.generation_singleflight import guard, unavailable

    if not settings.GENERATION_SINGLE_FLIGHT_ENABLED:
        raise unavailable()
    context = {'p_action': str(body.action_id), 'p_owner': _user.user_id,
               'p_material': body.material_id, 'p_skill': body.skill, 'p_level': level}
    async with guard(context,row) as claim:
        if claim.response is not None:
            try:
                diagnostics.note(cefr=level,recovery_checked=True)
                diagnostics.stage('ACTION_RECOVERY')
                if body.skill=='speaking' and profile.get('role')=='student':
                    lifecycle.require_recoverable(_user.user_id,body.material_id,claim.response)
                diagnostics.note(durable_action_found=True)
                return ExerciseResponse(**public_response(claim.response))
            except (ValueError,RuntimeError):
                raise HTTPException(502, {'code':'practice_unavailable','message':'Could not prepare your practice. Retry this practice action.'}) from None
        return await _generate_authorized(body,_user,profile,row,level,context,claim,repair_deadline=repair_deadline)


async def _generate_authorized(body,_user,profile,row,level,context,claim, *, repair_deadline=None):
    try:
        diagnostics.note(cefr=level, recovery_checked=True)
        diagnostics.stage('ACTION_RECOVERY')
        existing = generation_rpc('recover_generated_practice', context)
        if existing is not None:
            if body.skill=='speaking' and profile.get('role')=='student':
                lifecycle.require_recoverable(_user.user_id,body.material_id,existing)
            diagnostics.note(durable_action_found=True)
            return ExerciseResponse(**public_response(existing))
        diagnostics.stage('HISTORY_LOAD')
        recent_questions, recent_scores = load_recent_context(_user.user_id, body.material_id, body.skill, level=level)
        diagnostics.note(history_questions=len(recent_questions), history_scores=len(recent_scores))
    except (ValueError, RuntimeError):
        raise HTTPException(502, {'code': 'practice_unavailable', 'message': 'Could not prepare your practice. Retry this practice action.'})

    # ── Step 3: Download + extract PDF text ───────────────────────────────────
    try:
        diagnostics.stage('MATERIAL_LOCATOR')
        object_path = extract_storage_path(row["file_url"], "materials")
        # All active exercise skills use private native PDF bytes.
        if body.skill == 'listening':
            from app.services.listening_native import fetch as fetch_listening_pdf
            pdf_bytes = fetch_listening_pdf(object_path)
        elif body.skill == 'reading':
            from app.services.reading_native import fetch as fetch_reading_pdf
            pdf_bytes = fetch_reading_pdf(object_path)
        else:
            from app.services.writing_pdf import fetch as fetch_writing_pdf
            pdf_bytes = fetch_writing_pdf(object_path)
    except ValueError:
        raise HTTPException(422, {'code': 'material_unreadable', 'message': 'This material could not be read. Please ask your teacher to check it.'})
    except RuntimeError:
        raise HTTPException(502, {'code': 'material_unavailable', 'message': 'Could not load this material. Please retry.'})

    # Generate only from the authorized canonical native PDF. No local-text fallback.
    try:
        await claim.start_provider()
        diagnostics.stage('PROVIDER_SETUP')
        if body.skill == 'writing':
            from app.services.writing_pdf import generate as generate_writing_pdf
            exercise = await generate_writing_pdf(pdf_bytes, level,
                {'owner_id':_user.user_id,'material_id':str(body.material_id),'action_id':str(body.action_id)},
                recent_questions, recent_scores)
        elif body.skill == 'speaking':
            from app.services.speaking_pdf import generate as generate_speaking_pdf
            exercise = await generate_speaking_pdf(pdf_bytes, level,
                {'owner_id':_user.user_id,'material_id':str(body.material_id),'action_id':str(body.action_id)},
                recent_questions, recent_scores)
        elif body.skill == 'listening':
            from app.services.listening_generation_v3 import generate as generate_listening_pdf
            exercise = await generate_listening_pdf(pdf_bytes, level,
                {'owner':_user.user_id,'material':str(body.material_id),'action':str(body.action_id)},
                recent_questions, recent_scores, provider_reserved=True, repair_deadline=repair_deadline)
        else:
            from app.services.reading_native import generate as generate_reading_pdf
            exercise = await generate_reading_pdf(pdf_bytes, level,
                {'owner':_user.user_id,'classroom':str(row['class_id']),'chapter':str(row['chapter_id']),
                 'material':str(body.material_id),'action':str(body.action_id)}, recent_questions, recent_scores, repair_deadline=repair_deadline)
    except GenerationRejected as exc:
        raise HTTPException(422, {'code': 'generation_invalid', 'message': str(exc), 'reason_code': exc.reason_code}) from None
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        raise HTTPException(422, {'code': 'generation_invalid', 'message': 'Could not prepare a valid exercise from this material. Start a new practice or ask your teacher to check the material.'})
    except RuntimeError:
        raise HTTPException(502, {'code': 'generation_unavailable', 'message': 'Exercise generation is temporarily unavailable. Please retry.'})

    # ── Step 5: Persist practice_sessions + exercise_questions (server-side) ──
    diagnostics.stage('FINAL_SET_VALIDATION')
    # student_id comes ONLY from the verified Supabase JWT, never the request body.
    # The answer key is written here and never leaves the server.
    is_objective = body.skill in ("reading", "listening")
    if is_objective and (len(exercise.questions) != 5 or any(type(q.correct_index) is not int or not 0 <= q.correct_index < 4 or len(q.options) != 4 for q in exercise.questions)):
        raise HTTPException(502, 'Generated question set is invalid; please try again.')

    questions = ([{'question': q.question, 'options': q.options, 'correct_index': q.correct_index} for q in exercise.questions]
                 if is_objective else [{'question': exercise.question}])
    if body.skill == 'reading':
        from app.services.semantic_review_contract import for_write, ReviewContractError
        try:
            for question, record in zip(exercise.questions, questions):
                record['review_metadata'] = for_write(question.review_metadata, exercise.passage, question.correct_index)
        except (ReviewContractError, TypeError, AttributeError):
            raise HTTPException(502, 'Generated review is unavailable; no practice was saved.')
    try:
        diagnostics.stage('PERSISTENCE')
        diagnostics.note(persistence_reached=True)
        if body.skill == 'reading':
            from app.core.reading_generation_diagnostics import observe as observe_reading
            observe_reading('persistence')
        elif body.skill == 'listening':
            from app.core.listening_generation_diagnostics import observe as observe_listening
            observe_listening('persistence')
        instruction = encode_speaking_source(exercise.speaking_provenance) if body.skill == 'speaking' else exercise.instruction
        if body.skill == 'writing':
            from app.services.writing_task import encode as encode_writing_task
            instruction=encode_writing_task(exercise.writing_envelope)
        packet={**context, 'p_instruction': instruction,'p_questions': questions,
            'p_passage': exercise.passage if body.skill == 'reading' else exercise.script}
        saved = await claim.persist(packet)
        if saved is None:
            raise RuntimeError('Unconfirmed practice')
        diagnostics.note(persistence_succeeded=True)
        return ExerciseResponse(**public_response(saved))
    except (ValueError, RuntimeError):
        # An ambiguous acknowledgement can be recovered with this action ID.
        # Never fall back to separate REST inserts or create an orphan.
        raise HTTPException(502, {'code': 'practice_unconfirmed', 'message': 'Could not confirm your saved practice. Retry this same practice action.'})
