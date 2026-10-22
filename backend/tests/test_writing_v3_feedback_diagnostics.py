"""Precise v3 validator observations, actual public task with synthetic identities."""
import copy,json,unittest,ast
from pathlib import Path
from unittest.mock import patch
from app.services import writing_v3 as v3,writing_task as task
from app.core import evaluation_diagnostics as diag,writing_evaluation_diagnostics as writing
from app.core.config import settings
import test_writing_v3 as h
import test_writing_v3_provider_contract as sdk
FIXTURE=json.loads(Path(__file__).with_name('writing_v3_feedback_fixture.json').read_text(encoding='utf-8'))
ANSWER=FIXTURE['synthetic_answer'];PUBLIC=FIXTURE['task'];MARKER='PRIVATE_UNLOGGABLE_SENTINEL'

def envelope():
 value=h.create_fixture({'objective':PUBLIC['objective'],'requirements':[r['text'] for r in PUBLIC['requirements']],'source_id':h.OFFERED_ID},h.DOMAINS['daily_routines']['source'],'B1',dict(owner_id=h.USER,material_id=PUBLIC['material_id'],action_id=PUBLIC['action_id']))
 assert task.public(value)==PUBLIC
 return value

def packet():
 quote=ANSWER.split('. ')[0]+'.'
 return dict(version=3,task_id=PUBLIC['action_id'],score=70,score_breakdown={n:70 for n in v3.CRITERIA},relevance=dict(status='ON_TOPIC',evidence=quote),coverage=[dict(id=r['id'],status='FULFILLED',evidence=quote) for r in PUBLIC['requirements']],criteria=[dict(criterion=n,score=70,mode='NO_ISSUE',confidence='SUFFICIENT',observation=quote,operation=None,development_kind=None,example_kind=None) for n in v3.CRITERIA])

def local_packet():
 data=packet();original='I goes to campus every morning.';answer=original+' '+ANSWER
 data['relevance']['evidence']=original
 for row in data['criteria']:row['observation']=original
 data['criteria'][1].update(mode='LOCAL_CORRECTION',operation=dict(original=original,occurrence=0,start=2,end=6,replacement='go',kind='PRESENT_AGREEMENT'))
 return data,answer

