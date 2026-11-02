"""No live transports. Connected checks require the disposable Database object."""
import asyncio
import concurrent.futures
from contextlib import ExitStack
import threading
import unittest
import uuid
from unittest.mock import patch

from fastapi import HTTPException
from app.core.config import settings
from app.services import generation_singleflight as sf
from test_listening_hybrid import HybridHarness
from generation_singleflight_postgres import OWNER,OTHER,MATERIAL,CLASS,context

DB=None


class LeaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_migration_fails_closed_before_work(self):
        async def invoke(*args):raise RuntimeError('PRIVATE_RPC_ERROR')
        with patch.object(sf,'invoke',side_effect=invoke):
            with self.assertRaises(HTTPException) as e:
                async with sf.guard({k:v for k,v in context().items() if k not in ('p_class','p_locator_hash')}, {'class_id':CLASS,'file_url':'private/lesson.pdf'}):
                    self.fail('No provider work may run')
        self.assertEqual(e.exception.status_code,503)
        self.assertNotIn('PRIVATE',str(e.exception.detail))

    async def exercise(self,mode):
        names=[];finished=[]
        async def invoke(name,params):
            names.append(name)
            if name=='claim_practice_generation':return {'version':1,'status':'ACQUIRED','fence':1,'lease_seconds':120}
            if name=='finish_practice_generation':finished.append(params);return {'version':1,'status':'FINISHED'}
            if name=='touch_practice_generation':
                if params['p_reserve_provider']:
                    if mode=='start_lost':return {'version':1,'status':'LOST'}
                    return {'version':1,'status':'STARTED'}
                return {'version':1,'status':'LOST' if mode=='heartbeat' else 'RENEWED'}
        with patch.object(sf,'invoke',side_effect=invoke),patch.object(sf,'HEARTBEAT_SECONDS',.01),patch.object(sf,'REQUEST_SECONDS',.03 if mode=='timeout' else 5):
            try:
                async with sf.guard({k:v for k,v in context().items() if k not in ('p_class','p_locator_hash')},{'class_id':CLASS,'file_url':'private/lesson.pdf'}) as lease:
                    if mode!='cancel_before':await lease.start_provider()
                    if mode in ('cancel_before','cancel_after'):raise asyncio.CancelledError
                    if mode=='invalid':raise HTTPException(422,'Unsupported candidate')
                    if mode in ('heartbeat','timeout'):await asyncio.sleep(1)
            except (asyncio.CancelledError,HTTPException) as exc:return exc,names,finished
        self.fail('Expected interruption')

    async def test_cancellation_before_and_after_permission_is_cleaned_up(self):
        for mode in ('cancel_before','cancel_after'):
            exc,names,finished=await self.exercise(mode)
            self.assertIsInstance(exc,asyncio.CancelledError)
            self.assertEqual(len(finished),1)
            self.assertEqual(finished[0]['p_outcome'],'uncertain')
            self.assertEqual(names.count('touch_practice_generation'),mode=='cancel_after')

    async def test_heartbeat_loss_cancels_work_and_total_deadline_is_bounded(self):
        for mode,status in (('heartbeat',503),('timeout',504),('start_lost',503),('invalid',422)):
            with self.subTest(mode=mode):
                exc,names,finished=await self.exercise(mode)
                self.assertEqual(exc.status_code,status)
                self.assertEqual(finished[0]['p_outcome'],'failed' if mode=='invalid' else 'uncertain')


