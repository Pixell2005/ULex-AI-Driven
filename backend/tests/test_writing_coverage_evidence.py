"""Coverage quote predicates: actual parser/SDK, synthetic offline responses only."""
import json
import unittest
import ast
from pathlib import Path
from app.services import writing_v3 as v3
from app.core import evaluation_diagnostics as diag, writing_evaluation_diagnostics as writing
import test_writing_v3_feedback_diagnostics as prior

ANSWER=prior.ANSWER
PUBLIC=prior.PUBLIC
MARKER='UNSUPPORTED_COVERAGE_EVIDENCE_SENTINEL'
CASES=[
 ('integer',17,'TYPE_INVALID'),
 ('boolean',True,'TYPE_INVALID'),
 ('list',['synthetic'],'TYPE_INVALID'),
 ('object',{'text':'synthetic'},'TYPE_INVALID'),
 ('empty','','BLANK'),
 ('whitespace',' \t\n','BLANK'),
 ('long_exact_substring',ANSWER[:251],'TOO_LONG'),
 ('unsupported',MARKER,'NOT_EXACT'),
 ('case_changed',ANSWER[:35].upper(),'NOT_EXACT'),
 ('nonadjacent_stitch',ANSWER[:25]+ANSWER[-25:],'NOT_EXACT'),
 ('whitespace_changed',ANSWER[:70].replace(' ','  ',1),'NOT_EXACT'),
 ('punctuation_changed',ANSWER.split('. ')[0]+'!','NOT_EXACT'),
]


def observed(value,*,status='FULFILLED'):
 data=prior.packet();data['coverage'][0].update(status=status,evidence=value)
 trace={'stages':[]};token=diag._current.set(trace);writing.observe(attempt=1)
 obs=writing.FeedbackObservation();obs.decoded()
 try:
  try:result=v3.parse(data,ANSWER,PUBLIC,observation=obs)
  except (ValueError,TypeError,KeyError,IndexError,AttributeError) as error:result=error;obs.record()
  else:obs.record(accepted=True)
 finally:diag._current.reset(token)
 return result,trace['writing_feedback_attempts'][0],trace