CASES=[
 ('TOP_SCHEMA_INVALID',lambda d:d.update(extra=MARKER)),
 ('VERSION_INVALID',lambda d:d.update(version=1)),
 ('TASK_BINDING_INVALID',lambda d:d.update(task_id=MARKER)),
 ('SCORE_INVALID',lambda d:d.update(score=True)),
 ('BREAKDOWN_SCHEMA_INVALID',lambda d:d.update(score_breakdown={})),
 ('BREAKDOWN_SCORE_INVALID',lambda d:d['score_breakdown'].update(grammar=101)),
 ('RELEVANCE_SCHEMA_INVALID',lambda d:d['relevance'].update(status='INVALID')),
 ('RELEVANCE_EVIDENCE_INVALID',lambda d:d['relevance'].update(evidence=MARKER)),
 ('RELEVANCE_UNCERTAIN',lambda d:d['relevance'].update(status='UNCERTAIN')),
 ('RELEVANCE_EVIDENCE_MISSING',lambda d:d['relevance'].update(evidence=None)),
 ('COVERAGE_COUNT_INVALID',lambda d:d.update(coverage=[])),
 ('COVERAGE_SCHEMA_INVALID',lambda d:d['coverage'][0].update(extra=MARKER)),
 ('COVERAGE_ID_INVALID',lambda d:d['coverage'][0].update(id=MARKER)),
 ('COVERAGE_STATUS_INVALID',lambda d:d['coverage'][0].update(status='INVALID')),
 ('COVERAGE_EVIDENCE_INVALID',lambda d:d['coverage'][0].update(evidence=MARKER)),
 ('COVERAGE_UNCERTAIN',lambda d:d['coverage'][0].update(status='UNCERTAIN')),
 ('COVERAGE_EVIDENCE_MISSING',lambda d:d['coverage'][0].update(evidence=None)),
 ('RELEVANCE_COVERAGE_CONTRADICTION',lambda d:d['relevance'].update(status='OFF_TOPIC')),
 ('CRITERIA_COUNT_INVALID',lambda d:d.update(criteria=[])),
 ('CRITERION_SCHEMA_INVALID',lambda d:d['criteria'][0].update(criterion='grammar')),
 ('CRITERION_SCORE_INVALID',lambda d:d['criteria'][1].update(score='70')),
 ('CRITERION_SCORE_MISMATCH',lambda d:d['criteria'][1].update(score=71)),
 ('CRITERION_MODE_INVALID',lambda d:d['criteria'][1].update(mode='INVALID')),
 ('CRITERION_CONFIDENCE_INVALID',lambda d:d['criteria'][1].update(confidence='INVALID')),
 ('CRITERION_UNCERTAIN',lambda d:d['criteria'][1].update(confidence='MATERIAL_UNCERTAINTY')),
 ('CRITERION_EVIDENCE_INVALID',lambda d:d['criteria'][1].update(observation=MARKER)),
 ('OPERATION_SCHEMA_INVALID',lambda d:d['criteria'][1].update(mode='LOCAL_CORRECTION',operation={})),
 ('DEVELOPMENT_FOCUS_INVALID',lambda d:d['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='INVALID')),
 ('DEVELOPMENT_CLAIMS_INVALID',lambda d:d['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='MISSING_DETAIL',operation={})),
 ('REPETITION_EVIDENCE_INVALID',lambda d:d['criteria'][2].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='VOCABULARY_REPETITION',observation='cafeteria')),
 ('DEVELOPMENT_EXAMPLE_INVALID',lambda d:d['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='TASK_COVERAGE',example_kind='PLACEHOLDER')),
 ('NO_ISSUE_FIELDS_INVALID',lambda d:d['criteria'][0].update(development_kind='MISSING_DETAIL')),
 ('CONTENT_COVERAGE_CONTRADICTION',lambda d:d['coverage'][0].update(status='NOT_FULFILLED',evidence=None)),
]

class BoundaryTests(unittest.TestCase):
 def observed(self,data,answer=ANSWER):
  trace={'stages':[]};token=diag._current.set(trace);writing.observe(attempt=1);obs=writing.FeedbackObservation();obs.decoded()
  try:
   try:result=v3.parse(data,answer,PUBLIC,observation=obs)
   except (ValueError,TypeError,KeyError,IndexError,AttributeError) as error:obs.record();result=error
   else:obs.record(accepted=True)
  finally:diag._current.reset(token)
  self.assertNotIn(MARKER,json.dumps(trace));self.assertNotIn(ANSWER,json.dumps(trace))
  return result,trace['writing_feedback_attempts'][0]

 def test_valid_complete_and_no_observer_result_identical(self):
  data=packet();result,row=self.observed(data);self.assertEqual(result,v3.parse(data,ANSWER,PUBLIC));self.assertEqual(row['reason_code'],'ACCEPTED');self.assertTrue(row['schema_validated']);self.assertTrue(row['assessment_validated']);self.assertFalse(row['persistence_reached'])

 def test_local_grammar_valid_and_exact_operation_failure_reasons(self):
  data,answer=local_packet();result,row=self.observed(data,answer);self.assertIsInstance(result,dict)
  for reason,edit in [('OPERATION_OBSERVATION_MISMATCH',lambda d:d['criteria'][1]['operation'].update(original='Different.')),('OPERATION_OFFSET_INVALID',lambda d:d['criteria'][1]['operation'].update(end=999)),('OPERATION_OCCURRENCE_INVALID',lambda d:d['criteria'][1]['operation'].update(occurrence=5)),('OPERATION_PRECONDITION_INVALID',lambda d:d['criteria'][1]['operation'].update(replacement='went'))]:
   with self.subTest(reason=reason):
    bad=copy.deepcopy(data);edit(bad);result,row=self.observed(bad,answer);self.assertIsInstance(result,ValueError);self.assertEqual(row['reason_code'],reason)

 def test_partial_and_off_topic_are_valid_academic_outcomes(self):
  for status,coverage in [('PARTIALLY_ON_TOPIC','PARTIALLY_FULFILLED'),('OFF_TOPIC','NOT_FULFILLED')]:
   data=packet();data['relevance']['status']=status
   for row in data['coverage']:row.update(status=coverage,evidence=None if coverage=='NOT_FULFILLED' else row['evidence'])
   data['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='TASK_COVERAGE')
   result,row=self.observed(data);self.assertIsInstance(result,dict);self.assertEqual(row['reason_code'],'ACCEPTED')

 def test_observer_fail_open_no_text_or_dynamic_field_leak(self):
  trace={'stages':[]};token=diag._current.set(trace);writing.observe(attempt=1)
  try:
   obs=writing.FeedbackObservation();obs.mark(MARKER,MARKER);obs.record();obs.record();self.assertEqual(len(trace['writing_feedback_attempts']),1);self.assertNotIn(MARKER,json.dumps(trace))
  finally:diag._current.reset(token)
  class Broken:
   def mark(self,*a):raise RuntimeError(MARKER)
   def developmental_failure(self,*a):raise RuntimeError(MARKER)
   def operation_failure(self,*a):raise RuntimeError(MARKER)
  self.assertEqual(v3.parse(packet(),ANSWER,PUBLIC,observation=Broken()),v3.parse(packet(),ANSWER,PUBLIC))

 def test_schema_flag_not_claimed_after_early_semantic_rejection(self):
  data=packet();data['relevance']['status']='UNCERTAIN';result,row=self.observed(data)
  self.assertIsNone(row['schema_validated']);self.assertFalse(row['assessment_validated']);self.assertTrue(row['json_decoded'])

 def test_v1_v2_consumers_and_prompt_budget_untouched_by_instrumentation(self):
  import hashlib
  from writing_v3_test_support import before_coverage_length
  raw=(Path(__file__).resolve().parents[1]/'app/services/writing_v3.py').read_bytes()
  raw=before_coverage_length('backend/app/services/writing_v3.py',raw);tree=ast.parse(raw)
  declarations={n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name not in {'parse','evaluate'}}
  fn=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='evaluate')
  request=[ast.dump(n) for n in ast.walk(fn) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in {'system','messages'} for t in n.targets) or isinstance(n,ast.Call) and ((isinstance(n.func,ast.Attribute) and n.func.attr in {'_get_client','create'}) or isinstance(n.func,ast.Name) and n.func.id=='range')]
  self.assertEqual(hashlib.sha256(json.dumps(declarations,sort_keys=True).encode()).hexdigest(),FIXTURE['static_preservation']['other_declarations_sha256'])
  self.assertEqual(hashlib.sha256(json.dumps(request).encode()).hexdigest(),FIXTURE['static_preservation']['request_contract_sha256'])

def boundary_test(reason,edit):
 def test(self):
  data=packet();edit(data);result,row=self.observed(data);self.assertIsInstance(result,(ValueError,TypeError,KeyError,IndexError,AttributeError));self.assertEqual(row['reason_code'],reason)
  self.assertIn(row['field'],writing.FEEDBACK_FIELDS)
 return test
for code,edit in CASES:setattr(BoundaryTests,'test_boundary_'+code.lower(),boundary_test(code,edit))

class SDKAndRouteTests(unittest.TestCase):
 def run_sdk(self,outputs,*,route=False,finish=None):
  value=envelope();original_completion=sdk.completion
  def completion(data):
   result=original_completion(data)
   if finish is not None:result['choices'][0]['finish_reason']=finish
   return result
  with patch.object(h,'envelope',return_value=value),patch.object(h,'ANSWER',ANSWER),patch.object(sdk,'completion',side_effect=completion):return sdk.ContractTests().run_case(outputs,route=route)

 def test_installed_sdk_invalid_json_then_valid_attempts_are_distinct(self):
  result,trace,sent,_=self.run_sdk(['{',packet()]);self.assertEqual(len(sent),2);rows=trace['writing_feedback_attempts'];self.assertEqual([r['reason_code'] for r in rows],['JSON_DECODE_INVALID','ACCEPTED']);self.assertFalse(rows[0]['json_decoded']);self.assertTrue(rows[1]['json_decoded']);self.assertEqual(rows[1]['finish_reason'],'stop')

 def test_two_different_schema_failures_do_not_collapse_in_new_metadata(self):
  first=packet();first['version']=1;second=packet();second['task_id']=MARKER
  result,trace,sent,_=self.run_sdk([first,second]);self.assertIsInstance(result,v3.AssessmentUncertain);self.assertEqual(len(sent),2)
  self.assertEqual([r['reason_code'] for r in trace['writing_feedback_attempts']],['VERSION_INVALID','TASK_BINDING_INVALID'])
  self.assertTrue(all(a['category']=='WRITING_PROVIDER_STRUCTURE_INVALID' for a in trace['attempts']))

 def test_route_invalid_assessment_no_completion(self):
  bad=packet();bad['coverage'][0]['status']='UNCERTAIN'
  result,trace,sent,update=self.run_sdk([bad,bad],route=True);self.assertEqual(result.status_code,422);update.assert_not_called();self.assertEqual(len(sent),2);self.assertTrue(all(not r['persistence_reached'] for r in trace['writing_feedback_attempts']));self.assertEqual(trace['writing_feedback_attempts'][1]['reason_code'],'COVERAGE_UNCERTAIN')

 def test_route_valid_completion_trusted_history_and_real_patch_boundary(self):
  traces=[]
  with patch.object(h,'envelope',return_value=envelope()),patch.object(h,'ANSWER',ANSWER),patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(diag,'_emit',side_effect=lambda t:traces.append(copy.deepcopy(t))):
   result,update,calls=h.RouteTests().run_case([packet()],value=envelope())
  self.assertEqual(result.status_code,200);update.assert_called_once();self.assertEqual(calls.await_count,1);self.assertEqual(result.json()['review']['version'],3)
  rows=next(t['writing_feedback_attempts'] for t in traces if 'writing_feedback_attempts' in t)
  self.assertTrue(rows[0]['persistence_reached']);self.assertEqual(rows[0]['reason_code'],'ACCEPTED')

 def test_finish_reason_enum_is_observational_not_an_acceptance_bypass(self):
  for reason in ['stop','length','content_filter','tool_calls','function_call',MARKER]:
   with self.subTest(reason=reason):
    result,trace,sent,_=self.run_sdk([packet()],finish=reason);row=trace['writing_feedback_attempts'][0];self.assertEqual(row['finish_reason'],reason if reason in writing.FINISH_REASONS else None);self.assertNotIn(MARKER,json.dumps(trace));self.assertIsInstance(result,v3.provider.EvaluationResult if hasattr(v3,'provider') else h.service.EvaluationResult)

if __name__=='__main__':unittest.main()
