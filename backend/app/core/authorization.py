"""
ULex Backend — Authorization helpers (Phase 15C).

Builds on top of get_current_user (Phase 15A/15B).

Responsibilities:
  - Fetch the user's profile (role, status) from public.profiles.
  - Check material access by role:
      admin   → always allowed
      teacher → material.class_id in teacher's current classes
      student → material.class_id in student's enrolled classes (class_students)
  - Check practice_session ownership:
      practice_sessions.student_id must equal current user.

Security invariants:
  - user_id always comes from get_current_user (Supabase-verified), never from request body.
  - 403 is returned for authorization failures; no information about the resource is leaked.
  - Service-role key and OpenAI key are never returned in any response.
  - Authorization failures are raised BEFORE any expensive work (PDF download, OpenAI calls).
"""

import uuid
from fastapi import Depends, HTTPException, status

from app.services.supabase_service import supabase_get_one
from app.core.auth import AuthenticatedUser, get_current_user

MATERIAL_ACCESS_COLUMNS = "*,classes(status),class_chapters!materials_class_chapter_fk(archived_at)"


# ── Profile helpers ───────────────────────────────────────────────────────────

def _get_profile(user_id: str) -> dict:
    """
    Fetch public.profiles row for the given user_id.
    Raises HTTP 403 if the profile is missing or the account is not Active.
    Raises HTTP 502 on Supabase error.
    """
    try:
        profile = supabase_get_one(
            table="profiles",
            filters={"id": user_id},
            columns="id,role,status",
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not retrieve user profile: {exc}",
        )

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: user profile not found.",
        )

    if profile.get("status") != "Active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: account is not active.",
        )

    return profile


# ── Material authorization ────────────────────────────────────────────────────

def _check_student_material_access(user_id: str, class_id: str) -> None:
    """
    Confirm the student is enrolled in the material's class via class_students.
    Raises HTTP 403 if not enrolled.
    """
    try:
        enrollment = supabase_get_one(
            table="class_students",
            filters={"class_id": class_id, "student_id": user_id},
            columns="class_id",
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not verify class enrollment: {exc}",
        )

    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you are not enrolled in the class for this material.",
        )


def _check_teacher_material_access(user_id: str, material_row: dict) -> None:
    """
    Teacher is allowed while assigned to the material's class.
    Raises HTTP 403 otherwise.
    """
    class_id = str(material_row.get("class_id", ""))
    try:
        cls = supabase_get_one(
            table="classes",
            filters={"id": class_id},
            columns="teacher_id",
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not verify class ownership: {exc}",
        )

    if cls is None or str(cls.get("teacher_id", "")) != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you do not have permission to access this material.",
        )


def require_material_access(
    user: AuthenticatedUser,
    material_row: dict,
    allow_pending: bool = False,
) -> str:
    """
    Top-level material access gate.

    Returns the authorized caller's role. Call before PDF download or OpenAI.

    Args:
        user:         The verified AuthenticatedUser from get_current_user.
        material_row: The full row dict from public.materials (must include class_id).

    Raises:
        HTTP 403 — insufficient permission.
        HTTP 502 — Supabase unreachable.
    """
    profile = _get_profile(user.user_id)
    role = profile.get("role", "")
    if role == "admin":
        pass
    elif role == "teacher":
        _check_teacher_material_access(user.user_id, material_row)
    elif role == "student":
        _check_student_material_access(user.user_id, str(material_row.get("class_id", "")))
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Access denied: unrecognised user role.")
    # Authorize first: unauthorized callers must not learn cleanup state.
    if material_row.get("deletion_state", "active") != "active" and not allow_pending:
        raise HTTPException(409, "This material is pending cleanup and is unavailable for practice.")
    return role


def require_open_material(material_row: dict) -> None:
    """Require availability for new practice after checking caller access."""
    if material_row.get("archived_at") is not None:
        raise HTTPException(409, "This material is archived. Choose another material.")
    if (material_row.get("classes") or {}).get("status") == "Archived":
        raise HTTPException(409, "This class is archived. Choose another material.")
    if (material_row.get("class_chapters") or {}).get("archived_at") is not None:
        raise HTTPException(409, "This chapter is archived. Choose another material.")


# ── Practice session ownership ────────────────────────────────────────────────

def require_session_owner(
    user: AuthenticatedUser,
    session_row: dict,
) -> None:
    """
    Ensure the practice_sessions row belongs to the authenticated user.

    Must be called AFTER the session row is fetched (so 404 fires before 403)
    but BEFORE any OpenAI evaluation work.

    Args:
        user:        The verified AuthenticatedUser.
        session_row: The practice_sessions row (must include student_id).

    Raises:
        HTTP 403 — session belongs to another user.
    """
    session_owner = str(session_row.get("student_id", ""))
    if not session_owner:
        # Defensive: if student_id wasn't fetched, deny.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: could not verify session ownership.",
        )

    profile = _get_profile(user.user_id)
    role    = profile.get("role", "")

    # Admin may inspect sessions for administrative purposes.
    if role == "admin":
        return

    # Students must own their own session.
    if session_owner != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: this practice session does not belong to you.",
        )


def require_matching_session_owner(user: AuthenticatedUser, session_row: dict) -> None:
    """Check an authoritative row against the authenticated actor."""
    if str(session_row.get("student_id")) != user.user_id:
        raise HTTPException(403, "Practice is available to the Student owner only.")


def require_student_session_owner(user: AuthenticatedUser, session_row: dict) -> None:
    """Authorize Student session operations that read private details or spend quota."""
    require_matching_session_owner(user, session_row)
    if _get_profile(user.user_id).get("role") != "student":
        raise HTTPException(403, "Practice is available to the Student owner only.")


# -- Active-user gate (Phase 15F) ----------------------------------------------

def require_active_user(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """
    FastAPI dependency: authenticated AND profile exists with status 'Active'
    and a recognised role. Used for endpoints that spend OpenAI quota but have
    no resource to authorize against (TTS, transcription).

    Raises HTTP 401 (no/invalid token), 403 (no profile / not Active / bad role).
    """
    profile = _get_profile(user.user_id)
    if profile.get("role") not in ("student", "teacher", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: unrecognised user role.",
        )
    return user
