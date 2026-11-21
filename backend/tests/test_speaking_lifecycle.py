"""In-memory owned lifecycle fixtures; no real provider/database access."""
import asyncio
import copy
import json
import threading
import unittest
from unittest.mock import patch, AsyncMock
from types import SimpleNamespace as NS
from fastapi import HTTPException
from app.core.config import settings
from app.services import speaking_lifecycle as life
from app.services import speaking_state as stt
import test_speaking_pending as pending
from test_phase16_security import USER, OTHER, SESSION

MATERIAL=pending.MATERIAL
ACTION='11111111-1111-4111-8111-111111111111'
SECOND='22222222-2222-4222-8222-222222222222'
THIRD='33333333-3333-4333-8333-333333333333'


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.fixture=pending.RecoveryTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.rows=[self.fixture.row];self.writes=[];self.prepares=[];self.scope_lock=threading.Lock()
        self.fixture.stack.enter_context(patch.object(settings,'GENERATION_SINGLE_FLIGHT_ENABLED',True))
        self.fixture.stack.enter_context(patch('app.services.generation_singleflight.generation_rpc',side_effect=self.prepare_rpc))
        self.fixture.stack.enter_context(patch('app.services.speaking_lifecycle.supabase_get_one',side_effect=self.read))
        self.fixture.stack.enter_context(patch('app.services.speaking_lifecycle.supabase_update_one',side_effect=self.write))
        self.fixture.stack.enter_context(patch('app.routes.speaking_pending.supabase_select',side_effect=self.pending_select))

    def prepare_rpc(self,name,params):
        assert name=='prepare_speaking_generation'
        assert params['p_owner']==USER and params['p_material']==MATERIAL
        self.prepares.append(params)
        # Synthetic RPC response for route tests. PostgreSQL exercises the
        # actual transaction, durable state and cross-worker behavior.
        with self.scope_lock:
            action=params['p_action'];expected=params['p_expected']
            rows=[r for r in self.rows if r['material_id']==MATERIAL and r['score'] is None]
            rows.sort(key=lambda r:(r['created_at'],r['id']),reverse=True)
            active=[r for r in rows if not life.abandoned(r)]
            conflict={'version':1,'status':'CONFLICT'}
            if active:
                if not params['p_fresh'] and expected!=active[0]['id']:return conflict
                for row in active:
                    answers=row['answers']|{life.KEY:{'version':1,'state':'ABANDONED','replacement_action':action}}
                    self.write('practice_sessions',{'id':row['id']},{'answers':answers})
            elif rows and life.abandoned(rows[0]):
                if expected and expected!=rows[0]['id']:return conflict
                action=rows[0]['answers'][life.KEY]['replacement_action']
            elif expected:return conflict
            return {'version':1,'status':'READY','action_id':action,'retired':len(active)}

    def select(self,table,params):
        if table!='practice_sessions':return []
        rows=[r for r in self.rows if str(r['student_id'])==USER and str(r['material_id'])==MATERIAL and r['skill']=='speaking']
        if params.get('score')=='is.null':rows=[r for r in rows if r['score'] is None and not life.abandoned(r)]
        rows=sorted(rows,key=lambda r:(r['created_at'],r['id']),reverse=True)
        return copy.deepcopy(rows[int(params.get('offset',0)):int(params.get('offset',0))+int(params['limit'])])

    def read(self,table,filters,*args):return copy.deepcopy(next((r for r in self.rows if r['id']==filters['id']),None))

    def write(self,table,filters,data):
        self.writes.append(filters)
        row=next((r for r in self.rows if r['id']==filters['id']),None)
        if not row or row['score'] is not None or life.abandoned(row):return None
        row.update(copy.deepcopy(data));return copy.deepcopy(row)

    def pending_select(self,table,params):
        if table=='practice_sessions':return self.select(table,params)
        session=params['session_id'][3:]
        actions=self.fixture.actions();actions[0]['session_id']=session;actions[0]['safe_response']['session_id']=session
        return actions

    def post(self,expected=SESSION,action=ACTION):
        return self.fixture.client.post('/api/ai/speaking/start-new/'+MATERIAL,
            json={'expected_session_id':expected,'action_id':action})

    def test_generated_and_transcribed_recovery_get_is_read_only(self):
        self.assertEqual(self.fixture.get().json()['pending']['evaluation_state'],'pending')
        self.rows[0].update(writing_text=None,answers={})
        response=self.fixture.get();self.assertEqual(response.status_code,200)
        self.assertIsNone(response.json()['pending']['transcript'])
        self.assertEqual(response.json()['pending']['evaluation_state'],'generated')
        self.assertEqual(self.writes,[]);self.fixture.provider.assert_not_called()

    def test_no_pending_normal_authorization_no_writes(self):
        self.rows=[];self.assertIsNone(self.fixture.get().json()['pending'])
        self.assertEqual(self.post(None).json()['action_id'],ACTION);self.assertEqual(self.writes,[])

    def test_explicit_start_retires_preserves_receipt_and_replay_is_canonical(self):
        old=copy.deepcopy(self.rows[0]['answers'])
        self.assertEqual(self.post().status_code,200)
        self.assertTrue(life.abandoned(self.rows[0]));self.assertIsNone(self.rows[0]['score'])
        self.assertEqual(self.rows[0]['answers'][stt.KEY],old[stt.KEY])
        self.assertIsNone(self.fixture.get().json()['pending'])
        self.assertEqual(self.post(action=SECOND).json()['action_id'],ACTION)
        self.assertEqual(len(self.writes),1);self.fixture.provider.assert_not_called()

    def test_repeated_start_new_only_latest_remains(self):
        self.post()
        b={**copy.deepcopy(self.fixture.row),'id':SECOND,'created_at':'2026-10-16','answers':{}}
        b.update(writing_text=None);self.rows.append(b)
        self.assertEqual(self.fixture.get().json()['pending']['session_id'],SECOND)
        self.assertEqual(self.post(SECOND,THIRD).status_code,200)
        c={**copy.deepcopy(b),'id':THIRD,'created_at':'2026-10-17','answers':{}}
        self.rows.append(c);self.assertEqual(self.fixture.get().json()['pending']['session_id'],THIRD)
        self.assertEqual(sum(r['score'] is None and not life.abandoned(r) for r in self.rows),1)

    def test_multiple_legacy_all_retired_other_contexts_untouched(self):
        self.rows.extend([{**copy.deepcopy(self.rows[0]),'id':SECOND,'created_at':'2026-10-13'},
                         {**copy.deepcopy(self.rows[0]),'id':THIRD,'material_id':OTHER}])
        self.rows[1]['answers']={stt.KEY:'invalid legacy metadata'}
        self.assertEqual(self.post().status_code,200)
        self.assertTrue(life.abandoned(self.rows[0]));self.assertTrue(life.abandoned(self.rows[1]))
        self.assertFalse(life.abandoned(self.rows[2]))

    def test_foreign_expected_stale_confirmation_completed_and_abandoned(self):
        self.assertEqual(self.post(OTHER).status_code,409);self.assertEqual(self.writes,[])
        self.rows[0]['score']=0;self.assertIsNone(self.fixture.get().json()['pending'])
        self.assertEqual(self.post().status_code,409);self.assertEqual(self.writes,[])

    def test_abandoned_cannot_transcribe_or_evaluate_or_recover_generation(self):
        self.post()
        with self.assertRaises(HTTPException) as caught:stt.require_owner(pending.IDENTITY,self.rows[0])
        self.assertEqual(caught.exception.status_code,409)
        with self.assertRaises(HTTPException):life.require_recoverable(USER,MATERIAL,{'session_id':SESSION})

    def test_failed_cas_never_authorizes_and_does_not_score(self):
        with patch('app.services.generation_singleflight.generation_rpc',return_value={'version':1,'status':'CONFLICT'}):
            self.assertEqual(self.post().status_code,409)
        self.assertFalse(life.abandoned(self.rows[0]));self.assertIsNone(self.rows[0]['score'])
        self.fixture.provider.assert_not_called()

    def test_active_student_material_security_before_writes(self):
        self.fixture.profile['status']='Inactive';self.assertEqual(self.post().status_code,403)
        self.fixture.profile.update(status='Active',role='teacher');self.assertEqual(self.post().status_code,403)
        self.assertEqual(self.writes,[])

    def test_material_lock_serializes_two_tabs(self):
        events=[]
        async def run():
            async def task(number):
                async with life.lock(USER,MATERIAL):
                    events.append(('start',number));await asyncio.sleep(.03);events.append(('end',number))
            await asyncio.gather(task(1),task(2))
        asyncio.run(run());self.assertEqual(events,[('start',1),('end',1),('start',2),('end',2)])

    def test_refresh_read_has_no_lifecycle_write_or_provider(self):
        for _ in range(3):self.assertEqual(self.fixture.get().status_code,200)
        self.assertEqual(self.writes,[]);self.fixture.provider.assert_not_called()

    def test_real_generation_route_single_active_and_durable_action_recovery(self):
        from test_phase16_security import ACTIVE
        from generation_test_support import safe_rpc
        stored={}
        def rpc(name,params):
            if name=='recover_generated_practice':return stored.get(params['p_action'])
            result=safe_rpc(name,params);result['session_id']=SECOND;stored[params['p_action']]=result
            self.rows.append({**copy.deepcopy(self.rows[0]),'id':SECOND,'created_at':'2026-10-16','answers':{},'writing_text':None})
            return result
        def scoped(name,params):
            if name=='prepare_speaking_generation':return self.prepare_rpc(name,params)
            assert name=='coordinate_speaking_generation'
            op=params['p_operation']
            if op=='claim':
                result=stored.get(params['p_action'])
                if result:return {'version':1,'status':'COMPLETED','response':result}
                if any(not life.abandoned(r) for r in self.rows):return {'version':1,'status':'PENDING'}
                return {'version':1,'status':'ACQUIRED','fence':1,'lease_seconds':120}
            if op=='reserve':return {'version':1,'status':'STARTED'}
            assert op=='persist' and params['p_fence']==1
            return rpc('persist_generated_practice',params|params['p_payload']|{'p_skill':'speaking'})
        snapshot=self.fixture.snapshot
        exercise=NS(question=snapshot['task'],instruction=snapshot['instruction'],speaking_provenance=snapshot,
                    passage=None,script=None,questions=[])
        with patch('app.routes.ai.require_material_access'), \
             patch('app.routes.ai.supabase_get_one',side_effect=lambda table,*a,**k:{'id':MATERIAL,'class_id':MATERIAL,'file_url':'private.pdf'} if table=='materials' else {**ACTIVE,'cefr_level':'B1'}), \
             patch('app.routes.ai.generation_rpc',side_effect=rpc), \
             patch('app.services.generation_singleflight.generation_rpc',side_effect=scoped), \
             patch('app.routes.ai.load_recent_context',return_value=([],[])), \
             patch('app.services.writing_pdf.fetch',return_value=b'synthetic PDF'), \
             patch('app.services.speaking_pdf.generate',new_callable=AsyncMock,return_value=exercise) as generate:
            body={'material_id':MATERIAL,'skill':'speaking','level':'B1','action_id':ACTION}
            self.assertEqual(self.fixture.client.post('/api/ai/exercise',json=body).status_code,409)
            generate.assert_not_called()
            self.assertEqual(self.post().status_code,200)
            first=self.fixture.client.post('/api/ai/exercise',json=body)
            self.assertEqual(first.status_code,200,first.text)
            again=self.fixture.client.post('/api/ai/exercise',json=body)
            self.assertEqual(again.json(),first.json());self.assertEqual(generate.await_count,1)
            self.assertEqual(self.fixture.client.post('/api/ai/exercise',json={**body,'action_id':THIRD}).status_code,409)
            self.assertEqual(generate.await_count,1)

    def test_two_concurrent_start_new_requests_share_one_authorization(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda action:self.post(action=action),[ACTION,SECOND]))
        self.assertEqual([r.status_code for r in results],[200,200])
        self.assertEqual(results[0].json()['action_id'],results[1].json()['action_id'])
        self.assertEqual(len(self.writes),1)
