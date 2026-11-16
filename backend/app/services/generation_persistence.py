"""Service-role-only RPCs. No REST compensation fallback: 006 is required."""
import httpx
from fastapi import HTTPException
from app.services.supabase_service import _validate_config, _headers, _rest_url, _TIMEOUT


class GenerationRPCError(RuntimeError):
    """Safe failure category for coordination diagnostics."""

    def __init__(self, category: str, http_status: int | None):
        super().__init__('Practice persistence could not be confirmed. Retry the same practice action.')
        self.category = category
        self.http_status = http_status


def generation_rpc(name: str, params: dict) -> dict | None:
    _validate_config()
    http_status = None
    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.post(_rest_url('rpc/' + name), headers=_headers(), json=params)
        http_status = response.status_code
        data = response.json()
        if http_status == 200 and (data is None or isinstance(data, dict)):
            return data
        code = data.get('code') if isinstance(data, dict) else None
        if code == '42501':
            rejected = HTTPException(403, 'This practice action is unavailable for your account.')
        elif code == '23514':
            rejected = HTTPException(409, 'Practice context changed. Start a new practice.')
        else:
            rejected = None
        if rejected is not None:
            rejected.rpc_http_status = http_status
            raise rejected
    except httpx.TimeoutException:
        category = 'TIMEOUT'
    except httpx.TransportError:
        category = 'TRANSPORT_ERROR'
    except httpx.HTTPError:
        category = 'RPC_HTTP_ERROR'
    except ValueError:
        category = 'INVALID_RESPONSE' if http_status in (None, 200) else 'RPC_HTTP_ERROR'
    else:
        category = 'INVALID_RESPONSE' if http_status == 200 else 'RPC_HTTP_ERROR'
    raise GenerationRPCError(category, http_status)
