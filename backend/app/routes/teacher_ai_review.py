from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.auth import get_current_user
from app.services.supabase_service import RPCError, supabase_user_rpc
from app.services.teacher_ai_review import load_review_content

router = APIRouter(prefix="/api/teacher", tags=["teacher"], dependencies=[Depends(get_current_user)])

ReviewStatus = Literal["valid", "needs_revision"]


class ReviewSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: ReviewStatus
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_revision_reason(self):
        if self.status == "needs_revision" and not self.notes:
            raise ValueError("Enter notes explaining what needs revision.")
        return self


class TeacherReview(BaseModel):
    status: ReviewStatus
    notes: str | None
    reviewed_at: str


class ReviewSummary(BaseModel):
    session_id: UUID
    student_id: UUID
    material_id: UUID
    material_title: str
    class_name: str
    skill: Literal["reading", "listening", "writing", "speaking"]
    level: str | None
    created_at: str
    score: int
    review: TeacherReview | None


class ReviewList(BaseModel):
    items: list[ReviewSummary]
    has_more: bool


class ReviewQuestion(BaseModel):
    question_index: int
    question: str
    options: list[str]
    correct_index: int | None
    student_index: int | None


class ReviewDetail(ReviewSummary):
    student_name: str
    source_text: str | None
    prompt: str | None
    answer: str | None
    questions: list[ReviewQuestion]
    feedback: str | None
    strengths: list[str]
    improvements: list[str]
    score_breakdown: dict[str, int | float]


class ReviewSaved(BaseModel):
    review: TeacherReview


def _rpc(name: str, params: dict, request: Request, *, save: bool = False) -> dict:
    fallback = "Review not confirmed. Reload persisted data before retrying." if save else "Could not load AI practice review."
    try:
        return supabase_user_rpc(name, params, request.headers.get("Authorization", ""))
    except RPCError as exc:
        message = {
            401: "Invalid or expired access token.",
            403: "Active Teacher role required.",
            404: "Practice session not found.",
            409: "Review not confirmed. Reload persisted data before retrying.",
        }.get(exc.status)
        raise HTTPException(exc.status if message else 502, message or fallback) from None
    except (RuntimeError, ValueError, httpx.HTTPError):
        raise HTTPException(502, fallback) from None


@router.get("/students/{student_id}/ai-reviews", response_model=ReviewList)
def list_reviews(
    student_id: UUID,
    request: Request,
    response: Response,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    result = _rpc("list_teacher_ai_reviews", {"p_student_id": str(student_id), "p_offset": offset}, request)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/ai-reviews/{session_id}", response_model=ReviewDetail)
def get_review(session_id: UUID, request: Request, response: Response):
    context = _rpc("get_teacher_ai_review_context", {"p_session_id": str(session_id)}, request)
    if context.get("session_id") != str(session_id):
        raise HTTPException(502, "Could not load AI practice review.")
    try:
        content = load_review_content(context)
    except (RuntimeError, ValueError, httpx.HTTPError):
        raise HTTPException(502, "Could not load AI practice review.") from None
    response.headers["Cache-Control"] = "no-store"
    return {**context, **content}


@router.put("/ai-reviews/{session_id}", response_model=ReviewSaved)
def save_review(session_id: UUID, body: ReviewSubmission, request: Request, response: Response):
    result = _rpc("save_teacher_ai_review", {
        "p_session_id": str(session_id), "p_status": body.status, "p_notes": body.notes or None,
    }, request, save=True)
    response.headers["Cache-Control"] = "no-store"
    return result
