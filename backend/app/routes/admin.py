"""Trusted Admin recommendation review; conditional REST writes with compensation.

This is not a database transaction. A process crash between writes can require
manual reconciliation. Never report success unless both persisted rows agree.
"""
from threading import RLock
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.authorization import _get_profile
from app.services.supabase_service import supabase_get_one, supabase_update_one

router = APIRouter(prefix="/api/admin", tags=["admin"])
# Bounded, per-process serialization; cross-worker safety relies on row filters.
_locks = [RLock() for _ in range(64)]
_errors = (RuntimeError, ValueError, httpx.HTTPError)


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]


def require_admin(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    if _get_profile(user.user_id).get("role") != "admin":
        raise HTTPException(403, "Access denied: Admin role required.")
    return user


def _recommendation(rec_id: str):
    return supabase_get_one("level_recommendations", {"id": rec_id},
                            "id,student_id,current_level,recommended_level,status")


def _student(student_id: str):
    return supabase_get_one("profiles", {"id": student_id, "role": "student"}, "id,cefr_level")


def _result(rec_id: str, status: str, level: str | None):
    return {"success": True, "id": rec_id, "status": status, "cefr_level": level}


@router.post("/recommendations/{recommendation_id}/review")
def review_recommendation(recommendation_id: UUID, body: ReviewRequest,
                          user: AuthenticatedUser = Depends(require_admin)):
    rec_id = str(recommendation_id)
    try:
        initial = _recommendation(rec_id)
        if initial is None:
            raise HTTPException(404, "Recommendation not found.")
        student_id = str(initial["student_id"])
        with _locks[UUID(student_id).int % len(_locks)]:
            rec = _recommendation(rec_id)
            if rec is None:
                raise HTTPException(404, "Recommendation not found.")
            if rec["status"] != "Pending":
                raise HTTPException(409, "Recommendation already processed. Reload before continuing.")
            if str(rec["student_id"]) != student_id:
                raise HTTPException(409, "Recommendation changed. Reload before continuing.")
            pending_filters = {"id": rec_id, "status": "Pending", "student_id": student_id,
                               "current_level": rec["current_level"], "recommended_level": rec["recommended_level"]}
            student = _student(student_id)
            if student is None:
                raise HTTPException(409, "Student profile is unavailable.")
            old_level = student.get("cefr_level")
            if body.decision == "reject":
                updated = supabase_update_one("level_recommendations", pending_filters, {"status": "Rejected"})
                if not updated:
                    raise HTTPException(409, "Recommendation changed. Reload before continuing.")
                return _result(rec_id, "Rejected", old_level)

            target = rec["recommended_level"]
            if old_level is not None and old_level != rec["current_level"]:
                raise HTTPException(409, "Student level changed since submission. Request a new recommendation.")
            if not supabase_get_one("cefr_levels", {"code": target}, "code"):
                raise HTTPException(409, "Recommended CEFR level is unavailable.")
            # Claim Pending once. This also blocks duplicate requests in other workers.
            claimed = supabase_update_one("level_recommendations", pending_filters, {"status": "Approved"})
            if not claimed:
                raise HTTPException(409, "Recommendation changed. Reload before continuing.")
            try:
                supabase_update_one("profiles", {"id": student_id, "role": "student", "cefr_level": old_level}, {"cefr_level": target})
                # Confirm both persisted rows below, including ambiguous failures.
            except _errors:
                # A timed-out PATCH may have succeeded; resolve its persisted state.
                pass
            try:
                current = _student(student_id)
                current_rec = _recommendation(rec_id)
                if (current and current_rec and current.get("cefr_level") == target
                        and current_rec["status"] == "Approved" and str(current_rec["student_id"]) == student_id
                        and current_rec["recommended_level"] == target):
                    return _result(rec_id, "Approved", target)
                rolled_back = supabase_update_one("level_recommendations", {**pending_filters, "status": "Approved"}, {"status": "Pending"})
                if not rolled_back:
                    raise HTTPException(502, "Review incomplete. An administrator must reconcile the recommendation and student level before retrying.")
            except _errors:
                raise HTTPException(502, "Review incomplete. An administrator must reconcile the recommendation and student level before retrying.") from None
            raise HTTPException(409, "Student level update did not complete. Recommendation restored to Pending; reload before retrying.")
    except _errors:
        # Never echo database error bodies, configuration or credentials.
        raise HTTPException(502, "Could not confirm review. Reload persisted data before retrying.") from None
