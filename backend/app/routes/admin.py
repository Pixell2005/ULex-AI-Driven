"""Trusted Admin recommendation review: one caller-authenticated database transaction."""
from typing import Literal
from uuid import UUID

import httpx
import re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.authorization import _get_profile
from app.services.supabase_service import RPCError, supabase_user_rpc, supabase_get_one
from app.services.account_management import account_write, send_account_recovery
from app.services.registration_notifications import send_registration_rejection

router = APIRouter(prefix="/api/admin", tags=["admin"])


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["approve", "reject"]
    reason: str | None = Field(default=None, min_length=1, max_length=1000)

    @model_validator(mode="after")
    def require_rejection_reason(self):
        if self.decision == "reject" and self.reason is None:
            raise ValueError("Enter a reason for rejection.")
        return self


class RejectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=1, max_length=1000)


def require_admin(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    if _get_profile(user.user_id).get("role") != "admin":
        raise HTTPException(403, "Access denied: Admin role required.")
    return user


AccountRole = Literal['student', 'teacher']


class ProfileEdit(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(None, max_length=40, pattern=r'^[+0-9() .-]+$')
    nim: str | None = Field(None, min_length=1, max_length=50)

    @field_validator('phone', mode='before')
    @classmethod
    def empty_phone(cls, value):
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator('name')
    @classmethod
    def valid_name(cls, value):
        if not any(c.isalpha() for c in value) or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError('Enter a name containing letters.')
        return value

    @field_validator('phone')
    @classmethod
    def valid_phone(cls, value):
        if value is None:
            return None
        normalized = re.sub(r'[ ().-]', '', value)
        if not re.fullmatch(r'(?:08[1-9][0-9]{7,10}|0[2-79][0-9]{7,10}|\+628[1-9][0-9]{7,10}|\+62[2-79][0-9]{7,10})', normalized):
            raise ValueError('Enter a valid Indonesian phone number.')
        return normalized

    @field_validator('nim')
    @classmethod
    def valid_nim(cls, value):
        if value is not None and (not any(c.isalnum() for c in value) or any(ord(c) < 32 or ord(c) == 127 for c in value)):
            raise ValueError('Enter your official Student ID.')
        return value


class InitialLevel(BaseModel):
    model_config = ConfigDict(extra='forbid')
    level: Literal['A1', 'A2', 'B1', 'B2', 'C1', 'C2']


class AccountStatus(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['Active', 'Needs Attention']


def account_target(target_id: UUID, role: AccountRole) -> dict:
    try:
        row = supabase_get_one('profiles', {'id': str(target_id)}, 'id,name,email,role,status,nim,phone,cefr_level')
    except (RuntimeError, ValueError, httpx.HTTPError):
        raise HTTPException(502, 'Could not load account.') from None
    if not row:
        raise HTTPException(404, 'Account not found.')
    if row.get('role') != role:
        raise HTTPException(403, 'Account role does not match this action.')
    return row


def confirm_account(rows: list[dict], target_id: UUID) -> dict:
    if len(rows) != 1 or str(rows[0].get('id')) != str(target_id):
        raise HTTPException(409, 'Account changed or was not saved. Reload before retrying.')
    return {'success': True}


@router.patch('/accounts/{role}/{target_id}')
def edit_account(role: AccountRole, target_id: UUID, body: ProfileEdit, user=Depends(require_admin)):
    account_target(target_id, role)
    if role == 'teacher' and 'nim' in body.model_fields_set:
        raise HTTPException(422, 'NIM is only editable for Students.')
    if 'nim' in body.model_fields_set and body.nim is None:
        raise HTTPException(422, 'A Student identifier cannot be cleared.')
    payload = body.model_dump(exclude_unset=True)
    return confirm_account(account_write('PATCH', 'profiles', {'id': f'eq.{target_id}', 'role': f'eq.{role}'}, payload), target_id)


@router.post('/accounts/student/{target_id}/initial-level')
def set_initial_level(target_id: UUID, body: InitialLevel, user=Depends(require_admin)):
    row = account_target(target_id, 'student')
    if row.get('cefr_level') is not None:
        raise HTTPException(409, 'This Student already has a level. Use Recommendation review for level changes.')
    return confirm_account(account_write('PATCH', 'profiles',
        {'id': f'eq.{target_id}', 'role': 'eq.student', 'cefr_level': 'is.null'}, {'cefr_level': body.level}), target_id)


@router.post('/accounts/{role}/{target_id}/status')
def set_account_status(role: AccountRole, target_id: UUID, body: AccountStatus, user=Depends(require_admin)):
    row = account_target(target_id, role)
    return confirm_account(account_write('PATCH', 'profiles',
        {'id': f'eq.{target_id}', 'role': f'eq.{role}', 'status': f'eq.{row["status"]}'}, {'status': body.status}), target_id)


@router.post('/accounts/{role}/{target_id}/password-reset')
def account_password_reset(role: AccountRole, target_id: UUID, request: Request, user=Depends(require_admin)):
    row = account_target(target_id, role)
    # Use Auth's canonical email; never send recovery to a divergent profile address.
    from app.services.supabase_service import _headers, _validate_config
    from app.core.config import settings
    try:
        _validate_config()
        with httpx.Client(timeout=10) as client:
            response = client.get(f'{settings.SUPABASE_URL}/auth/v1/admin/users/{target_id}', headers=_headers())
        identity = response.json() if response.status_code == 200 else {}
        if isinstance(identity, dict):
            identity = identity.get('user', identity)
        if not isinstance(identity, dict):
            identity = {}
        email = identity.get('email')
        if str(identity.get('id')) != str(target_id) or not isinstance(email, str) or email.casefold() != row['email'].casefold():
            raise HTTPException(409, 'Account identity could not be confirmed. Contact system support.')
        send_account_recovery(email, request.headers.get('origin') or settings.CORS_ORIGINS[0])
    except (httpx.HTTPError, ValueError, IndexError):
        raise HTTPException(502, 'Could not request a password reset. Please try again later.') from None
    return {'success': True, 'message': 'Password reset requested. If eligible, the account holder will receive recovery instructions.'}


@router.put('/accounts/student/{target_id}/classes/{class_id}')
def add_account_class(target_id: UUID, class_id: UUID, user=Depends(require_admin)):
    student = account_target(target_id, 'student')
    if student.get('status') != 'Active':
        raise HTTPException(409, 'Only Active Students can receive new enrollments.')
    try:
        cls = supabase_get_one('classes', {'id': str(class_id)}, 'id,status')
    except (RuntimeError, ValueError, httpx.HTTPError):
        raise HTTPException(502, 'Could not load class.') from None
    if not cls:
        raise HTTPException(404, 'Class not found.')
    if cls.get('status') != 'Active':
        raise HTTPException(409, 'Only Active classes can receive new enrollments.')
    rows = account_write('POST', 'class_students', {}, {'student_id': str(target_id), 'class_id': str(class_id)})
    if len(rows) != 1 or rows[0].get('student_id') != str(target_id) or rows[0].get('class_id') != str(class_id):
        raise HTTPException(409, 'Enrollment was not confirmed. Reload before retrying.')
    return {'success': True}


@router.delete('/accounts/student/{target_id}/classes/{class_id}')
def remove_account_class(target_id: UUID, class_id: UUID, user=Depends(require_admin)):
    account_target(target_id, 'student')
    rows = account_write('DELETE', 'class_students', {'student_id': f'eq.{target_id}', 'class_id': f'eq.{class_id}'})
    if len(rows) != 1 or rows[0].get('student_id') != str(target_id) or rows[0].get('class_id') != str(class_id):
        raise HTTPException(409, 'Enrollment changed or was not removed. Reload before retrying.')
    return {'success': True}


@router.post("/recommendations/{recommendation_id}/review")
def review_recommendation(recommendation_id: UUID, body: ReviewRequest, request: Request,
                          user: AuthenticatedUser = Depends(require_admin)):
    try:
        payload = {
            "p_recommendation_id": str(recommendation_id), "p_decision": body.decision,
        }
        if body.decision == "reject":
            payload["p_reject_reason"] = body.reason
        return supabase_user_rpc("review_level_recommendation", payload, request.headers.get("Authorization", ""))
    except RPCError as exc:
        status = exc.status if exc.status in (401, 403, 404, 409) else 502
        raise HTTPException(status, "Review not confirmed. Reload persisted data before retrying.") from None
    except (RuntimeError, ValueError, httpx.HTTPError):
        # A timeout may occur after transaction commit; never retry blindly or compensate.
        raise HTTPException(502, "Review not confirmed. Reload persisted data before retrying.") from None


@router.post("/registrations/{registration_id}/reject")
def reject_registration(registration_id: UUID, body: RejectionRequest, request: Request,
                        user: AuthenticatedUser = Depends(require_admin)):
    target_id = str(registration_id)
    try:
        result = supabase_user_rpc("reject_registration", {
            "p_registration_id": target_id, "p_reject_reason": body.reason,
        }, request.headers.get("Authorization", ""))
        if result.get("id") != target_id or result.get("status") != "Rejected":
            raise RPCError(502)
    except RPCError as exc:
        if exc.status == 409:
            raise HTTPException(409, "Registration already changed or has an existing approval attempt. Reload before retrying.") from None
        status = exc.status if exc.status in (401, 403, 404) else 502
        raise HTTPException(status, "Registration rejection could not be confirmed. Reload before retrying.") from None
    except (RuntimeError, ValueError, httpx.HTTPError):
        raise HTTPException(502, "Registration rejection could not be confirmed. Reload before retrying.") from None
    return {**result, "email_status": send_registration_rejection(target_id)}


@router.post("/registrations/{registration_id}/rejection-email")
def retry_registration_rejection_email(registration_id: UUID, user: AuthenticatedUser = Depends(require_admin)):
    target_id = str(registration_id)
    return {"success": True, "id": target_id, "email_status": send_registration_rejection(target_id)}
