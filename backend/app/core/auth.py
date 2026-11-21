"""
ULex Backend — Supabase JWT authentication dependency.

Verification strategy:
  - Call Supabase Auth REST  GET /auth/v1/user
    with the user's access token as Bearer.
  - If Supabase returns 200, the token is valid and we get the real user record.
  - This avoids any local JWT decode/secret issues with the newer sb_secret_* key format
    (which is incompatible with the supabase-py SDK's built-in JWT-only path).

Security invariants:
  - user_id is ALWAYS taken from Supabase's response, never from the request body.
  - The service-role key (SUPABASE_SERVICE_ROLE_KEY) is used as the apikey header
    so Supabase's Auth server trusts the request; it is never returned to the client.
  - Access tokens are never logged.
  - OPENAI_API_KEY is unrelated to this module and never touched here.
"""

import httpx
from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core import deep_generation_diagnostics as deep

# ── Bearer token extractor ────────────────────────────────────────────────────
# auto_error=True → FastAPI returns 403 automatically if the header is absent.
# We override to 401 inside the dependency, so we use auto_error=False.
_bearer_scheme = HTTPBearer(auto_error=False)

# Supabase Auth endpoint for token verification.
_AUTH_USER_URL = f"{settings.SUPABASE_URL}/auth/v1/user"

_TIMEOUT = httpx.Timeout(10.0)


# ── Authenticated user model ───────────────────────────────────────────────────

@dataclass(frozen=True)
class AuthenticatedUser:
    """
    Minimal representation of a verified Supabase Auth user.
    Always derived from Supabase's response — never from client input.
    """
    user_id: str          # Supabase auth.users.id (UUID string)
    email:   str | None   # May be None for phone/OAuth-only accounts


# ── Dependency ────────────────────────────────────────────────────────────────

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> AuthenticatedUser:
    """
    FastAPI dependency: verify the Supabase access token in the Authorization header.

    Usage:
        @router.get("/protected")
        async def protected_route(user: AuthenticatedUser = Depends(get_current_user)):
            return {"user_id": user.user_id}

    Raises:
        HTTP 401 — missing, malformed, or invalid token.
        HTTP 502 — Supabase Auth service unreachable.

    Security:
        - user_id comes from Supabase's verified response only.
        - Token is never logged.
        - Service-role key is only sent server-side to Supabase, never to the client.
    """
    # ── Step 1: Require Authorization: Bearer <token> ─────────────────────────
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header is missing. Provide: Authorization: Bearer <token>",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials  # raw JWT string

    # ── Step 2: Call Supabase Auth to verify the token ────────────────────────
    # We pass the user's token as Bearer AND the service-role key as apikey
    # so Supabase's Auth server accepts the request and validates the JWT.
    # The service-role key never leaves the server.
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.get(
                _AUTH_USER_URL,
                headers={
                    "Authorization": f"Bearer {token}",
                    "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
                },
            )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth service timed out. Please try again.",
        )
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not reach Supabase Auth: {type(exc).__name__}",
        )

    # ── Step 3: Interpret the response ────────────────────────────────────────
    # Only an explicit credential rejection is a 401. Provider outages should
    # not look like an expired session to the browser.
    if response.status_code in (401, 403):
        # Do NOT log the token or the full response body (may contain sensitive data).
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if response.status_code != 200:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not verify your session right now.")

    try:
        user_data = response.json()
        if not isinstance(user_data, dict):
            raise ValueError('Expected Auth user object')
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an unexpected response format.",
        ) from None

    user_id = user_data.get("id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth response did not contain a user ID.",
        )

    # ── Step 4: Return typed authenticated user ───────────────────────────────
    deep.exclude_auth(user_data, token)  # Redaction-only; never writes identity/credentials.
    return AuthenticatedUser(
        user_id=str(user_id),
        email=user_data.get("email") or None,
    )
