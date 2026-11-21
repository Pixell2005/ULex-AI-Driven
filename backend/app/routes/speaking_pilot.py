"""Authenticated, no-write Speaking pilot proofs. Not a paid admission route."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from app.core.auth import get_current_user, AuthenticatedUser
from app.services import speaking_pilot as service

router = APIRouter(prefix='/api/ai/speaking/pilot', tags=['Speaking'])


def read_only(response, operation, *args):
    response.headers['Cache-Control'] = 'no-store'
    try:
        return operation(*args)
    except HTTPException as error:
        raise HTTPException(error.status_code, 'Speaking pilot context could not be verified.',
            headers={'Cache-Control': 'no-store'}) from None
    except (RuntimeError, ValueError, TypeError, KeyError):
        raise HTTPException(502, 'Speaking pilot context could not be verified.',
            headers={'Cache-Control': 'no-store'}) from None


@router.get('/preflight/{material_id}')
def preflight(material_id: UUID, response: Response,
        challenge: str = Query(pattern=r'^[0-9a-f]{64}$'),
        action_id: UUID | None = None,
        user: AuthenticatedUser = Depends(get_current_user)):
    return read_only(response, service.preflight, user, str(material_id),
        str(action_id) if action_id is not None else None, challenge)


@router.get('/outcome/{material_id}/{action_id}')
def outcome(material_id: UUID, action_id: UUID, response: Response,
        challenge: str = Query(pattern=r'^[0-9a-f]{64}$'),
        user: AuthenticatedUser = Depends(get_current_user)):
    return read_only(response, service.outcome, user, str(material_id), str(action_id), challenge)
