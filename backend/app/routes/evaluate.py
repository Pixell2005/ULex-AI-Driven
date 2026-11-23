"""
ULex Backend — Evaluation route.

POST /api/ai/evaluate

Evaluates a submitted exercise answer against the stored practice_sessions record.
Raw correct_index stays server-side. Correct answer text is released only in
the owner's post-evaluation review after persistence succeeds.
"""

import uuid
from contextlib import AsyncExitStack
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
import httpx
import json
from pydantic import BaseModel, Field, model_serializer

from app.services.supabase_service import supabase_get_one, supabase_update_one, supabase_select
from app.services.openai_service import evaluate_writing, evaluate_speaking, EvaluationResult
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.config import settings
from app.core.authorization import _get_profile, require_matching_session_owner, require_student_session_owner
from app.services.learning_review import objective_review, REVIEW_KEY, stored_review
from app.services import speaking_state as speaking
from app.services import evaluation_singleflight as singleflight
from app.services.speaking_source import load as load_speaking_source
from app.services.speaking_structured_feedback import SpeakingFeedbackRejected

from app.core import evaluation_diagnostics as diag

router = APIRouter(prefix="/api/ai", tags=["AI"])


# ── Request / Response schemas ─────────────────────────────────────────────────

class EvaluateRequest(BaseModel):
    session_id: str = Field(..., description="UUID of the practice_sessions row to evaluate")
    answer: Optional[str] = Field(None, min_length=1, max_length=10_000, description="Student's submitted answer text")
    # Optional submit-time metadata persisted onto the SAME practice_sessions row.
    duration_seconds: Optional[int]  = Field(None, ge=0, le=86_400)
    answers:          Optional[dict] = Field(None, description="Answer payload stored in practice_sessions.answers")
    transcription_receipt: Optional[str] = Field(None, max_length=36)


class EvaluateResponse(BaseModel):
    success:        bool
    session_id:     str
    skill:          str
    score:          int
    feedback:       str
    strengths:      Optional[list[str]]
    improvements:   Optional[list[str]]
    score_breakdown: Optional[dict]
    review: Optional[dict] = None
    speaking_context: Optional[dict] = None
    listening_context: Optional[dict] = None
    reading_context: Optional[dict] = None
    writing_corrections: Optional[dict] = None
    writing_corrections_notice: Optional[str] = None
    speaking_corrections: Optional[dict] = None
    speaking_corrections_notice: Optional[str] = None

    @model_serializer(mode='wrap')
    def public(self,handler):
        result=handler(self)
        if self.skill!='speaking' or self.speaking_context is None:result.pop('speaking_context',None)
        if self.skill!='listening' or self.listening_context is None:result.pop('listening_context',None)
        if self.skill!='reading' or self.reading_context is None:result.pop('reading_context',None)
        for key in ('writing_corrections', 'writing_corrections_notice'):
            if self.skill != 'writing' or result.get(key) is None:result.pop(key, None)
        for key in ('speaking_corrections','speaking_corrections_notice'):
            if self.skill != 'speaking' or result.get(key) is None:result.pop(key,None)
        return result


# ── Objective scoring helpers ──────────────────────────────────────────────────