class CoverageTests(unittest.TestCase):
 def test_exact_250_character_boundary(self):
  self.assertGreater(len(ANSWER),251)
  result,row,_=observed(ANSWER[:250]);self.assertIsInstance(result,dict)
  self.assertEqual(row['reason_code'],'ACCEPTED')
  self.assertNotIn('subreason_code',row)

 def test_nonempty_exact_substring_need_not_be_full_sentence(self):
  result,_,_=observed('campus');self.assertIsInstance(result,dict)
  # Existing authority is an exact substring, not a uniqueness/sentence rule.
  self.assertEqual(v3.exact_quote('campus',ANSWER),'campus')

 def test_null_fulfilled_and_partial_rejected_at_missing_not_invalid(self):
  for status in ('FULFILLED','PARTIALLY_FULFILLED'):
   result,row,_=observed(None,status=status);self.assertIsInstance(result,ValueError)
   self.assertEqual(row['reason_code'],'COVERAGE_EVIDENCE_MISSING');self.assertNotIn('subreason_code',row)

 def test_not_fulfilled_null_valid_with_consistent_content_feedback(self):
  data=prior.packet();data['coverage'][0].update(status='NOT_FULFILLED',evidence=None)
  data['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='TASK_COVERAGE')
  review=v3.parse(data,ANSWER,PUBLIC);self.assertEqual(review['assessment']['coverage'][0]['status'],'NOT_FULFILLED')

 def test_uncertain_null_remains_rejected_without_completion(self):
  result,row,_=observed(None,status='UNCERTAIN');self.assertIsInstance(result,v3.AssessmentUncertain)
  self.assertEqual(row['reason_code'],'COVERAGE_UNCERTAIN')

 def test_nonnull_invalid_evidence_checked_even_for_not_fulfilled_or_uncertain(self):
  for status in ('NOT_FULFILLED','UNCERTAIN'):
   result,row,_=observed(MARKER,status=status);self.assertIsInstance(result,ValueError)
   self.assertEqual(row['reason_code'],'COVERAGE_EVIDENCE_INVALID');self.assertEqual(row['subreason_code'],'COVERAGE_EVIDENCE_NOT_EXACT')

 def test_quote_length_counts_unicode_codepoints_without_normalization(self):
  text='é'*250;self.assertEqual(v3.exact_quote(text,text),text)
  with self.assertRaises(ValueError):v3.exact_quote(text+'é',text+'é')
  with self.assertRaises(ValueError):v3.exact_quote('e\u0301',text)

 def test_requirement_count_order_and_identity_rules_unchanged(self):
  for mutate,reason in [(lambda d:d['coverage'].pop(),'COVERAGE_COUNT_INVALID'),(lambda d:d['coverage'].reverse(),'COVERAGE_ID_INVALID'),(lambda d:d['coverage'][0].update(id='unknown'),'COVERAGE_ID_INVALID')]:
   data=prior.packet();mutate(data);result,row=prior.BoundaryTests().observed(data)
   self.assertIsInstance(result,ValueError);self.assertEqual(row['reason_code'],reason)

 def test_successful_parser_output_is_identical_without_observer(self):
  data=prior.packet();result,_,_=observed(data['coverage'][0]['evidence'])
  self.assertEqual(result,v3.parse(data,ANSWER,PUBLIC))

 def test_broken_subreason_observer_cannot_change_validation(self):
  class Broken:
   def mark(self,*args):pass
   def coverage_evidence_failure(self,*args):raise RuntimeError(MARKER)
  data=prior.packet();data['coverage'][0]['evidence']=MARKER
  with self.assertRaisesRegex(ValueError,'^Invalid Writing observation quote[.]$'):
   v3.parse(data,ANSWER,PUBLIC,observation=Broken())

 def test_coverage_subreason_does_not_leak_to_other_sections(self):
  trace={'stages':[]};token=diag._current.set(trace);writing.observe(attempt=1)
  try:
   obs=writing.FeedbackObservation();obs.decoded();obs.mark('COVERAGE_EVIDENCE_INVALID');obs.coverage_evidence_failure(MARKER,ANSWER)
   obs.mark('RELEVANCE_EVIDENCE_INVALID');obs.record()
  finally:diag._current.reset(token)
  self.assertNotIn('subreason_code',trace['writing_feedback_attempts'][0])

 def test_first_failing_predicate_order_is_preserved(self):
  for value,expected in [(' '*251,'BLANK'),(MARKER*20,'TOO_LONG')]:
   _,row,_=observed(value);self.assertEqual(row['subreason_code'],'COVERAGE_EVIDENCE_'+expected)

 def test_all_v3_acceptance_and_prompt_ast_preserved(self):
  from writing_v3_test_support import before_coverage_evidence,before_coverage_length
  name='backend/app/services/writing_v3.py';raw=(Path(__file__).resolve().parents[2]/name).read_bytes()
  raw=before_coverage_length(name,raw)
  old=ast.parse(before_coverage_evidence(name,raw));current=ast.parse(raw)
  class RemoveObservationWrapper(ast.NodeTransformer):
   def visit_Try(self,node):
    if (len(node.body)==1 and isinstance(node.body[0],ast.Expr)
        and isinstance(node.body[0].value,ast.Call) and isinstance(node.body[0].value.func,ast.Name)
        and node.body[0].value.func.id=='exact_quote'):
     return node.body[0]
    return self.generic_visit(node)
  self.assertEqual(ast.dump(RemoveObservationWrapper().visit(current)),ast.dump(old))


def negative_control(value,suffix):
 def test(self):
  result,row,trace=observed(value);self.assertIsInstance(result,ValueError)
  self.assertEqual(str(result),'Invalid Writing observation quote.')
  self.assertEqual(row['reason_code'],'COVERAGE_EVIDENCE_INVALID')
  self.assertEqual(row['subreason_code'],'COVERAGE_EVIDENCE_'+suffix)
  self.assertEqual(row['checkpoint'],'EVIDENCE_VALIDATE');self.assertEqual(row['field'],'coverage.evidence')
  self.assertTrue(row['json_decoded']);self.assertIsNone(row['schema_validated'])
  self.assertFalse(row['assessment_validated']);self.assertFalse(row['persistence_reached'])
  self.assertNotIn(ANSWER,json.dumps(trace));self.assertNotIn(MARKER,json.dumps(trace))
 return test
for name,value,suffix in CASES:setattr(CoverageTests,'test_reject_'+name,negative_control(value,suffix))


class SDKCoverageTests(unittest.TestCase):
 def test_installed_sdk_positive_actual_contract(self):
  result,trace,sent,_=prior.SDKAndRouteTests().run_sdk([prior.packet()])
  self.assertEqual(result.review['version'],3);self.assertEqual(len(sent),1)
  self.assertTrue(trace['writing_feedback_attempts'][0]['assessment_validated'])

 def test_each_predicate_repaired_within_existing_second_attempt(self):
  for _,value,suffix in (CASES[0],CASES[4],CASES[6],CASES[7]):
   with self.subTest(predicate=suffix):
    bad=prior.packet();bad['coverage'][0]['evidence']=value
    result,trace,sent,_=prior.SDKAndRouteTests().run_sdk([bad,prior.packet()])
    self.assertEqual(result.review['version'],3);self.assertEqual(len(sent),2)
    # Raw quote fields are now invalid wire input, before durable quote parsing.
    self.assertEqual(trace['writing_feedback_attempts'][0]['reason_code'],'COVERAGE_EVIDENCE_ID_MISSING')
    self.assertNotIn('subreason_code',trace['writing_feedback_attempts'][0])
    self.assertEqual(trace['writing_feedback_attempts'][1]['reason_code'],'ACCEPTED')
    repair=sent[1]['messages'][-1]['content']
    from app.services import writing_coverage_evidence as evidence
    expected=evidence.provider_contract(v3.CONTRACT)+evidence.CONTRACT+' Repair schema, evidence or assessment consistency using the SAME schema above. Clarify material uncertainty only if supportable; do not invent certainty.'
    self.assertEqual(repair,expected)
    self.assertNotIn(ANSWER,repair);self.assertNotIn(MARKER,repair)

 def test_two_invalid_sdk_responses_never_complete_or_score(self):
  for _,value,suffix in (CASES[0],CASES[4],CASES[6],CASES[7]):
   with self.subTest(predicate=suffix):
    bad=prior.packet();bad['coverage'][0]['evidence']=value
    response,trace,sent,update=prior.SDKAndRouteTests().run_sdk([bad,bad],route=True)
    self.assertEqual(response.status_code,422);update.assert_not_called();self.assertEqual(len(sent),2)
    rows=trace['writing_feedback_attempts'];self.assertEqual(len(rows),2)
    self.assertTrue(all(r['reason_code']=='COVERAGE_EVIDENCE_ID_MISSING' and not r['assessment_validated'] and not r['persistence_reached'] for r in rows))

 def test_existing_prompt_contains_exact_quote_bound_and_status_authority(self):
  _,_,sent,_=prior.SDKAndRouteTests().run_sdk([prior.packet()]);system=sent[0]['messages'][0]['content']
  for fragment in ('exact <=250-character answer quote','representative evidence_id','Every requirement appears exactly once, in task order','NOT_FULFILLED may have null evidence_id'):
   self.assertIn(fragment,system)
  # Original quote/status authority remains present alongside the separately
  # tested short-selection instruction and TOO_LONG-only repair.


if __name__=='__main__':unittest.main()
