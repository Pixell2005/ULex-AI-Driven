from final_stabilization_test_support import historical_inventory
from writing_diag_test_support import historical_writing_file
from outbound_test_support import without_outbound
"""One in-process ASGI app/worker, mocked private reads/provider/persistence only."""
import os
import asyncio
import threading
import httpx
import json
import hashlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,AsyncMock
from collections import OrderedDict
import unittest
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.services.exercise_design import parse_exercise
from test_phase16_security import IDENTITY,ACTIVE,MATERIAL
from test_phase16f1_generation import SOURCE,output
from generation_test_support import attach_review
from generation_test_support import safe_rpc
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[2]

class SequentialWorkerTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.addCleanup(app.dependency_overrides.clear)
        self.client=TestClient(app,raise_server_exceptions=False)
        self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
    def sequence(self,first,second,fail_first=False,connect_failure=False):
        pid=os.getpid();snapshots=[];material_reads=0;workers=[]
        def read(table=None,filters=None,*args,**kwargs):
            nonlocal material_reads
            if table=='materials':
                workers.append((os.getpid(),threading.get_ident(),id(asyncio.get_running_loop())));material_reads+=1
                if connect_failure and material_reads==1:raise httpx.ConnectTimeout('synthetic offline failure')
            return {'id':MATERIAL,'file_url':'private.pdf'} if table=='materials' else {**ACTIVE,'cefr_level':'B1'}
        async def generate(**kwargs):
            skill=kwargs['skill'];exercise=parse_exercise(output(skill),skill,'B1',SOURCE,'standard')
            return attach_review(exercise) if skill=='reading' else exercise
        def transport(name,params):
            result=safe_rpc(name,params)
            if result:result['session_id']=params['p_action'] if 'p_action' in params else str(uuid4())
            return result
        with patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.ai.require_material_access'),patch('app.routes.ai.supabase_get_one',side_effect=read),patch('app.routes.ai.generation_rpc',side_effect=transport) as rpc,patch('app.routes.ai.load_recent_context',return_value=([],[])),patch('app.routes.ai.load_recent_passages',return_value=[]),patch('app.services.reading_variety._snapshots',new_callable=OrderedDict),patch('app.routes.ai.extract_from_private_storage',side_effect=([RuntimeError('synthetic unavailable'),SimpleNamespace(text=SOURCE)] if fail_first else [SimpleNamespace(text=SOURCE),SimpleNamespace(text=SOURCE)])) as pdf,patch('app.routes.ai.generate_exercise',new_callable=AsyncMock,side_effect=generate) as provider,patch('app.services.speaking_lifecycle.prepare_fresh') as preparation:
            for skill in [first,second]:
                response=self.client.post('/api/ai/exercise',json={'action_id':str(uuid4()),'material_id':MATERIAL,'level':'B1','skill':skill})
                snapshots.append({'status':response.status_code,'pdf':pdf.call_count,'provider':provider.await_count,'lifecycle':preparation.call_count})
                self.assertEqual(os.getpid(),pid)
            self.assertEqual(snapshots[0]['status'],500 if connect_failure else 502 if fail_first else 200)
            self.assertEqual(snapshots[1]['status'],200)
            self.assertEqual(pdf.call_count,1 if connect_failure else 2);self.assertEqual(provider.await_count,1 if fail_first or connect_failure else 2)
            self.assertEqual(len(set(workers)),1)  # Same process, thread and event loop; no worker restart.
            preparation.assert_not_called()
            return snapshots
    def test_reading_then_reading_same_worker(self):self.sequence('reading','reading')
    def test_listening_then_listening_same_worker(self):self.sequence('listening','listening')
    def test_reading_then_listening_same_worker(self):self.sequence('reading','listening')
    def test_listening_then_reading_same_worker(self):self.sequence('listening','reading')
    def test_failed_pdf_read_does_not_poison_next_same_worker_request(self):self.sequence('reading','reading',True)
    def test_connect_timeout_does_not_poison_next_same_worker_request(self):self.sequence('reading','reading',connect_failure=True)

class ProductionPreservationTests(unittest.TestCase):
    def test_all_backend_and_unrelated_frontend_bytes_frozen(self):
        before=json.loads((ROOT/'docs/practice-recovery-baseline.json').read_text())
        allowed=set(json.loads((ROOT/'docs/practice-recovery-allowlist.json').read_text()))
        allowed.add('backend/app/core/outbound_transport_diagnostics.py')
        current={p.relative_to(ROOT).as_posix():hashlib.sha256(without_outbound(p.relative_to(ROOT).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts and historical_writing_file(p)}
        current=historical_inventory(current,before)
        changes={name for name,digest in before.items() if current.get(name)!=digest}|set(current).difference(before)
        self.assertFalse(changes-allowed,sorted(changes-allowed))
        self.assertTrue(all(current.get(name)==digest for name,digest in before.items() if name.startswith('backend/') or name.startswith('supabase/')))


class ExistingTransportBehaviorTests(unittest.TestCase):
    def test_rest_connect_timeout_currently_escapes_as_httpx_error(self):
        from app.services import supabase_service as service
        with patch.object(service,'_validate_config'),patch.object(service,'_headers',return_value={}),patch.object(service,'_rest_url',return_value='https://synthetic.invalid/rest/v1/materials'),patch.object(service.httpx,'Client') as factory:
            factory.return_value.__enter__.return_value.get.side_effect=httpx.ConnectTimeout('synthetic offline timeout')
            with self.assertRaises(httpx.ConnectTimeout):service.supabase_get_one('materials',{'id':MATERIAL})
    def test_private_download_connect_timeout_currently_escapes_as_httpx_error(self):
        from app.services import supabase_service as service
        with patch.object(service,'_validate_config'),patch.object(service.settings,'SUPABASE_URL','https://synthetic.invalid'),patch.object(service.settings,'SUPABASE_SERVICE_ROLE_KEY','synthetic-key'),patch.object(service.httpx,'Client') as factory:
            factory.return_value.__enter__.return_value.get.side_effect=httpx.ConnectTimeout('synthetic offline timeout')
            with self.assertRaises(httpx.ConnectTimeout):service.supabase_download_object('materials','synthetic.pdf')
