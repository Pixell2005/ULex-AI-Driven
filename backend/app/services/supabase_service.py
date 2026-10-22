"""
ULex Backend — Supabase REST helper (httpx-based).

Uses the Supabase PostgREST REST API directly via httpx.
This avoids the supabase-py SDK's JWT-only key validation, which rejects
the newer sb_secret_* key format while raw HTTP calls accept it fine.

The service-role key is loaded from settings and MUST stay on the server.
"""

import httpx
from urllib.parse import urlsplit, unquote, quote

from app.core.config import settings
from app.core import outbound_transport_diagnostics as outbound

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

def supabase_select(table: str, params: dict[str, str]) -> list[dict]:
    """Server-only filtered/ordered reads, including bounded history queries."""
    _validate_config()
    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.get(_rest_url(table), headers=_headers(), params=params)
        if response.status_code != 200 or not isinstance(response.json(), list):
            raise RuntimeError('Supabase ordered read failed.')
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise RuntimeError('Supabase ordered read failed.') from exc


def supabase_insert_many(table: str, rows: list[dict]) -> list[dict]:
    """Insert a question set in one PostgREST transaction; confirm every row."""
    _validate_config()
    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.post(_rest_url(table), headers={**_headers(), 'Prefer': 'return=representation'}, json=rows)
        saved = response.json() if response.status_code in (200, 201) else None
        if not isinstance(saved, list) or len(saved) != len(rows):
            raise RuntimeError('Supabase question batch insert was not confirmed.')
        if {(r.get('session_id'), r.get('question_index')) for r in saved} != {(r['session_id'], r['question_index']) for r in rows}:
            raise RuntimeError('Supabase question batch identity mismatch.')
        return saved
    except (httpx.HTTPError, ValueError) as exc:
        raise RuntimeError('Supabase question batch insert failed.') from exc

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

    with outbound.span('SUPABASE_METADATA') as transport_event:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.get(
                _rest_url(table),
                headers=_headers(),
                params=params,
            )
            transport_event.response(response.status_code)

    if response.status_code == 200:
        rows = response.json()
        return rows[0] if rows else None

    raise RuntimeError(
        f"Supabase REST error {response.status_code}: {response.text}"
    )


def supabase_update_one(
    table: str,
    filters: dict[str, str | None],
    data: dict,
) -> dict | None:
    """
    PATCH a single row in a Supabase table matched by equality filters.

    Returns the updated row dict (via Prefer: return=representation),
    or None if no row matched.
    Raises RuntimeError on network/API errors.
    """
    _validate_config()

    if not filters:
        raise ValueError("supabase_update_one requires at least one filter.")
    params: dict[str, str] = {}
    for col, val in filters.items():
        params[col] = "is.null" if val is None else f"eq.{val}"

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


def supabase_delete(table: str, filters: dict[str, str]) -> dict | None:
    """
    DELETE rows matched by equality filters. Used for rollback of incomplete writes.
    Returns the first deleted row, or None when no deleted row is confirmed.
    Raises RuntimeError on network/API errors.
    """
    _validate_config()

    if not filters:
        raise ValueError("supabase_delete requires at least one filter.")

    params = {col: f"eq.{val}" for col, val in filters.items()}

    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.delete(_rest_url(table), headers={**_headers(), "Prefer": "return=representation"}, params=params)
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Supabase REST DELETE network error: {type(exc).__name__}") from exc

    if response.status_code not in (200, 204):
        raise RuntimeError(
            f"Supabase REST DELETE error {response.status_code}: {response.text}"
        )
    rows = response.json() if response.content else []
    return rows[0] if rows else None


class RPCError(RuntimeError):
    def __init__(self, status: int):
        self.status = status
        super().__init__("Database operation could not be confirmed.")


def supabase_user_rpc(function: str, data: dict, authorization: str) -> dict:
    """Preserve the verified caller JWT so auth.uid() and Active Admin checks run in SQL."""
    _validate_config()
    if not authorization.startswith("Bearer "):
        raise RPCError(401)
    with httpx.Client(timeout=_TIMEOUT) as client:
        response = client.post(_rest_url(f"rpc/{function}"),
                               headers={**_headers(), "Authorization": authorization}, json=data)
    if response.status_code != 200:
        try:
            code = response.json().get("code")
        except (ValueError, AttributeError):
            code = None
        status = {"23514": 409, "23505": 409, "P0002": 404, "42501": 403}.get(code, response.status_code)
        raise RPCError(status)
    result = response.json()
    if not isinstance(result, dict) or result.get("success") is not True:
        raise RPCError(502)
    return result


