"""Short coverage selection and bounded TOO_LONG repair; no live providers."""
import ast
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from app.services import writing_v3 as v3
from app.services import writing_coverage_evidence as evidence
from app.services.writing_policy import word_count
import test_writing_v3_feedback_diagnostics as h

ANSWERS=(h.ANSWER,
 'On weekdays, I usually wake up at six and have breakfast with my family. I often walk to campus because it is close to my house. In the morning, I attend classes and write notes in my notebook. After lunch, I study in the library and finish my assignments. In the afternoon, I return home and help prepare dinner. In the evening, I review my lessons and read a short story. I always prepare my clothes and books before I go to bed.',
 "From Monday to Friday, I usually get up early and prepare a simple breakfast. I often take the bus to work because the office is far away. During the morning, I answer messages and organize the day's tasks. At lunchtime, I eat with my colleagues and talk about our plans. In the afternoon, I complete my work before I travel home. In the evening, I cook dinner and spend time with my family. I sometimes listen to music before going to bed.")
GENERIC=evidence.provider_contract(v3.CONTRACT)+evidence.CONTRACT+' Repair schema, evidence or assessment consistency using the SAME schema above. Clarify material uncertainty only if supportable; do not invent certainty.'


def candidate(answer):
 value=h.packet();quote=answer.split('. ')[0]+'.'
 value['relevance']['evidence']=quote
 for row in value['coverage']:row['evidence']=quote
 for row in value['criteria']:row['observation']=quote
 return value


def sdk(outputs,answer=ANSWERS[0],route=False):
 with patch.object(h,'ANSWER',answer):return h.SDKAndRouteTests().run_sdk(outputs,route=route)


def expected_assessment(value,sent):
 result=copy.deepcopy(value);body=json.loads(sent[0]['messages'][1]['content'])
 for row in result['coverage']:
  if row['evidence'] is not None:
   row['evidence']=next(s['text'] for s in body['coverage_evidence'] if row['evidence'] in s['text'])
 return result


