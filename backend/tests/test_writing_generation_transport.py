"""Real production wrapper + real SDK with synthetic in-memory HTTP transport."""
import asyncio,copy,json,unittest,socket,ssl
from unittest.mock import patch,AsyncMock
from fastapi.testclient import TestClient
import httpx
from openai import AsyncOpenAI,APIResponseValidationError
from app.main import app
from app.core.auth import get_current_user
from app.core.config import settings
from app.core import generation_diagnostics as diag
from app.services import openai_service as provider
from app.services.pdf_service import PDFExtractionResult
from generation_test_support import safe_rpc
from test_phase16_security import IDENTITY,MATERIAL,SESSION
from writing_source_id_test_support import OFFERED_ID, offered_candidate
from writing_grounding_test_support import is_verifier, verifier_wire
from writing_native_legacy_test_support import legacy_generation_route

SOURCE='Maya grows tomatoes in a shared garden. She waters the plants every morning. The neighbors share tools and discuss their plans. They keep a notebook about plant growth. Each week they compare their observations and choose one improvement.'
CANDIDATE=dict(objective='Describe a garden activity.',requirements=['Explain a reason for your activity.'],source_id=OFFERED_ID)
MARKER='PRIVATE_SYNTHETIC_TRANSPORT_SENTINEL'