# ── Storage helpers (Phase 16A.2) ─────────────────────────────────────────────

def extract_storage_path(full_url: str, bucket: str) -> str:
    """
    Extract the object path from a Supabase Storage URL or return it as-is
    if it's already just a path.

    Examples:
      "https://xxx.supabase.co/storage/v1/object/public/materials/abc.pdf"
        → "abc.pdf"
      "abc.pdf"
        → "abc.pdf"
    """
    parsed = urlsplit(full_url)
    path = full_url
    if parsed.scheme or parsed.netloc:
        origin = urlsplit(settings.SUPABASE_URL)
        if (parsed.scheme, parsed.netloc) != (origin.scheme, origin.netloc) or parsed.query or parsed.fragment:
            raise ValueError("Invalid Storage locator.")
        prefixes = [f"/storage/v1/object/{mode}{bucket}/" for mode in ("public/", "authenticated/", "")]
        prefix = next((p for p in prefixes if parsed.path.startswith(p)), None)
        if prefix is None:
            raise ValueError("Invalid Storage bucket or locator.")
        path = unquote(parsed.path[len(prefix):])
    if (not path or any(c in path for c in "\\?#%") or
            any(ord(c) < 32 or ord(c) == 127 for c in path) or
            any(part in ("", ".", "..") for part in path.split("/"))):
        raise ValueError("Invalid Storage object path.")
    return path


def supabase_create_signed_url(
    bucket: str, object_path: str, expires_in: int = 300,
) -> str:
    """
    Generate a short-lived signed URL for a private Storage object.

    Args:
        bucket:      Storage bucket name.
        object_path: Object path within the bucket.
        expires_in:  Seconds until the URL expires (default 5 minutes).

    Returns:
        The signed URL string.

    Raises:
        RuntimeError on API errors.
    """
    _validate_config()

    url = (
        f"{settings.SUPABASE_URL}/storage/v1/object/sign/{bucket}/{quote(object_path, safe='/')}"
    )
    headers = {
        "apikey":        settings.SUPABASE_SERVICE_ROLE_KEY,
        "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
        "Content-Type":  "application/json",
    }

    with httpx.Client(timeout=_TIMEOUT) as client:
        response = client.post(
            url, headers=headers, json={"expiresIn": expires_in},
        )

    if response.status_code == 200:
        data = response.json()
        signed_path = data.get("signedURL", "")
        if signed_path.startswith("/"):
            return f"{settings.SUPABASE_URL}/storage/v1{signed_path}"
        return signed_path

    raise RuntimeError(
        f"Supabase Storage sign error {response.status_code}: {response.text}"
    )


def supabase_download_object(bucket: str, object_path: str) -> bytes:
    """
    Download a private Storage object using the service-role key.

    Returns the raw bytes of the object.
    Raises RuntimeError on failure.
    """
    _validate_config()

    url = f"{settings.SUPABASE_URL}/storage/v1/object/{bucket}/{quote(object_path, safe='/')}"
    headers = {
        "apikey":        settings.SUPABASE_SERVICE_ROLE_KEY,
        "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
    }

    with outbound.span('SUPABASE_STORAGE_DOWNLOAD') as transport_event:
        with httpx.Client(timeout=httpx.Timeout(30.0)) as client:
            response = client.get(url, headers=headers)
            transport_event.response(response.status_code)

    if response.status_code == 200:
        return response.content

    raise RuntimeError(
        f"Supabase Storage download error {response.status_code}: "
        f"{response.text}"
    )


def supabase_upload_object(bucket: str, object_path: str, content: bytes) -> None:
    _validate_config()
    url = f"{settings.SUPABASE_URL}/storage/v1/object/{bucket}/{quote(object_path, safe='/')}"
    with httpx.Client(timeout=httpx.Timeout(60.0)) as client:
        response = client.post(url, headers={**_headers(), "Content-Type": "application/pdf",
                                             "x-upsert": "false", "cache-control": "0"}, content=content)
    if response.status_code not in (200, 201):
        raise RuntimeError(f"Storage upload failed ({response.status_code}).")


def supabase_delete_object(bucket: str, object_path: str) -> None:
    _validate_config()
    with httpx.Client(timeout=_TIMEOUT) as client:
        response = client.request("DELETE", f"{settings.SUPABASE_URL}/storage/v1/object/{bucket}",
                                 headers=_headers(), json={"prefixes": [object_path]})
    if response.status_code not in (200, 204):
        raise RuntimeError(f"Storage removal failed ({response.status_code}).")