def _score_objective(correct_count: int, total: int, *, skill: str, outcomes: list,
                     audio_available=False, transcript_available=False) -> EvaluationResult:
    from app.services.objective_feedback import feedback
    score = round(correct_count / total * 100)
    messages = feedback(skill, outcomes, audio_available=audio_available, transcript_available=transcript_available)
    return EvaluationResult(
        score=score, **messages,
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


def _writing_projection(row, session_id, owner_id, canonical=None):
    from app.services.writing_saved_review import project, RecordUnavailable
    try:
        return project(row, session_id=session_id, owner_id=owner_id, read=supabase_get_one, canonical=canonical)
    except RecordUnavailable:
        raise HTTPException(502, 'Could not confirm your saved Writing result.') from None


def _speaking_projection(row):
    from app.services.speaking_saved_review import project
    try:return project(row,read=supabase_get_one)
    except (ValueError,RuntimeError):raise HTTPException(502,'Could not confirm your saved Speaking result.') from None


def _reading_projection(row,questions):
    from app.services.reading_native import project
    try:return project(row,questions,supabase_get_one)
    except (ValueError,RuntimeError):raise HTTPException(502,'Could not confirm your saved Reading result.') from None


def _completed_response(row: dict, body: EvaluateRequest, user: AuthenticatedUser, questions=None, *, writing_context=None) -> EvaluateResponse:
    """Recover only the same durable submission; zero is a completed score."""
    require_matching_session_owner(user, row)
    if row.get('score') is None:
        raise HTTPException(409, 'Practice completion could not be confirmed. Please retry.')
    skill = row['skill']
    answers = row.get('answers') if isinstance(row.get('answers'), dict) else {}
    if skill in ('reading', 'listening'):
        from app.services.listening_native import AUDIO_KEY
        stored = {k: v for k, v in answers.items() if k != REVIEW_KEY and not (skill=='listening' and k==AUDIO_KEY)}
        matches = stored == body.answers and all(type(v) is int for v in stored.values())
        if skill=='listening':
            from app.services.listening_native import review as listening_review, bound, canonical
            saved_task=bound(row,questions or [])
            if saved_task is not None: canonical(row,saved_task,supabase_get_one)
            review,listening_context=listening_review(row,questions or [],stored)
        else:
            from app.services.reading_native import selections as reading_selections
            stored=reading_selections(answers)
            matches=stored==body.answers and all(type(v) is int for v in stored.values())
            review,reading_context=_reading_projection(row,questions or [])
    else:
        if skill == 'speaking':
            speaking.require_owner(user, row)
            body.answer = speaking.authoritative(row, body.transcription_receipt, body.answer)
        matches = isinstance(row.get('writing_text'), str) and row['writing_text'].strip() == (body.answer or '').strip()
        review = answers.get(REVIEW_KEY)
        review = stored_review(review) if skill != 'writing' else None
    if not matches:
        raise HTTPException(409, 'This practice is already completed with a different submission. Start a new practice to try again.')
    safe={}
    if skill=='writing':
        safe=_writing_projection(row, body.session_id, user.user_id, writing_context)
        review=safe['review']
    elif skill=='speaking':
        safe=_speaking_projection(row)
        review=safe['review']
    elif skill in ('reading', 'listening'):
        from app.services.objective_feedback import saved_projection
        safe=saved_projection(row, review, audio_available=skill=='listening' and listening_context is not None
                              and listening_context.get('audio_review_available') is True)
    return EvaluateResponse(success=True, session_id=body.session_id, skill=skill, score=row['score'],
        feedback=safe.get('feedback',row.get('feedback') or ''), strengths=safe.get('strengths',row.get('strengths')), improvements=safe.get('improvements',row.get('improvements')),
        score_breakdown=safe.get('score_breakdown',row.get('score_breakdown')), review=review,
        speaking_context=safe.get('speaking_context'),
        listening_context=listening_context if skill=='listening' else None,
        reading_context=reading_context if skill=='reading' else None,
        writing_corrections=safe.get('writing_corrections'),
        writing_corrections_notice=safe.get('writing_corrections_notice'),
        speaking_corrections=safe.get('speaking_corrections'),
        speaking_corrections_notice=safe.get('speaking_corrections_notice'))


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/evaluate", response_model=EvaluateResponse, dependencies=[Depends(reject_duplicate_keys)])
@diag.traced
async def evaluate_session(
    body: EvaluateRequest,
    request: Request,
    _user: AuthenticatedUser = Depends(get_current_user),
    retry_ticket: Annotated[str | None, Header(alias='X-Evaluation-Retry')] = None,
) -> EvaluateResponse:
    return await _evaluate_session(body, _user, retry_ticket=retry_ticket)


@router.get('/evaluation-status/{session_id}')
async def get_evaluation_status(session_id: str, response: Response, user: AuthenticatedUser = Depends(get_current_user)):
    session_id = speaking.uuid_text(session_id)
    try:
        identity = supabase_get_one('practice_sessions', {'id': session_id}, 'id,student_id')
    except (ValueError, RuntimeError, httpx.HTTPError):
        raise singleflight.unavailable() from None
    if identity is None:
        raise HTTPException(404, 'Practice session not found.')
    require_student_session_owner(user, identity)
    response.headers['Cache-Control'] = 'no-store'
    return await singleflight.status(session_id, user.user_id)


def _saved_productive_result(body, user, owner_scope, columns, *, claim=None, failure=None, writing_context=None):
    try:
        committed = supabase_get_one('practice_sessions', owner_scope, columns)
    except (RuntimeError, ValueError, httpx.HTTPError):
        raise singleflight.recovery_required() from None
    if not committed or committed.get('score') is None:
        raise failure or singleflight.recovery_required()
    try:
        require_student_session_owner(user, committed)
    except httpx.HTTPError:
        raise singleflight.recovery_required() from None
    if claim is not None:
        claim.committed = True
    if committed.get('skill') == 'speaking':
        diag.observe(stage='SUCCESS', persistence_succeeded=True)
    return _completed_response(committed, body, user, writing_context=writing_context)


async def _evaluate_session(body, _user, *, retry_ticket=None):
    async with AsyncExitStack() as stack:
        return await _evaluate_owned_session(body, _user, stack, retry_ticket=retry_ticket)


async def _evaluate_owned_session(body, _user, stack, *, retry_ticket=None, speaking_locked=False):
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
      - correct_index stays server-side; completed owner reviews may contain answer text.
      - Score is always server-computed; client-provided values are ignored.
      - Service-role key never appears in any response or log line.
    """

    # ── Step 1: UUID validation ───────────────────────────────────────────────
    try:
        uuid.UUID(body.session_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="session_id must be a valid UUID.")

    # ── Step 2: Fetch the practice_sessions row ───────────────────────────────
    # Read only identity until the actor is authorized to see saved answers.
    diag.observe(stage="SESSION_LOAD")
    SESSION_COLS = "id,student_id,material_id,skill,cefr_level_at_session,writing_text,question_count,score,feedback,strengths,improvements,score_breakdown,answers"
    try:
        identity = supabase_get_one(
            table="practice_sessions",
            filters={"id": body.session_id},
            columns="id,student_id",
        )
    except (ValueError, RuntimeError):
        raise HTTPException(502, "Could not retrieve practice session.") from None

    if identity is None:
        raise HTTPException(404, "Practice session not found.")

    diag.observe(stage='OWNER_VALIDATE', owner_match=str(identity.get('student_id')) == _user.user_id)
    require_student_session_owner(_user, identity)
    owner_scope = {"id": body.session_id, "student_id": _user.user_id}
    try:
        session_row = supabase_get_one(table="practice_sessions", filters=owner_scope, columns=SESSION_COLS)
    except (ValueError, RuntimeError):
        raise HTTPException(502, "Could not retrieve practice session.") from None
    if session_row is None:
        raise HTTPException(409, "Practice session changed or disappeared.")
    require_matching_session_owner(_user, session_row)
    if (settings.APP_ENV == 'staging-full' and not settings.STAGING_LIVE_AI_ENABLED
            and session_row.get('skill') in ('writing', 'speaking') and session_row.get('score') is None):
        raise HTTPException(503, {'code': 'staging_feature_disabled', 'message': 'AI provider actions are disabled in Full Staging.'})
    if session_row.get('skill') == 'speaking':
        from app.services.speaking_lifecycle import require_active
        require_active(session_row)
        if not speaking_locked and session_row.get('score') is None:
            async with speaking.session_lock(body.session_id, fail_fast=True):
                return await _evaluate_owned_session(body, _user, stack, retry_ticket=retry_ticket, speaking_locked=True)

    diag.observe(stage="SKILL_VALIDATE")
    skill = session_row.get("skill", "")
    level = session_row.get("cefr_level_at_session") or "B1"

    if skill not in ("reading", "listening", "writing", "speaking"):
        raise HTTPException(status_code=400, detail=f"Unsupported skill for evaluation: '{skill}'.")
    diag.observe(skill=skill, cefr=level)

    # Completed Writing uses the same authority/fallback policy as GET, even when
    # a question/action has disappeared. Different submitted text still conflicts.
    if skill == 'writing' and session_row.get('score') is not None:
        if not (body.answer or '').strip():
            raise HTTPException(400, 'Writing answer cannot be empty.')
        return _completed_response(session_row, body, _user)

    diag.observe(stage="TASK_LOAD")
    # Objective evaluation loads every indexed question, not only position zero.
    try:
        if skill in ('reading', 'listening'):
            question_rows = supabase_select('exercise_questions', {
                'session_id': f'eq.{body.session_id}',
                'select': 'question_index,question_text,correct_index,options,reading_passage,review_metadata',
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
        diag.observe(stage="STT_AUTHORITY_VALIDATE", transcript_present=bool(session_row.get("writing_text")), receipt_present=bool(body.transcription_receipt))
        transcript = speaking.authoritative(session_row, body.transcription_receipt, body.answer)
        body.answer = transcript
        diag.input_size(transcript)
        if not question_text:
            diag.observe(category="QUESTION_MISSING")
            raise HTTPException(
                status_code=422,
                detail="No speaking prompt found for this session. Cannot evaluate without context.",
            )
        if session_row.get('score') is not None:
            return _completed_response(session_row, body, _user)
        try:
            diag.observe(stage="SOURCE_SNAPSHOT_LOAD", cefr=level)
            try:
                source = load_speaking_source(session_row, question_text, level)
            except ValueError:
                diag.observe(category="SOURCE_SNAPSHOT_INVALID")
                raise
            diag.observe(stage="EVALUATION_INPUT_VALIDATE", context_present=bool(source and source.get("student_visible_context")))
            claim = await stack.enter_async_context(singleflight.acquire(
                session_row, _user.user_id, transcript, question_text,
                receipt=body.transcription_receipt, retry_ticket=retry_ticket,
            ))
            if claim is None:
                return _saved_productive_result(body, _user, owner_scope, SESSION_COLS)
            evaluation = await evaluate_speaking(
                question=question_text,
                transcript=transcript,
                level=level,
                source=source,
            )
        except SpeakingFeedbackRejected:
            from app.core.safe_errors import EVALUATION_COORDINATION_MESSAGES
            code = 'speaking_feedback_retryable'
            raise HTTPException(422, {'code': code, 'message': EVALUATION_COORDINATION_MESSAGES[code]}) from None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"Evaluation parse error: {exc}")
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    elif skill in ('reading', 'listening'):
        if skill=='listening':
            from app.services.listening_native import bound, require_audio, canonical
            try:
                listening_task=bound(session_row,question_rows)
                if listening_task is not None:
                    canonical(session_row,listening_task,supabase_get_one)
                    require_audio(session_row,listening_task)
            except ValueError: raise HTTPException(422,'Listening task or prepared audio could not be confirmed.') from None
        if skill=='reading':
            from app.services.reading_native import load as load_reading
            try: reading_task=load_reading(session_row,question_rows,supabase_get_one)
            except ValueError: raise HTTPException(422,'Reading task binding could not be confirmed.') from None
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
        body.answers = selections  # Persist only the validated complete answer map.
        if session_row.get('score') is not None:
            return _completed_response(session_row, body, _user, question_rows)
        task = reading_task if skill == 'reading' else listening_task
        outcomes = [{'correct': selections[str(i)] == q['correct_index'],
                     'type': task['questions'][i]['type'] if task is not None else None}
                    for i, q in enumerate(question_rows)]
        evaluation = _score_objective(correct_count, total, skill=skill, outcomes=outcomes,
            audio_available=skill == 'listening' and task is not None,
            transcript_available=skill == 'listening' and (task is not None or
                isinstance(question_rows[0].get('reading_passage'), str) and bool(question_rows[0]['reading_passage'].strip())))

    else:
        # Writing — OpenAI subjective evaluation
        diag.observe(stage="EVALUATION_INPUT_VALIDATE", production_only=True)
        diag.input_size(body.answer)
        if not (body.answer or '').strip():
            raise HTTPException(status_code=400, detail="Writing answer cannot be empty.")

        from app.services.writing_policy import POLICY, word_count
        if word_count(body.answer) < POLICY['minimum_submit']:
            diag.observe(category="WRITING_ANSWER_TOO_SHORT", production_only=True)
            raise HTTPException(422, f'Writing answer must contain at least {POLICY["minimum_submit"]} words.')

        try:
            diag.observe(stage="SOURCE_SNAPSHOT_LOAD", production_only=True)
            from app.services.writing_task import load as load_writing_task
            envelope=load_writing_task(session_row,question_text,level)
            claim = await stack.enter_async_context(singleflight.acquire(
                session_row, _user.user_id, body.answer, question_text, retry_ticket=retry_ticket,
            ))
            if claim is None:
                return _saved_productive_result(body, _user, owner_scope, SESSION_COLS)
            if envelope is not None:
                from app.services.writing_ai_first import evaluate as evaluate_ai_first
                evaluation=await evaluate_ai_first(question_text,body.answer,level,envelope)
            else:
                evaluation = await evaluate_writing(
                    question=question_text,
                    student_answer=body.answer,
                    level=level,
                )
        except ValueError as exc:
            from app.services.writing_v3 import AssessmentUncertain, FAILURE
            if isinstance(exc,AssessmentUncertain):
                raise HTTPException(status_code=422,detail=FAILURE)
            raise HTTPException(status_code=422, detail=f"Evaluation parse error: {exc}")
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    review = (objective_review(question_rows, body.answers, skill)
              if skill in ('reading', 'listening') else evaluation.review)

    # ── Step 6: UPDATE practice_sessions ─────────────────────────────────────
    if skill in ("writing", "speaking"):
        diag.observe(stage="PERSISTENCE", persistence_reached=True, production_only=skill == "writing")
    update_payload: dict = {
        "score":          evaluation.score,
        "feedback":       evaluation.feedback,
        "strengths":      evaluation.strengths or None,
        "improvements":   evaluation.improvements or None,
        "score_breakdown": evaluation.score_breakdown or None,
    }

    # For writing/speaking, also store the submitted text if not already saved
    if skill in ("writing", "speaking"):
        update_payload["writing_text"] = (body.answer or '').strip()

    # Submit-time metadata (previously written by the client at insert time)
    if body.duration_seconds is not None and skill != 'speaking':
        update_payload["duration_seconds"] = body.duration_seconds
    if body.answers is not None or review is not None:
        # Reserved metadata stores productive feedback only, never objective keys.
        saved_answers = (dict(session_row['answers']) if skill == 'speaking' else
                         {k: v for k, v in (body.answers or {}).items() if k != REVIEW_KEY})
        if skill == 'speaking':
            from app.services.speaking_structured_feedback import KEY as SPEAKING_CORRECTIONS_KEY, bind as bind_speaking_corrections
            saved_answers.pop(SPEAKING_CORRECTIONS_KEY,None)  # Do not trust client/pre-existing unbound metadata.
            metadata=getattr(evaluation,'speaking_corrections',None)
            if metadata is not None:
                saved_answers[SPEAKING_CORRECTIONS_KEY]=bind_speaking_corrections(metadata,review,
                    {**session_row,'strengths':evaluation.strengths},source)
                update_payload['writing_text']=session_row['writing_text']  # Preserve the receipted transcript exactly.
        if skill == 'writing':
            from app.services.writing_structured_feedback import KEY as CORRECTIONS_KEY, bind as bind_corrections
            saved_answers.pop(CORRECTIONS_KEY, None)  # Never accept client-authored correction metadata.
            metadata = getattr(evaluation, 'writing_corrections', None)
            if metadata is not None:
                saved_answers[CORRECTIONS_KEY] = bind_corrections(metadata, review, session_row)
        if skill in ('writing', 'speaking') and review is not None:
            saved_answers[REVIEW_KEY] = review
            if skill=='speaking':
                from app.services.speaking_saved_review import bind, BINDING_KEY
                binding=bind(review,session_row,source)
                if binding is not None:saved_answers[BINDING_KEY]=binding
        if skill=='listening':
            from app.services.listening_native import AUDIO_KEY
            if isinstance(session_row.get('answers'),dict) and AUDIO_KEY in session_row['answers']:
                saved_answers[AUDIO_KEY]=session_row['answers'][AUDIO_KEY]
        if skill=='reading' and reading_task is not None:
            from app.services.reading_native import binding as reading_binding, BINDING_KEY as READING_BINDING
            saved_answers[READING_BINDING]=reading_binding(session_row,reading_task,question_rows,body.answers,evaluation.score)
        update_payload["answers"] = saved_answers

    if skill in ('writing', 'speaking'):
        if skill == 'writing' and isinstance(review, dict) and review.get('version') in (3, 4, 5):
            from app.core.writing_evaluation_diagnostics import feedback_persistence
            feedback_persistence()
        failure = None
        try:
            await claim.complete(update_payload)
        except HTTPException as error:
            if error.status_code == 403:
                raise
            failure = error
        # A transport timeout can follow an atomic commit. Read the durable row
        # before reporting uncertainty. This path never repeats the evaluator.
        canonical = dict(session_id=body.session_id, owner_id=_user.user_id,
                         material_id=str(session_row.get('material_id')), level=level,
                         question=question_text, envelope=envelope) if skill == 'writing' and failure is None else None
        return _saved_productive_result(body, _user, owner_scope, SESSION_COLS, claim=claim,
                                        failure=failure, writing_context=canonical)

    try:
        persisted = supabase_update_one(
            table="practice_sessions",
            filters={**owner_scope, "score": None},
            data=update_payload,
        )
        if (not persisted or str(persisted.get("id")) != body.session_id
                or ("student_id" in persisted and str(persisted["student_id"]) != _user.user_id)):
            # A competing completion may have won; recover only matching input.
            winner = supabase_get_one('practice_sessions', owner_scope, SESSION_COLS)
            if winner and str(winner.get('student_id')) == _user.user_id:
                return _completed_response(winner, body, _user, question_rows if skill in ('reading', 'listening') else None)
            raise HTTPException(409, "Practice session changed or disappeared; evaluation was not saved.")
    except (RuntimeError, ValueError):
        # PATCH can commit before its acknowledgement is lost. No second AI call.
        try:
            winner = supabase_get_one('practice_sessions', owner_scope, SESSION_COLS)
        except (RuntimeError, ValueError):
            winner = None
        if winner and str(winner.get('student_id')) == _user.user_id and winner.get('score') is not None:
            return _completed_response(winner, body, _user, question_rows if skill in ('reading', 'listening') else None)
        raise HTTPException(502, 'Could not confirm your saved result. Retry the same submission.')

    if skill=='reading' and reading_task is not None:
        committed=supabase_get_one('practice_sessions',owner_scope,SESSION_COLS)
        if not committed or str(committed.get('student_id'))!=_user.user_id:
            raise HTTPException(409,'Reading result could not be confirmed.')
        return _completed_response(committed,body,_user,question_rows)

    if skill=='listening':
        committed=supabase_get_one('practice_sessions',owner_scope,SESSION_COLS)
        if not committed or str(committed.get('student_id'))!=_user.user_id:
            raise HTTPException(409,'Listening result could not be confirmed.')
        return _completed_response(committed,body,_user,question_rows)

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
        review=review,
    )


@router.get('/review/{session_id}')
async def get_session_review(session_id: str, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Student-owned completed review; raw question keys never leave the backend."""
    try:
        uuid.UUID(session_id)
    except ValueError:
        raise HTTPException(400, 'session_id must be a valid UUID.')
    profile = _get_profile(user.user_id)
    if profile.get('role') != 'student':
        raise HTTPException(403, 'Detailed review is available to the Student owner only.')
    try:
        row = supabase_get_one('practice_sessions', {'id': session_id},
            'id,student_id,skill,score,feedback,strengths,improvements,score_breakdown,answers,writing_text,cefr_level_at_session,material_id,created_at,duration_seconds')
        if not row:
            raise HTTPException(404, 'Practice session not found.')
        if str(row.get('student_id')) != user.user_id:
            raise HTTPException(403, 'This practice session does not belong to you.')
        if row.get('score') is None:
            raise HTTPException(409, 'Review is unavailable until evaluation is completed.')
        answers = row.get('answers') if isinstance(row.get('answers'), dict) else {}
        if row['skill'] in ('reading', 'listening'):
            questions = supabase_select('exercise_questions', {'session_id': f'eq.{session_id}',
                'select': 'question_index,question_text,options,correct_index,reading_passage,review_metadata', 'order': 'question_index.asc'})
            if row['skill']=='listening':
                from app.services.listening_native import review as listening_review, AUDIO_KEY, bound, canonical
                saved_task=bound(row,questions)
                if saved_task is not None: canonical(row,saved_task,supabase_get_one)
                review,listening_context=listening_review(row,questions,{k:v for k,v in answers.items() if k not in (REVIEW_KEY,AUDIO_KEY)})
            else:
                review,reading_context=_reading_projection(row,questions)
        else:
            review = answers.get(REVIEW_KEY)
            review = stored_review(review) if row['skill'] != 'writing' else None
        result = {k: row.get(k) for k in ('skill', 'score', 'feedback', 'strengths', 'improvements', 'score_breakdown')}
        result['feedback'] = row.get('feedback') or ''  # Historical NULL feedback keeps its score.
        if row['skill'] in ('reading', 'listening'):
            from app.services.objective_feedback import saved_projection
            result.update(saved_projection(row, review,
                audio_available=row['skill']=='listening' and listening_context is not None
                and listening_context.get('audio_review_available') is True))
        if row['skill']=='listening' and listening_context is not None: result['listening_context']=listening_context
        if row['skill']=='reading' and reading_context is not None: result['reading_context']=reading_context
        if row['skill']=='writing':
            projected = _writing_projection(row, session_id, user.user_id)
            review = projected.pop('review')
            result.update(projected)
        if row['skill'] == 'speaking':
            projected=_speaking_projection(row)
            review=projected.pop('review')
            result.update(projected)
        return result | {'success': True, 'session_id': session_id, 'review': review}
    except (RuntimeError, ValueError):
        raise HTTPException(502, 'Could not load completed review.')


from app.routes.speaking_pending import router as pending_speaking_router
router.include_router(pending_speaking_router)
