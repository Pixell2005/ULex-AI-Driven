"""
ULex Backend — Storage route (Phase 16A.2).

GET /api/storage/proof/{registration_id}
  Generate a short-lived signed URL for a private payment proof image.
  Only accessible by admin users.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel

from app.services.supabase_service import (
    supabase_get_one,
    extract_storage_path,
    supabase_create_signed_url,
)
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import _get_profile

router = APIRouter(prefix="/api/storage", tags=["Storage"])

_PAYMENT_PROOFS_BUCKET = "payment-proofs"


class SignedUrlResponse(BaseModel):
    url: str
    expires_in: int


@router.get("/proof/{registration_id}", response_model=SignedUrlResponse)
def get_payment_proof_url(
    registration_id: str = Path(..., description="UUID of the registration"),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> SignedUrlResponse:
    """
    Generate a short-lived signed URL for the payment proof image.

    Only admin users can access this endpoint. The payment-proofs bucket
    is private, so the frontend cannot load the image directly.

    The signed URL expires after 5 minutes.
    """
    # Validate UUID
    try:
        uuid.UUID(registration_id)
    except ValueError:
        raise HTTPException(
            status_code=400, detail="registration_id must be a valid UUID."
        )

    # Admin-only authorization
    profile = _get_profile(_user.user_id)
    if profile.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Access denied: admin only.")

    # Fetch registration record
    try:
        row = supabase_get_one(
            table="registrations",
            filters={"id": registration_id},
            columns="id,payment_proof_url",
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"Registration '{registration_id}' not found.",
        )

    proof_url = row.get("payment_proof_url")
    if not proof_url:
        raise HTTPException(
            status_code=404, detail="No payment proof uploaded for this registration."
        )

    # Extract object path from the stored URL
    object_path = extract_storage_path(proof_url, _PAYMENT_PROOFS_BUCKET)
    expires_in = 300  # 5 minutes

    try:
        signed_url = supabase_create_signed_url(
            _PAYMENT_PROOFS_BUCKET, object_path, expires_in,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return SignedUrlResponse(url=signed_url, expires_in=expires_in)
