"""Trusted Admin recommendation review: one caller-authenticated database transaction."""
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.authorization import _get_profile
from app.services.supabase_service import RPCError, supabase_user_rpc

router = APIRouter(prefix="/api/admin", tags=["admin"])


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]


def require_admin(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    if _get_profile(user.user_id).get("role") != "admin":
        raise HTTPException(403, "Access denied: Admin role required.")
    return user


@router.post("/recommendations/{recommendation_id}/review")
def review_recommendation(recommendation_id: UUID, body: ReviewRequest, request: Request,
                          user: AuthenticatedUser = Depends(require_admin)):
    try:
        return supabase_user_rpc("review_level_recommendation", {
            "p_recommendation_id": str(recommendation_id), "p_decision": body.decision,
        }, request.headers.get("Authorization", ""))
    except RPCError as exc:
        status = exc.status if exc.status in (401, 403, 404, 409) else 502
        raise HTTPException(status, "Review not confirmed. Reload persisted data before retrying.") from None
    except (RuntimeError, ValueError, httpx.HTTPError):
        # A timeout may occur after transaction commit; never retry blindly or compensate.
        raise HTTPException(502, "Review not confirmed. Reload persisted data before retrying.") from None
