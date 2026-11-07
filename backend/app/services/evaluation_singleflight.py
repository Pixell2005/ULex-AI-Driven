"""Durable per-session admission for paid Evaluation. No uncoordinated fallback."""

import asyncio
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import hashlib
import uuid

from fastapi import HTTPException
import httpx

from app.core.safe_errors import EVALUATION_COORDINATION_MESSAGES
from app.services.generation_persistence import generation_rpc as rpc


HEARTBEAT_SECONDS = 30
_claim = ContextVar('evaluation_claim', default=None)


def problem(status, code, *, headers=None):
    return HTTPException(status, {'code': code, 'message': EVALUATION_COORDINATION_MESSAGES[code]}, headers)


def busy():
    return problem(409, 'evaluation_in_progress', headers={'Retry-After': '5'})


def unavailable():
    return problem(503, 'evaluation_coordination_unavailable')


def recovery_required():
    return problem(409, 'evaluation_recovery_required')


def checked_status(response, expected):
    if type(response) is not dict or not isinstance(response.get('status'), str) or response['status'] not in expected:
        raise unavailable()
    status = response['status']
    keys = {'status'}
    if status == 'ACQUIRED':
        keys.add('fence')
    if status == 'RETRY_REQUIRED' and 'retry_ticket' in response:
        keys.add('retry_ticket')
    if set(response) != keys:
        raise unavailable()
    if status == 'DENIED':
        raise HTTPException(403, 'Practice is available to the Student owner only.')
    if status == 'STALE':
        raise problem(409, 'evaluation_context_changed')
    if status == 'LOST':
        raise recovery_required()
    return status


async def invoke(name, params):
    try:
        return await asyncio.to_thread(rpc, name, params)
    except (HTTPException, RuntimeError, ValueError, httpx.HTTPError):
        raise unavailable() from None


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def retry_uuid(value):
    if value is None:
        return None
    try:
        if len(value) != 36 or str(uuid.UUID(value)) != value:
            raise ValueError()
    except (TypeError, ValueError, AttributeError):
        raise HTTPException(400, 'Invalid evaluation retry ticket.') from None
    return value


@dataclass
class Claim:
    scope: dict
    binding: dict
    token: str
    fence: int
    lost: bool = False
    completion_started: bool = False
    committed: bool = False

    def authority(self):
        return {**self.scope, 'p_token': self.token, 'p_fence': self.fence}

    def require_live(self):
        if self.lost:
            raise recovery_required()

    async def touch(self, *, dispatch):
        self.require_live()
        response = await invoke('touch_practice_evaluation', {
            **self.authority(), 'p_binding': self.binding, 'p_dispatch': dispatch,
        })
        checked_status(response, {'TOUCHED', 'DENIED', 'STALE', 'LOST'})
        self.require_live()

    async def complete(self, payload):
        self.completion_started = True
        self.require_live()
        response = await invoke('complete_claimed_evaluation', {
            **self.authority(), 'p_binding': self.binding, 'p_payload': payload,
        })
        checked_status(response, {'COMPLETED', 'DENIED', 'STALE', 'LOST'})
        self.committed = True


async def before_provider():
    # Direct SDK/unit callers have no route-owned claim. All productive HTTP
    # paths establish one before entering any evaluator.
    claim = _claim.get()
    if claim is not None:
        await claim.touch(dispatch=True)


async def status(session_id, owner_id):
    result = await invoke('read_practice_evaluation_status', {'p_session': session_id, 'p_owner': owner_id})
    state = checked_status(result, {'AVAILABLE', 'BUSY', 'UNCERTAIN', 'RETRY_REQUIRED', 'COMPLETED', 'DENIED', 'STALE'})
    if state == 'RETRY_REQUIRED':
        try:
            if not retry_uuid(result.get('retry_ticket')):
                raise ValueError()
        except (ValueError, HTTPException):
            raise unavailable() from None
    return result


@asynccontextmanager
async def acquire(session, owner_id, answer, question, *, receipt=None, retry_ticket=None):
    scope = {'p_session': str(session['id']), 'p_owner': owner_id}
    binding = {'skill': session['skill'], 'material': str(session['material_id']),
               'level': session.get('cefr_level_at_session'), 'receipt': receipt,
               'input_hash': digest(answer), 'saved_hash': digest(answer if receipt else answer.strip()),
               'task_hash': digest(question)}
    token = str(uuid.uuid4())
    result = await invoke('claim_practice_evaluation', {
        **scope, 'p_binding': binding, 'p_token': token, 'p_retry': retry_uuid(retry_ticket),
    })
    state = checked_status(result, {'ACQUIRED', 'BUSY', 'UNCERTAIN', 'RETRY_REQUIRED', 'COMPLETED', 'DENIED', 'STALE'})
    if state == 'COMPLETED':
        yield None  # The route rechecks owner and exact saved submission.
        return
    if state == 'BUSY':
        raise busy()
    if state == 'UNCERTAIN':
        raise recovery_required()
    if state == 'RETRY_REQUIRED':
        if set(result) != {'status'}:
            raise unavailable()
        raise problem(409, 'evaluation_retry_required')
    fence = result['fence']
    if type(fence) is not int or not 0 < fence < 2**63:
        raise unavailable()

    claim = Claim(scope, binding, token, fence)
    reset = _claim.set(claim)
    definitive = False

    async def heartbeat():
        try:
            while True:
                await asyncio.sleep(HEARTBEAT_SECONDS)
                await claim.touch(dispatch=False)
        except HTTPException:
            # An in-flight SDK request may have been billed. Subsequent dispatch
            # and completion are fenced; never reopen from a local timeout.
            claim.lost = True

    pulse = asyncio.create_task(heartbeat())
    try:
        yield claim
    except HTTPException as error:
        definitive = error.status_code == 422 and not claim.lost and not claim.completion_started
        raise
    finally:
        _claim.reset(reset)
        pulse.cancel()
        if not claim.committed:
            # Schedule cleanup before the first await. A cancelled ASGI scope
            # can interrupt every await in this finally block.
            cleanup = asyncio.create_task(invoke('finish_practice_evaluation', {**claim.authority(), 'p_definitive': definitive}))
            try:
                await asyncio.wait_for(asyncio.shield(cleanup), 2)
            except (Exception, asyncio.CancelledError):
                # A late cleanup is fenced; the database lease handles failure.
                cleanup.add_done_callback(lambda done: None if done.cancelled() else done.exception())
        await asyncio.gather(pulse, return_exceptions=True)