class LengthRepairTests(unittest.TestCase):
 def test_initial_instruction_requests_representative_ids_and_full_answer_judgment(self):
  _,_,sent,_=sdk([candidate(ANSWERS[0])]);system=sent[0]['messages'][0]['content']
  for text in ('FULL student_answer','representative','not complete proof','evidence_id','Never mark FULFILLED because an ID exists','All other sections retain their exact-quotation contracts'):
   self.assertTrue(text in system,'Missing fixed short-evidence instruction: '+text)
  self.assertTrue('Do not' in system)

 def test_legacy_quote_transport_is_rejected_before_bounded_id_repair(self):
  answer=ANSWERS[0];bad=candidate(answer);bad['coverage'][0]['evidence']=answer
  _,trace,sent,_=sdk([bad,candidate(answer)]);repair=sent[1]['messages'][-1]['content']
  self.assertEqual(repair,GENERIC)
  self.assertEqual(trace['writing_feedback_attempts'][0]['reason_code'],'COVERAGE_EVIDENCE_ID_MISSING')
  self.assertNotIn('subreason_code',trace['writing_feedback_attempts'][0])
  self.assertEqual(len(sent),2)
  self.assertEqual(len(sent[1]['messages']),3)
  for value in (answer,h.PUBLIC['action_id'],h.PUBLIC['material_id'],h.envelope()['source']['quote']):
   self.assertFalse(value in repair,'Private input echoed into repair')

 def test_three_b1_responses_invalid_length_then_valid_short_selection(self):
  self.assertEqual(len(h.PUBLIC['requirements']),3)
  for answer in ANSWERS:
   with self.subTest(words=word_count(answer)):
    self.assertTrue(80<=word_count(answer)<=120);self.assertGreaterEqual(answer.count('.'),5)
    self.assertGreaterEqual(sum(word in answer.lower().split() for word in ('usually','often','always','sometimes')),2)
    bad=candidate(answer);bad['coverage'][0]['evidence']=answer;before=copy.deepcopy(bad)
    result,trace,sent,_=sdk([bad,candidate(answer)],answer)
    self.assertTrue(bad==before,'Rejected candidate was mutated/truncated')
    self.assertEqual(result.review['version'],3);self.assertEqual(len(sent),2)
    self.assertEqual(sent[1]['messages'][-1]['content'],GENERIC)
    self.assertEqual([r['reason_code'] for r in trace['writing_feedback_attempts']],['COVERAGE_EVIDENCE_ID_MISSING','ACCEPTED'])

 def test_valid_short_quotes_need_one_call_for_all_three_answers(self):
  for answer in ANSWERS:
   good=candidate(answer);self.assertTrue(all(len(r['evidence'])<=120 for r in good['coverage']))
   result,_,sent,_=sdk([good],answer);self.assertEqual(result.review['assessment'],expected_assessment(good,sent));self.assertEqual(len(sent),1)

 def test_target_120_is_not_a_new_acceptance_limit(self):
  for size in (121,250):
   good=candidate(ANSWERS[0]);good['coverage'][0]['evidence']=ANSWERS[0][:size]
   self.assertEqual(v3.parse(good,ANSWERS[0],h.PUBLIC)['assessment'],good)

 def test_short_nonexact_quote_still_rejected_without_completion(self):
  bad=candidate(ANSWERS[0]);bad['coverage'][0]['evidence']='I always commute by rocket.'
  response,trace,sent,update=sdk([bad,bad],route=True)
  self.assertEqual(response.status_code,422);self.assertEqual(len(sent),2);update.assert_not_called()
  self.assertTrue(all(r['reason_code']=='COVERAGE_EVIDENCE_ID_MISSING' for r in trace['writing_feedback_attempts']))

 def test_oversized_evidence_never_truncated_or_completed(self):
  for answer in ANSWERS:
   bad=candidate(answer);bad['coverage'][0]['evidence']=answer
   response,trace,sent,update=sdk([bad,bad],answer,route=True)
   self.assertEqual(response.status_code,422);update.assert_not_called();self.assertEqual(len(sent),2)
   self.assertTrue(all(r['reason_code']=='COVERAGE_EVIDENCE_ID_MISSING' and not r['persistence_reached'] for r in trace['writing_feedback_attempts']))
   self.assertTrue(len(bad['coverage'][0]['evidence'])>250)

 def test_missing_required_evidence_still_rejected(self):
  for status in ('FULFILLED','PARTIALLY_FULFILLED'):
   bad=candidate(ANSWERS[0]);bad['coverage'][0].update(status=status,evidence=None)
   response,trace,sent,update=sdk([bad,bad],route=True)
   self.assertEqual(response.status_code,422);self.assertEqual(len(sent),2);update.assert_not_called()
   self.assertTrue(all(r['reason_code']=='COVERAGE_EVIDENCE_MISSING' for r in trace['writing_feedback_attempts']))

 def test_valid_not_fulfilled_null_and_content_coaching_unchanged(self):
  good=candidate(ANSWERS[0]);good['coverage'][0].update(status='NOT_FULFILLED',evidence=None)
  good['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='TASK_COVERAGE')
  result,_,sent,_=sdk([good]);self.assertEqual(result.review['assessment'],expected_assessment(good,sent));self.assertEqual(len(sent),1)

 def test_coverage_and_semantic_inconsistencies_still_rejected(self):
  for kind in ('uncertainty','content_omission','off_topic_contradiction','wrong_id'):
   bad=candidate(ANSWERS[0])
   if kind=='uncertainty':bad['coverage'][0]['status']='UNCERTAIN'
   elif kind=='content_omission':bad['coverage'][0].update(status='NOT_FULFILLED',evidence=None)
   elif kind=='off_topic_contradiction':bad['relevance']['status']='OFF_TOPIC'
   else:bad['coverage'][0]['id']='unsupported'
   response,_,sent,update=sdk([bad,bad],route=True)
   self.assertEqual(response.status_code,422);self.assertEqual(len(sent),2);update.assert_not_called()

 def test_other_quote_failures_keep_generic_retry(self):
  for value in (17,' ','Not in the answer.'):
   bad=candidate(ANSWERS[0]);bad['coverage'][0]['evidence']=value
   _,_,sent,_=sdk([bad,candidate(ANSWERS[0])]);self.assertEqual(sent[1]['messages'][-1]['content'],GENERIC)

 def test_noncoverage_failure_does_not_receive_length_instruction(self):
  bad=candidate(ANSWERS[0]);bad['relevance']['evidence']=ANSWERS[0]
  _,_,sent,_=sdk([bad,candidate(ANSWERS[0])]);self.assertEqual(sent[1]['messages'][-1]['content'],GENERIC)

 def test_model_schema_tokens_temperature_and_budget_unchanged(self):
  answer=ANSWERS[0];bad=candidate(answer);bad['coverage'][0]['evidence']=answer
  _,_,sent,_=sdk([bad,candidate(answer)])
  from app.core.config import settings
  for body in sent:
   self.assertEqual(set(body),{'model','messages','response_format','max_completion_tokens','reasoning_effort','store'})
   self.assertEqual(body['model'],settings.WRITING_EVALUATION_MODEL);self.assertEqual(body['response_format'],{'type':'json_object'})
   self.assertEqual(body['max_completion_tokens'],8000);self.assertEqual(body['reasoning_effort'],'low');self.assertNotIn('temperature',body)
   self.assertTrue(json.dumps(evidence.provider_schema(v3.SCHEMA)) in body['messages'][0]['content'])
  # SDK harness also asserts max_retries=0 and timeout=60.0 on every setup.

 def test_valid_repair_completes_mocked_route_and_trusted_history(self):
  for answer in ANSWERS:
   value=h.envelope();bad=candidate(answer);bad['coverage'][0]['evidence']=answer
   with patch.object(h.h,'envelope',return_value=value),patch.object(h.h,'ANSWER',answer):
    response,update,call=h.h.RouteTests().run_case([bad,candidate(answer)],value=value)
   self.assertEqual(response.status_code,200);update.assert_called_once();self.assertEqual(call.await_count,2)
   self.assertEqual(response.json()['review']['version'],3);self.assertEqual(response.json()['score'],70)

 def test_all_validation_schema_and_presentation_declarations_preserved(self):
  from writing_v3_test_support import before_coverage_length,before_representative
  name='backend/app/services/writing_v3.py';raw=(Path(__file__).resolve().parents[2]/name).read_bytes()
  old=ast.parse(before_coverage_length(name,raw));current=ast.parse(before_representative(name,raw))
  declarations=lambda t:{n.name:ast.dump(n) for n in t.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name!='evaluate'}
  self.assertEqual(declarations(current),declarations(old))
  assignments=lambda t:{n.targets[0].id:ast.dump(n) for n in t.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
  before=assignments(old);after=assignments(current)
  self.assertEqual(before,{k:v for k,v in after.items() if k in before})
  self.assertEqual(set(after)-set(before),{'COVERAGE_EVIDENCE_CONTRACT','COVERAGE_TOO_LONG_REPAIR'})


if __name__=='__main__':unittest.main()
