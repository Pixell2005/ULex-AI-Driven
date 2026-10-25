"""Actual Writing v3 evaluator + installed SDK, synthetic HTTP only."""
import asyncio,copy,json,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,patch
import httpx
import openai
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.core.config import settings
from app.core import evaluation_diagnostics as diag
from app.services import writing_v3 as v3,openai_service as provider
import test_writing_v3 as h
MARKER='SYNTHETIC_PRIVATE_DO_NOT_LOG'

def completion(value):
 return {'id':'offline','object':'chat.completion','created':1,'model':'offline','choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':value if isinstance(value,str) else json.dumps(value)}}]}

class ContractTests(unittest.TestCase):
 def run_case(self,outputs,*,route=False,strict=False,setup_error=None,call_error=None):
  sent=[];clients=[];factory_options=[];trace={'stages':[]};values=iter(outputs);traces=[]
  def transport(request):
   self.assertEqual(request.method,'POST');self.assertEqual(request.url.path,'/v1/chat/completions')
   body=json.loads(request.content);sent.append(copy.deepcopy(body));value=next(values)
   if isinstance(value,Exception):raise value
   if value=='JSON_PRECONDITION':
    value=h.packet() if 'json' in body['messages'][0]['content'].lower() else 400
   if isinstance(value,int):return httpx.Response(value,json={'error':{'message':MARKER,'type':MARKER,'code':MARKER}})
   if value=='SDK_INVALID':return httpx.Response(200,json={'choices':123})
   if value=='SDK_MISSING_CHOICES':return httpx.Response(200,json={'choices':[]})
   from writing_coverage_test_support import candidate_for_request
   return httpx.Response(200,json=completion(candidate_for_request(value,body)))
  def factory(**kwargs):
   factory_options.append({k:kwargs[k] for k in ('max_retries','timeout')})
   if setup_error:raise setup_error
   client=openai.AsyncOpenAI(api_key='offline-synthetic',base_url='https://offline.invalid/v1/',http_client=httpx.AsyncClient(transport=httpx.MockTransport(transport)),max_retries=kwargs['max_retries'],timeout=kwargs['timeout'],_strict_response_validation=strict)
   if call_error:client.chat.completions.create=AsyncMock(side_effect=call_error)
   clients.append(client);return client
  token=diag._current.set(None if route else trace)
  update=None;previous=dict(app.dependency_overrides)
  try:
   with patch.object(provider,'AsyncOpenAI',side_effect=factory),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'APP_ENV','test'),patch.object(diag,'_emit',side_effect=lambda t:traces.append(copy.deepcopy(t))):
    if route:
     app.dependency_overrides[get_current_user]=lambda:h.IDENTITY
     row=dict(id=h.SESSION,student_id=h.USER,material_id=h.envelope()['material_id'],skill='writing',score=None,answers={},cefr_level_at_session=h.envelope()['level'])
     with patch('app.services.writing_ai_first.evaluate',side_effect=v3.evaluate),TestClient(app,raise_server_exceptions=False) as browser,patch('app.core.authorization.supabase_get_one',return_value=h.ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=lambda table,*a,**k:row if table=='practice_sessions' else {'question_text':h.envelope()['question']}),patch('app.services.writing_task.load',return_value=h.envelope()),patch('app.routes.evaluate.supabase_update_one') as update:
      from writing_saved_review_test_support import commit
      update.side_effect=commit(row)
      result=browser.post('/api/ai/evaluate',json={'session_id':h.SESSION,'answer':h.ANSWER})
     trace=traces[0]
    else:
     try:result=asyncio.run(v3.evaluate(h.envelope()['question'],h.ANSWER,'B1',h.envelope()))
     except Exception as error:result=error
  finally:
   diag._current.reset(token);app.dependency_overrides.clear();app.dependency_overrides.update(previous)
   for client in clients:asyncio.run(client.close())
  self.assertTrue(all(o=={'max_retries':0,'timeout':60.0} for o in factory_options))
  self.assertNotIn(MARKER,json.dumps(trace));self.assertNotIn(h.ANSWER,json.dumps(trace))
  return result,trace,sent,update

 def test_serialized_request_explicit_json_instruction(self):
  result,trace,sent,_=self.run_case([h.packet()]);self.assertIsInstance(result,provider.EvaluationResult)
  body=sent[0];self.assertTrue('JSON' in body['messages'][0]['content']);self.assertEqual(body['response_format'],{'type':'json_object'})
  self.assertEqual(body['max_completion_tokens'],8000);self.assertEqual(body['reasoning_effort'],'low');self.assertEqual(body['model'],settings.WRITING_EVALUATION_MODEL)
  self.assertEqual([m['role'] for m in body['messages']],['system','user']);packet=json.loads(body['messages'][1]['content'])
  self.assertEqual(packet['task'],h.task.public(h.envelope()));self.assertEqual(packet['student_answer'],h.ANSWER)
  self.assertIsNone(packet['source_evidence']);self.assertEqual(packet['word_policy'],h.envelope()['word_policy'])
  self.assertEqual(set(body),{'model','messages','response_format','max_completion_tokens','reasoning_effort','store'})

 def test_mock_json_precondition_accepts_current_request(self):
  result,_,sent,_=self.run_case(['JSON_PRECONDITION']);self.assertIsInstance(result,provider.EvaluationResult);self.assertEqual(len(sent),1)

 def test_installed_sdk_http_status_matrix_no_transport_retry(self):
  statuses={400:'WRITING_PROVIDER_HTTP_REJECTION',401:'WRITING_PROVIDER_HTTP_REJECTION',403:'WRITING_PROVIDER_HTTP_REJECTION',404:'WRITING_PROVIDER_HTTP_REJECTION',422:'WRITING_PROVIDER_HTTP_REJECTION',429:'WRITING_PROVIDER_RATE_LIMIT',500:'WRITING_PROVIDER_SERVER_ERROR',502:'WRITING_PROVIDER_SERVER_ERROR',503:'WRITING_PROVIDER_SERVER_ERROR'}
  for status,category in statuses.items():
   with self.subTest(status=status):
    result,trace,sent,_=self.run_case([status]);self.assertIsInstance(result,RuntimeError);self.assertEqual(len(sent),1)
    row=trace['writing_provider_failures'][0];self.assertEqual(row['category'],category);self.assertEqual(row['http_status'],status);self.assertEqual(row['status_class'],str(status//100)+'xx');self.assertTrue(row['response_received']);self.assertEqual(row['attempt'],1)

 def test_installed_sdk_timeout_and_connection_distinct(self):
  for error,category in [(httpx.ReadTimeout(MARKER),'WRITING_PROVIDER_TIMEOUT'),(httpx.ConnectError(MARKER),'WRITING_PROVIDER_CONNECTION')]:
   with self.subTest(category=category):
    result,trace,sent,_=self.run_case([error]);self.assertIsInstance(result,RuntimeError);self.assertEqual(len(sent),1)
    row=trace['writing_provider_failures'][0];self.assertEqual(row['category'],category);self.assertIsNone(row['http_status']);self.assertFalse(row['response_received'])

 def test_sdk_response_validation_is_not_http_rejection(self):
  result,trace,sent,_=self.run_case(['SDK_INVALID'],strict=True);self.assertIsInstance(result,RuntimeError);self.assertEqual(len(sent),1)
  row=trace['writing_provider_failures'][0];self.assertEqual(row['category'],'WRITING_PROVIDER_RESPONSE_ACCESS');self.assertEqual(row['http_status'],200);self.assertTrue(row['response_received'])

 def test_unexpected_sdk_errors_are_safe_infrastructure_failure(self):
  for error in [TypeError(MARKER),ValueError(MARKER),RuntimeError(MARKER)]:
   with self.subTest(kind=type(error).__name__):
    result,trace,sent,_=self.run_case([],call_error=error);self.assertIsInstance(result,RuntimeError);self.assertNotIn(MARKER,str(result));self.assertEqual(sent,[])
    self.assertEqual(trace['writing_provider_failures'][0]['category'],'WRITING_PROVIDER_SDK_LOCAL');self.assertEqual(len(trace['attempts']),1)

 def test_client_setup_failure_has_no_provider_attempt(self):
  result,trace,sent,_=self.run_case([],setup_error=ValueError(MARKER));self.assertIsInstance(result,RuntimeError);self.assertNotIn(MARKER,str(result));self.assertEqual(sent,[])
  row=trace['writing_provider_failures'][0];self.assertEqual(row['boundary'],'CLIENT_SETUP');self.assertEqual(row['category'],'WRITING_PROVIDER_CLIENT_SETUP');self.assertEqual(row['attempt'],0)

 def test_invalid_json_uses_existing_two_attempt_budget(self):
  result,trace,sent,_=self.run_case(['{','{']);self.assertIsInstance(result,v3.AssessmentUncertain);self.assertEqual(len(sent),2);self.assertEqual(len(trace['attempts']),2)
  self.assertEqual(trace['category'],'WRITING_PROVIDER_JSON_INVALID');self.assertEqual(sent[0]['messages'][0],sent[1]['messages'][0])

 def test_invalid_schema_then_valid_keeps_same_contract(self):
  result,trace,sent,_=self.run_case([{},h.packet()]);self.assertIsInstance(result,provider.EvaluationResult);self.assertEqual(len(sent),2);self.assertEqual(trace['category'],'WRITING_SUCCESS')

 def test_route_http_failure_has_no_write_or_private_detail(self):
  result,trace,sent,update=self.run_case([400],route=True);self.assertEqual(result.status_code,502);self.assertEqual(len(sent),1);update.assert_not_called();self.assertNotIn(MARKER,result.text)
  self.assertEqual(trace['writing_provider_failures'][0]['http_status'],400)

 def test_route_timeout_has_no_write(self):
  result,trace,sent,update=self.run_case([httpx.ReadTimeout(MARKER)],route=True);self.assertEqual(result.status_code,502);self.assertEqual(len(sent),1);update.assert_not_called()

 def test_route_client_setup_is_not_assessment_rejection(self):
  result,trace,sent,update=self.run_case([],route=True,setup_error=ValueError(MARKER));self.assertEqual(result.status_code,502);self.assertEqual(sent,[]);update.assert_not_called();self.assertNotIn(MARKER,result.text)

 def test_route_final_uncertainty_still_no_completion(self):
  data=h.packet();data['relevance']['status']='UNCERTAIN'
  result,trace,sent,update=self.run_case([data,data],route=True);self.assertEqual(result.status_code,422);self.assertEqual(len(sent),2);update.assert_not_called()

 def test_sdk_response_access_preserves_two_attempt_rejection(self):
  result,trace,sent,_=self.run_case(['SDK_MISSING_CHOICES','SDK_MISSING_CHOICES'])
  self.assertIsInstance(result,v3.AssessmentUncertain);self.assertEqual(len(sent),2)
  self.assertEqual(len(trace['writing_provider_failures']),2)
  self.assertTrue(all(r['category']=='WRITING_PROVIDER_RESPONSE_ACCESS' and r['boundary']=='RESPONSE_ACCESS' for r in trace['writing_provider_failures']))

 def test_route_unexpected_sdk_local_error_has_no_private_detail_or_write(self):
  result,trace,sent,update=self.run_case([],route=True,call_error=TypeError(MARKER))
  self.assertEqual(result.status_code,502);update.assert_not_called();self.assertNotIn(MARKER,result.text)
  self.assertEqual(trace['writing_provider_failures'][0]['category'],'WRITING_PROVIDER_SDK_LOCAL')

 def test_exact_repair_scope_preserves_other_functions_and_historical_evidence(self):
  import ast,base64,hashlib,zlib
  from writing_v3_test_support import ROOT,EVALUATION_PROVIDER,before_feedback_validation
  for name,item in EVALUATION_PROVIDER['changes'].items():
   current=before_feedback_validation(name,(ROOT/name).read_bytes());previous=zlib.decompress(base64.b64decode(item['before_zlib']))
   self.assertEqual(hashlib.sha256(current).hexdigest(),item['new']);self.assertEqual(hashlib.sha256(previous).hexdigest(),item['old'])
   exclude={'evaluate'} if name.endswith('writing_v3.py') else {'provider_boundary'}
   functions=lambda raw:{n.name:ast.dump(n) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name not in exclude}
   self.assertEqual(functions(current),functions(previous))

 def test_observer_is_allowlisted_bounded_and_fail_open(self):
  from app.core import writing_evaluation_diagnostics as writing
  trace={'stages':[]};token=diag._current.set(trace)
  try:
   error=openai.BadRequestError(MARKER,response=httpx.Response(400,request=httpx.Request('POST','https://offline.invalid')),body={'error':MARKER})
   for _ in range(8):writing.provider_boundary(error,boundary='SDK_REQUEST')
   self.assertEqual(len(trace['writing_provider_failures']),3);self.assertNotIn(MARKER,json.dumps(trace))
   self.assertEqual(set(trace['writing_provider_failures'][0]),{'attempt','boundary','category','http_status','status_class','response_received'})
   writing.provider_boundary(error,boundary=MARKER);self.assertNotIn(MARKER,json.dumps(trace))
  finally:diag._current.reset(token)
  writing.provider_boundary(error,boundary='SDK_REQUEST')

if __name__=='__main__':unittest.main()
