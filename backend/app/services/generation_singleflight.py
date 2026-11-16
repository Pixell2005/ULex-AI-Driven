"""Database-coordinated Generation ownership; no model/prompt/score changes.

An expired pre-provider claim is reclaimable. Once provider permission might
have been used, automatic paid replay is forbidden, including after a crash.
"""
import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from time import perf_counter
import uuid

from fastapi import HTTPException
from app.core import generation_diagnostics as diagnostics
from app.core.safe_errors import GENERATION_COORDINATION_MESSAGES
from app.services.generation_persistence import GenerationRPCError, generation_rpc

HEARTBEAT_SECONDS=20
REQUEST_SECONDS=600
CLEANUP_SECONDS=12


def problem(status,code,headers=None):
    return HTTPException(status,{'code':code,'message':GENERATION_COORDINATION_MESSAGES[code]},headers=headers)


def unavailable():return problem(503,'generation_coordination_unavailable')


def status_is(value,status):
    return type(value) is dict and type(value.get('version')) is int and value=={'version':1,'status':status}


async def invoke(name,params):
    # Existing HTTP timeout applies. Cancellation does not revoke an already
    # submitted database transaction; SQL token/fence/state checks handle races.
    return await asyncio.to_thread(generation_rpc,name,params)


def reject_speaking_scope(result):
    if status_is(result, 'SCOPE_RECOVERY_REQUIRED'):
        raise problem(409, 'speaking_generation_recovery_required')
    if status_is(result, 'PENDING'):
        raise problem(409, 'speaking_generation_pending')
    if status_is(result, 'BUSY'):
        raise problem(409, 'generation_in_progress', headers={'Retry-After': '10'})


@dataclass
class Claim:
    context: dict
    binding: dict
    token: str
    fence: int | None = None
    response: dict | None = None
    committed: bool = False

    def parameters(self):
        return {**self.context,**self.binding,'p_token':self.token,'p_fence':self.fence}

    async def call(self, operation, rpc, **extra):
        params = self.parameters()
        if operation == 'claim':
            params.pop('p_fence')
        if self.context['p_skill'] == 'speaking':
            params.pop('p_skill')
            return await invoke('coordinate_speaking_generation', {**params, 'p_operation': operation, **extra})
        if operation == 'finish':
            params = {**self.context, 'p_token': self.token, 'p_fence': self.fence}
        if operation == 'persist':
            extra = extra['p_payload']
        elif operation in ('reserve', 'renew'):
            extra = {'p_reserve_provider': operation == 'reserve'}
        return await invoke(rpc, {**params, **extra})

    async def start_provider(self):
        # Write-ahead permission, not a claim that a provider call really started.
        try:
            result=await self.call('reserve', 'touch_practice_generation')
        except HTTPException:raise
        except Exception:raise unavailable() from None
        if self.context['p_skill'] == 'speaking':
            reject_speaking_scope(result)
        if not status_is(result,'STARTED'):raise unavailable()

    async def persist(self,params):
        payload = {key: params[key] for key in ('p_instruction', 'p_questions', 'p_passage')}
        result=await self.call('persist', 'persist_claimed_practice', p_payload=payload)
        if type(result) is not dict:raise RuntimeError('Practice persistence was not confirmed.')
        if self.context['p_skill'] == 'speaking':
            reject_speaking_scope(result)
            if not isinstance(result.get('session_id'), str):
                raise unavailable()
        self.committed=True
        return result


@asynccontextmanager
async def guard(context,material):
    try:
        binding={'p_class':str(uuid.UUID(str(material['class_id']))),
            'p_locator_hash':hashlib.sha256(material['file_url'].encode('utf-8')).hexdigest()}
    except (KeyError,TypeError,ValueError,AttributeError):raise unavailable() from None
    claim=Claim(dict(context),binding,str(uuid.uuid4()))
    try:
        result=await claim.call('claim', 'claim_practice_generation')
    except HTTPException:raise
    except Exception:raise unavailable() from None
    if type(result) is not dict or type(result.get('version')) is not int or result['version']!=1:
        raise unavailable()
    state=result.get('status')
    if context['p_skill'] == 'speaking':
        reject_speaking_scope(result)
    if state=='COMPLETED' and set(result)=={'version','status','response'} and type(result['response']) is dict:
        claim.response=result['response'];claim.committed=True
        yield claim
        return
    if state=='BUSY' and set(result)=={'version','status'}:
        raise problem(409,'generation_in_progress',headers={'Retry-After':'10'})
    if state in ('FAILED','RECOVERY_REQUIRED') and set(result)=={'version','status'}:
        raise problem(409,'generation_recovery_required')
    if (state!='ACQUIRED' or set(result)!={'version','status','fence','lease_seconds'}
        or type(result['fence']) is not int or not 1<=result['fence']<2**63
        or type(result['lease_seconds']) is not int or result['lease_seconds']!=120):
        raise unavailable()
    claim.fence=result['fence']
    parent=asyncio.current_task();lost=False;outcome='uncertain'

    async def heartbeat():
        nonlocal lost
        while True:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            started_at, started = datetime.now(timezone.utc), perf_counter()
            try:
                response = await claim.call('renew', 'touch_practice_generation')
                if status_is(response, 'RENEWED'):
                    diagnostics.renewal(started_at, started, status='RENEWED')
                    continue
                status = 'LOST' if status_is(response, 'LOST') else 'INVALID_RESPONSE'
                diagnostics.renewal(started_at, started, status=status)
            except asyncio.CancelledError:
                diagnostics.renewal(started_at, started, status='CANCELLED')
                raise
            except GenerationRPCError as exc:
                status = 'INVALID_RESPONSE' if exc.category == 'INVALID_RESPONSE' else 'ERROR'
                diagnostics.renewal(started_at, started, status=status,
                                    exception_category=exc.category, http_status=exc.http_status)
            except HTTPException as exc:
                category = 'CONTEXT_REJECTED' if exc.status_code in (403, 409) else 'OTHER_EXCEPTION'
                diagnostics.renewal(started_at, started, status='ERROR',
                                    exception_category=category, http_status=getattr(exc, 'rpc_http_status', None))
            except Exception:
                diagnostics.renewal(started_at, started, status='ERROR', exception_category='OTHER_EXCEPTION')
            lost = True
            parent.cancel()
            return

    pulse=asyncio.create_task(heartbeat())
    try:
        async with asyncio.timeout(REQUEST_SECONDS):
            yield claim
    except asyncio.CancelledError:
        if lost:
            raise problem(503,'generation_claim_lost') from None
        raise
    except TimeoutError:
        raise problem(504,'generation_deadline') from None
    except HTTPException as exc:
        if exc.status_code==422:outcome='failed'
        raise
    finally:
        pulse.cancel()
        await asyncio.gather(pulse,return_exceptions=True)
        if not claim.committed:
            # Cleanup failure never grants another worker permission. Database
            # expiry + irreversible reservation determine the next safe state.
            task=asyncio.create_task(claim.call('finish', 'finish_practice_generation', p_outcome=outcome))
            try:await asyncio.wait_for(asyncio.shield(task),CLEANUP_SECONDS)
            except (Exception,asyncio.CancelledError):
                # Retrieve late errors without logging params/private exceptions.
                task.add_done_callback(lambda done:None if done.cancelled() else done.exception())