class TransportTests(unittest.TestCase):
 def route(self,case,*,profile_level="B1"):
  calls=[];clients=[];traces=[];overrides=dict(app.dependency_overrides)
  def transport(request):
   calls.append(request)
   packet=json.loads(request.content)
   if is_verifier(packet):
    return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(verifier_wire(packet))}}]})
   if case=='connection':raise httpx.ConnectError(MARKER,request=request)
   if case in ('dns','tls'):
    try:raise socket.gaierror(MARKER) if case=='dns' else ssl.SSLError(MARKER)
    except Exception as cause:raise httpx.ConnectError(MARKER,request=request) from cause
   if case=='timeout':raise httpx.ReadTimeout(MARKER,request=request)
   statuses={'authentication':401,'rate_limit':429,'quota':429,'server':503,'provider_request':400}
   if case in statuses:return httpx.Response(statuses[case],json={'error':{'message':MARKER,'type':'synthetic','code':'insufficient_quota' if case=='quota' else 'synthetic'}})
   content='not-json '+MARKER if case=='invalid' or (case=='repair' and len(calls)==1) else json.dumps(offered_candidate(json.loads(request.content),CANDIDATE))
   if case=='invalid_envelope':return httpx.Response(200,json={'choices':[]})
   return httpx.Response(200,json={'id':'synthetic','object':'chat.completion','created':1,'model':'synthetic',
    'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':content}}]})
  def construct(**options):
   if case=='construction':raise TypeError(MARKER)
   c=AsyncOpenAI(**options,base_url='https://synthetic.invalid/v1',http_client=httpx.AsyncClient(transport=httpx.MockTransport(transport)))
   if case=='local_sdk':c.chat.completions.create=AsyncMock(side_effect=TypeError(MARKER))
   if case=='sdk_response_validation':c.chat.completions.create=AsyncMock(side_effect=APIResponseValidationError(httpx.Response(200,request=httpx.Request('POST','https://synthetic.invalid/v1')),body={'private':MARKER}))
   clients.append(c);return c
  def read(table,*a,**kw):return {'id':MATERIAL,'file_url':'synthetic-private.pdf'} if table=='materials' else {'status':'Active','role':'student','cefr_level':profile_level}
  app.dependency_overrides[get_current_user]=lambda:IDENTITY
  try:
   with patch.object(settings,'OPENAI_API_KEY','' if case=='missing_key' else 'synthetic-test-key'),patch.object(settings,'OPENAI_MODEL','synthetic-model'),\
    patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(diag,'_emit',side_effect=lambda v:traces.append(copy.deepcopy(v))),\
    patch('app.routes.ai.supabase_get_one',side_effect=read),patch('app.routes.ai.require_material_access'),patch('app.routes.ai.load_recent_context',return_value=([],[])),\
    patch('app.routes.ai.generation_rpc',side_effect=safe_rpc) as rpc,patch('app.routes.ai.extract_from_private_storage',return_value=PDFExtractionResult(1,'Page 1' if case=='unusable' else SOURCE)),\
    patch.object(provider,'AsyncOpenAI',side_effect=construct),legacy_generation_route(),TestClient(app) as browser:
    response=browser.post('/api/ai/exercise',json={'action_id':SESSION,'material_id':MATERIAL,'skill':'writing','level':'B1'})
   for c in clients:
    self.assertEqual(c.max_retries,0);self.assertEqual(c.timeout,45.0);asyncio.run(c.close())
   self.assertNotIn(MARKER,response.text+json.dumps(traces))
   persisted=[call for call in rpc.call_args_list if call.args[0]=='persist_generated_practice']
   return response,traces[-1],len(calls),persisted
  finally:app.dependency_overrides.clear();app.dependency_overrides.update(overrides)
 def check(self,case,http,category,calls,returned=False):
  response,trace,count,persisted=self.route(case)
  self.assertEqual(response.status_code,http);self.assertEqual(count,calls);self.assertEqual(persisted,[])
  observation=trace['writing_provider_failures'][-1]
  self.assertEqual(observation['category'],category);self.assertEqual(observation['response_received'],returned)
  self.assertEqual(trace['provider_call_count'],1 if calls or case in ('local_sdk','sdk_response_validation') else 0)
  if http==502:self.assertEqual(trace['application_error_code'],'generation_unavailable')
  return observation
 def test_success_uses_wrapper_sdk_and_durable_v3_route(self):
  response,trace,count,persisted=self.route('success');self.assertEqual(response.status_code,200);self.assertEqual(count,2)
  self.assertEqual(len(persisted),1);self.assertEqual(response.json()['writing_task']['version'],1);self.assertEqual(trace['provider_call_count'],2)
 def test_connection(self):self.check('connection',502,'CONNECTION',1)
 def test_dns_connection(self):self.assertEqual(self.check('dns',502,'CONNECTION',1)['connection_kind'],'DNS')
 def test_tls_connection(self):self.assertEqual(self.check('tls',502,'CONNECTION',1)['connection_kind'],'TLS')
 def test_timeout(self):self.check('timeout',502,'TIMEOUT',1)
 def test_authentication(self):self.assertEqual(self.check('authentication',502,'AUTHENTICATION',1,True)['http_status'],401)
 def test_rate_limit(self):self.check('rate_limit',502,'RATE_LIMIT',1,True)
 def test_quota(self):self.check('quota',502,'INSUFFICIENT_QUOTA',1,True)
 def test_server_error(self):self.check('server',502,'PROVIDER_SERVER',1,True)
 def test_provider_http_request_rejection(self):self.check('provider_request',502,'PROVIDER_HTTP',1,True)
 def test_sdk_response_validation_is_not_absent_response(self):self.check('sdk_response_validation',502,'RESPONSE_INVALID',0,True)
 def test_local_sdk_exception_is_not_content_validation(self):self.check('local_sdk',502,'SDK_LOCAL',0)
 def test_client_construction_failure_is_not_content_validation(self):self.check('construction',502,'CLIENT_SETUP',0)
 def test_missing_key_is_not_content_validation(self):self.check('missing_key',502,'CONFIGURATION',0)
 def test_unusable_source_precedes_client_and_http(self):
  response,trace,calls,persisted=self.route('unusable');self.assertEqual(response.status_code,422);self.assertEqual(calls,0);self.assertEqual(trace['provider_call_count'],0);self.assertEqual(persisted,[])
 def test_invalid_json_reserves_verifier_budget_and_stops(self):
  response,trace,count,persisted=self.route('invalid');self.assertEqual(response.status_code,422);self.assertEqual(count,2);self.assertEqual(persisted,[])
  self.assertEqual(trace['provider_call_count'],2);self.assertEqual(len(trace['writing_provider_failures']),2)
  self.assertTrue(all(r['category']=='RESPONSE_INVALID' and r['response_received'] for r in trace['writing_provider_failures']))
 def test_invalid_envelope_reserves_verifier_budget_and_stops(self):
  response,trace,count,persisted=self.route('invalid_envelope');self.assertEqual(response.status_code,422);self.assertEqual(count,2);self.assertEqual(persisted,[])
  self.assertEqual(trace['writing_provider_failures'][-1]['category'],'RESPONSE_INVALID')
 def test_first_invalid_second_valid_no_budget_increase(self):
  response,trace,count,persisted=self.route('repair');self.assertEqual(response.status_code,200);self.assertEqual(count,3);self.assertEqual(len(persisted),1);self.assertEqual(trace['provider_call_count'],3)
