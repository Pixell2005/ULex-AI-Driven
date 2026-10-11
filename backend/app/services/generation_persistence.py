"""Service-role-only RPCs. No REST compensation fallback: 006 is required."""
import httpx
from fastapi import HTTPException
from app.services.supabase_service import _validate_config, _headers, _rest_url, _TIMEOUT


def generation_rpc(name: str, params: dict) -> dict | None:
    _validate_config()
    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.post(_rest_url('rpc/' + name), headers=_headers(), json=params)
        data = response.json()
        if response.status_code == 200 and (data is None or isinstance(data, dict)):
            return data
        code = data.get('code') if isinstance(data, dict) else None
        if code == '42501':
            raise HTTPException(403, 'This practice action is unavailable for your account.')
        if code == '23514':
            raise HTTPException(409, 'Practice context changed. Start a new practice.')
    except (httpx.HTTPError, ValueError):
        pass
    raise RuntimeError('Practice persistence could not be confirmed. Retry the same practice action.')
