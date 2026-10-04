"""
ULex Backend — Authentication test route.

GET /api/auth/me

Temporary endpoint to verify that the authentication dependency works end-to-end.
Returns the authenticated user's ID and email — nothing sensitive.

This route WILL be removed or moved to a permanent home in a later phase.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import get_current_user, AuthenticatedUser

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class MeResponse(BaseModel):
    authenticated: bool
    user_id: str
    email: str | None


@router.get("/me", response_model=MeResponse)
async def get_me(
    user: AuthenticatedUser = Depends(get_current_user),
) -> MeResponse:
    """
    Return the authenticated user's verified identity.

    Requires:
        Authorization: Bearer <Supabase access token>

    Returns:
        { "authenticated": true, "user_id": "...", "email": "..." }

    Security:
        - user_id is sourced from Supabase, never from the request body.
        - Access token is never echoed back to the client.
        - Service-role key is never included in the response.
    """
    return MeResponse(
        authenticated=True,
        user_id=user.user_id,
        email=user.email,
    )
