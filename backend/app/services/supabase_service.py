"""
ULex Backend — Supabase REST helper (httpx-based).

Uses the Supabase PostgREST REST API directly via httpx.
This avoids the supabase-py SDK's JWT-only key validation, which rejects
the newer sb_secret_* key format while raw HTTP calls accept it fine.

The service-role key is loaded from settings and MUST stay on the server.
"""

import httpx

from app.core.config import settings

# ── Constants ─────────────────────────────────────────────────────────────────

_TIMEOUT = httpx.Timeout(10.0)


def _rest_url(table: str) -> str:
    return f"{settings.SUPABASE_URL}/rest/v1/{table}"


def _headers() -> dict[str, str]:
    """Build the standard Supabase REST auth headers."""
    return {
        "apikey":        settings.SUPABASE_SERVICE_ROLE_KEY,
        "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
        "Content-Type":  "application/json",
    }


def _validate_config() -> None:
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
        raise ValueError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in backend/.env"
        )


# ── Public helpers ────────────────────────────────────────────────────────────

def supabase_get_one(table: str, filters: dict[str, str], columns: str = "*") -> dict | None:
    """
    Fetch a single row from a Supabase table by equality filters.

    Returns the row dict, or None if not found.
    Raises RuntimeError on network/API errors.
    """
    _validate_config()

    params: dict[str, str] = {"select": columns}
    for col, val in filters.items():
        params[col] = f"eq.{val}"

    with httpx.Client(timeout=_TIMEOUT) as client:
        response = client.get(
            _rest_url(table),
            headers=_headers(),
            params=params,
        )

    if response.status_code == 200:
        rows = response.json()
        return rows[0] if rows else None

    raise RuntimeError(
        f"Supabase REST error {response.status_code}: {response.text}"
    )


def supabase_update_one(
    table: str,
    filters: dict[str, str],
    data: dict,
) -> dict | None:
    """
    PATCH a single row in a Supabase table matched by equality filters.

    Returns the updated row dict (via Prefer: return=representation),
    or None if no row matched.
    Raises RuntimeError on network/API errors.
    """
    _validate_config()

    params: dict[str, str] = {}
    for col, val in filters.items():
        params[col] = f"eq.{val}"

    patch_headers = {
        **_headers(),
        "Prefer": "return=representation",
    }

    with httpx.Client(timeout=_TIMEOUT) as client:
        response = client.patch(
            _rest_url(table),
            headers=patch_headers,
            params=params,
            json=data,
        )

    if response.status_code in (200, 204):
        rows = response.json() if response.content else []
        return rows[0] if rows else None

    raise RuntimeError(
        f"Supabase REST PATCH error {response.status_code}: {response.text}"
    )


def supabase_insert(table: str, data: dict) -> dict:
    """
    INSERT a single row and return it (Prefer: return=representation).
    Raises RuntimeError on network/API errors or if no row is returned.
    """
    _validate_config()

    insert_headers = {**_headers(), "Prefer": "return=representation"}

    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.post(_rest_url(table), headers=insert_headers, json=data)
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Supabase REST INSERT network error: {type(exc).__name__}") from exc

    if response.status_code in (200, 201):
        rows = response.json() if response.content else []
        if rows:
            return rows[0]
        raise RuntimeError("Supabase REST INSERT returned no row.")

    raise RuntimeError(
        f"Supabase REST INSERT error {response.status_code}: {response.text}"
    )


def supabase_delete(table: str, filters: dict[str, str]) -> None:
    """
    DELETE rows matched by equality filters. Used for rollback of incomplete writes.
    Raises RuntimeError on network/API errors.
    """
    _validate_config()

    if not filters:
        raise ValueError("supabase_delete requires at least one filter.")

    params = {col: f"eq.{val}" for col, val in filters.items()}

    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.delete(_rest_url(table), headers=_headers(), params=params)
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Supabase REST DELETE network error: {type(exc).__name__}") from exc

    if response.status_code not in (200, 204):
        raise RuntimeError(
            f"Supabase REST DELETE error {response.status_code}: {response.text}"
        )