class ConnectedTests(unittest.TestCase):
    def setUp(self):
        if DB is None:self.skipTest('Requires explicitly created disposable PostgreSQL cluster')

    def setup_harness(self,stack,hybrid=False,rpc=None):
        h=stack.enter_context(HybridHarness(hybrid=hybrid))
        stack.enter_context(patch.object(settings,'GENERATION_SINGLE_FLIGHT_ENABLED',True))
        stack.enter_context(patch('app.routes.ai.generation_rpc',side_effect=rpc or DB.rpc))
        stack.enter_context(patch.object(sf,'generation_rpc',side_effect=rpc or DB.rpc))
        original=h.read
        def read(table,filters,columns='*'):
            if table=='class_students' and filters.get('student_id')==OTHER:return {'student_id':OTHER,'class_id':CLASS}
            return original(table,filters,columns)
        for name in ('app.routes.ai','app.core.authorization'):
            stack.enter_context(patch(name+'.supabase_get_one',side_effect=read))
        return h

    def post(self,h,action,owner=OWNER):
        return h.browser.post('/api/ai/exercise',json={'material_id':MATERIAL,'action_id':action,'skill':'listening','level':'C2'},headers={'x-synthetic-owner':owner})

    def test_duplicate_request_across_independent_rpc_connections_never_calls_provider(self):
        for hybrid in (False,True):
            with self.subTest(hybrid=hybrid),ExitStack() as stack:
                h=self.setup_harness(stack,hybrid);entered=threading.Event();release=threading.Event();original=h.respond
                async def respond(request):
                    import json
                    name=json.loads(request.content)['text']['format']['name']
                    if name.endswith(('generation_v1','script_v1')):
                        entered.set();await asyncio.to_thread(release.wait,10)
                    return original(request)
                stack.enter_context(patch.object(h,'respond',new=respond));action=str(uuid.uuid4())
                with concurrent.futures.ThreadPoolExecutor(2) as pool:
                    first=pool.submit(self.post,h,action)
                    try:
                        self.assertTrue(entered.wait(10))
                        duplicate=pool.submit(self.post,h,action).result(timeout=10)
                        self.assertEqual(duplicate.status_code,409,duplicate.text)
                        self.assertEqual(duplicate.json()['detail']['code'],'generation_in_progress')
                    finally:release.set()
                    result=first.result(timeout=15)
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(len(h.calls),3 if hybrid else 2)
                self.assertEqual(self.post(h,action).json(),result.json())
                self.assertEqual(len(h.calls),3 if hybrid else 2)
                self.assertNotIn('p_token',result.text);self.assertNotIn('p_fence',result.text)

    def test_distinct_actions_same_or_different_students_proceed_in_parallel(self):
        for owners in ((OWNER,OWNER),(OWNER,OTHER)):
            with self.subTest(owners=owners),ExitStack() as stack:
                h=self.setup_harness(stack);barrier=threading.Barrier(2);original=h.respond
                async def respond(request):
                    import json
                    if json.loads(request.content)['text']['format']['name'].endswith('generation_v1'):
                        await asyncio.to_thread(barrier.wait,10)
                    return original(request)
                stack.enter_context(patch.object(h,'respond',new=respond))
                with concurrent.futures.ThreadPoolExecutor(2) as pool:
                    futures=[pool.submit(self.post,h,str(uuid.uuid4()),owner) for owner in owners]
                    results=[f.result(timeout=20) for f in futures]
                self.assertTrue(all(r.status_code==200 for r in results),[r.text for r in results])
                self.assertNotEqual(results[0].json()['session_id'],results[1].json()['session_id'])
                self.assertEqual(len(h.calls),4)

    def test_lost_persistence_ack_recovers_without_provider_replay(self):
        lost=False
        def rpc(name,params):
            nonlocal lost
            value=DB.rpc(name,params)
            if name=='persist_claimed_practice' and not lost:
                lost=True;raise RuntimeError('SYNTHETIC_ACK_LOST')
            return value
        with ExitStack() as stack:
            h=self.setup_harness(stack,rpc=rpc);action=str(uuid.uuid4())
            self.assertEqual(self.post(h,action).status_code,502)
            self.assertEqual(self.post(h,action).status_code,200)
            self.assertEqual(len(h.calls),2)

    def test_definitive_failure_does_not_generate_again_on_same_action(self):
        with ExitStack() as stack:
            h=self.setup_harness(stack);h.decision['verdict']='UNSUPPORTED';action=str(uuid.uuid4())
            self.assertEqual(self.post(h,action).status_code,422)
            calls=len(h.calls)
            result=self.post(h,action)
            self.assertEqual(result.status_code,409)
            self.assertEqual(result.json()['detail']['code'],'generation_recovery_required')
            self.assertEqual(len(h.calls),calls)


def run_connected(db):
    import io
    import json
    global DB
    DB=db
    output=io.StringIO()
    suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(c) for c in (LeaseTests,ConnectedTests))
    result=unittest.TextTestRunner(stream=output,verbosity=2).run(suite)
    (db.out/'http-tests.log').write_text(output.getvalue(),encoding='utf-8')
    (db.out/'http-result.json').write_text(json.dumps({'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skips':len(result.skipped)},indent=2))
    print(output.getvalue(),flush=True)
    if not result.wasSuccessful():raise AssertionError('Offline singleflight integration failed')
