"""Narrow, server-only account writes; database constraints remain authoritative."""
import httpx
from fastapi import HTTPException
from app.services.supabase_service import _headers, _rest_url, _validate_config
from app.core.config import settings


def account_write(method: str, table: str, params: dict, data: dict | None = None) -> list[dict]:
    try:
        _validate_config()
        with httpx.Client(timeout=10) as client:
            response = client.request(method, _rest_url(table), params=params,
                headers={**_headers(), 'Prefer': 'return=representation'}, json=data)
        if response.status_code not in (200, 201, 204):
            try:
                code = response.json().get('code')
            except (ValueError, AttributeError):
                code = None
            if code == '23505':
                raise HTTPException(409, 'That identifier or enrollment is already in use. Reload before retrying.')
            if code == '23514':
                raise HTTPException(409, 'The change is not allowed; the class may be full. Reload before retrying.')
            if code == '23503':
                raise HTTPException(409, 'The account or class changed. Reload before retrying.')
            raise HTTPException(502, 'Account change was not confirmed. Reload before retrying.')
        rows = response.json() if response.content else []
        if not isinstance(rows, list):
            raise ValueError('Invalid account response')
        return rows
    except (httpx.HTTPError, ValueError, RuntimeError):
        raise HTTPException(502, 'Account change was not confirmed. Reload before retrying.') from None


def send_account_recovery(email: str, origin: str) -> None:
    """Provider-managed recovery email, never generate/return a recovery token."""
    if origin not in settings.CORS_ORIGINS:
        raise HTTPException(400, 'Password reset is unavailable from this application origin.')
    try:
        _validate_config()
        with httpx.Client(timeout=10) as client:
            response = client.post(f'{settings.SUPABASE_URL}/auth/v1/recover',
                headers=_headers(), params={'redirect_to': f'{origin.rstrip("/")}/reset-password'}, json={'email': email})
        if response.status_code not in (200, 204):
            raise HTTPException(502, 'Could not request a password reset. Please try again later.')
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, 'Could not request a password reset. Please try again later.') from None
