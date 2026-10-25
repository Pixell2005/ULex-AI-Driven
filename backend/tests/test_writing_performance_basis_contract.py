"""Production performance basis contract, safe observations and mock SDK only."""
import asyncio,copy,unittest
from unittest.mock import patch
from app.services import writing_ai_first as ai,openai_service as provider
from test_writing_ai_first import candidate,basis,GOOD
from test_writing_typed_contract import matches
import test_writing_reliability_recovery as recovery
LEVELS=('A1','A2','B1','B2','C1','C2')

class ContractTests(unittest.TestCase):
 def test_policy_states_and_schema_preserve_low_no_issue(self):
  for level in LEVELS:
   for name in ai.legacy.CRITERIA:
    for band in ai.rubric.POLICY['bands']:
     for score in (band['minimum'],band['maximum']):
      for kind in ai.PERFORMANCE_POLICY['kinds']:
       env,cat,d=candidate(level=level);r=d['criteria'][name]
       r.update(score=score,performance_basis=basis(name,env,kind),guidance=None if kind=='DEMONSTRATED_ACHIEVEMENT' else 'Explain one relevant idea using a clear task example.')
       if kind=='OBSERVED_ISSUE':
        r.update(finding='ISSUE_IDENTIFIED',focus=ai.FOCUSES[name][0])
        if name=='grammar':r['correction_unavailable_reason']='NO_SAFE_LOCAL_CORRECTION'
       expected=band['code'] in ai.PERFORMANCE_POLICY['kinds'][kind]['bands']
       self.assertEqual(matches(ai.schema(ai.legacy.task.public(env),cat),d),expected)
       if expected:self.assertEqual(ai.resolve(d,cat,GOOD,ai.legacy.task.public(env))['ai_assessment']['criteria'][name]['score'],score)
       else:
        with self.assertRaises(ai.InvalidAssessment) as err:ai.resolve(d,cat,GOOD,ai.legacy.task.public(env))
        self.assertEqual(err.exception.validation_predicate,'PB_CRITERION_BAND')
 def test_every_performance_predicate_is_observed_at_its_guard(self):
  for name in ai.legacy.CRITERIA:
   env,cat,d=candidate();public=ai.legacy.task.public(env);review=ai.resolve(d,cat,GOOD,public)
   mutations=[('PB_CODE_ALLOWED',lambda r:r['performance_basis'].update(code='UNKNOWN')),
    ('PB_CRITERION_BAND',lambda r:r['performance_basis'].update(code=basis(name,env,'LIMITED_DEMONSTRATION')['code'])),
    ('PB_FINDING_KIND',lambda r:r['performance_basis'].update(code=basis(name,env,'OBSERVED_ISSUE')['code'])),
    ('PB_DERIVED_CONTEXT',lambda r:r['performance_basis'].update(task_expectation='Another task')),
    ('PB_TEXT_REQUIRED',lambda r:r['performance_basis'].update(observation='',task_relation='')),
    ('PB_REASON_TEXT',lambda r:r['performance_basis'].update(observation='Well done',task_relation='Good')),
    ('PB_EXPLANATION_MATCH',lambda r:r.update(explanation='Different explanation'))]
   for predicate,mutate in mutations:
    bad=copy.deepcopy(review);mutate(bad['ai_assessment']['criteria'][name])
    with self.assertRaises(ai.InvalidAssessment) as err:ai.validate(bad)
    details=ai.failure_details(err.exception)
    self.assertEqual((details['reason_code'],details['field'],details['validation_predicate']),('AI_PERFORMANCE_BASIS_INVALID','criteria.'+name,predicate))
    if predicate=='PB_TEXT_REQUIRED':self.assertEqual((details['observation_text_valid'],details['task_relation_text_valid']),(False,False))
    if predicate=='PB_REASON_TEXT':self.assertEqual((details['observation_reason_valid'],details['task_relation_reason_valid']),(False,False))
   bad=copy.deepcopy(d);bad['criteria'][name]['performance_basis']['task_anchor']='R999'
   with self.assertRaises(ai.InvalidAssessment) as err:ai.resolve(bad,cat,GOOD,public)
   self.assertEqual(err.exception.validation_predicate,'PB_TASK_ANCHOR')
  d['criteria']['organization']['performance_basis']['observation']=d['criteria']['grammar']['performance_basis']['observation']
  with self.assertRaises(ai.InvalidAssessment) as err:ai.resolve(d,cat,GOOD,public)
  self.assertEqual((err.exception.field,err.exception.validation_predicate),('assessment','PB_OBSERVATIONS_UNIQUE'))
 def test_guidance_and_focus_schema_only_exclude_existing_invalid_outputs(self):
  for name in ai.legacy.CRITERIA:
   env,cat,d=candidate();public=ai.legacy.task.public(env)
   d['criteria'][name]['guidance']='Practice one sentence.'
   self.assertFalse(matches(ai.schema(public,cat),d))
   with self.assertRaises(ai.InvalidAssessment):ai.resolve(d,cat,GOOD,public)
   d['criteria'][name].update(score=70,finding='ISSUE_IDENTIFIED',performance_basis=basis(name,env,'OBSERVED_ISSUE'))
   if name=='grammar':d['criteria'][name]['correction_unavailable_reason']='NO_SAFE_LOCAL_CORRECTION'
   self.assertFalse(matches(ai.schema(public,cat),d))
   with self.assertRaises(ai.InvalidAssessment):ai.resolve(d,cat,GOOD,public)
 def test_primary_mapping_and_no_redundant_server_field_request(self):
  for level in LEVELS:
   prompt=ai.contract(level)
   for fragment in ('Keep honest scores and findings','only for NO_ISSUE in STRONG/SECURE','only for NO_ISSUE in DEVELOPING/LIMITED/MINIMAL','only for ISSUE_IDENTIFIED','Each criterion needs a different observation','Do not author task_expectation, level_descriptor or explanation'):
    self.assertIn(fragment,prompt)
 def test_schema_oracle_numeric_bounds_and_unknown_keyword_rejection(self):
  for n in (-1,0,79,80,100,101):self.assertEqual(matches({'type':'integer','minimum':0,'maximum':79},n),0<=n<=79)
  with self.assertRaises(AssertionError):matches({'type':'integer','arbitrary':True},1)

class DiagnosticTests(unittest.TestCase):
 def test_observer_only_after_failure_and_failure_is_non_authoritative(self):
  def observer():raise AssertionError('observer failure')
  ai.require(True,performance=observer)
  with self.assertRaises(ai.InvalidAssessment) as err:ai.require(False,'AI_PERFORMANCE_BASIS_INVALID','criteria.organization',predicate='PB_TEXT_REQUIRED',performance=observer)
  self.assertEqual(ai.failure_details(err.exception),dict(reason_code='AI_PERFORMANCE_BASIS_INVALID',field='criteria.organization',validation_predicate='PB_TEXT_REQUIRED'))
 def test_flags_are_exact_allowlisted_booleans_and_unknowns_omitted(self):
  e=ai.InvalidAssessment('AI_PERFORMANCE_BASIS_INVALID','criteria.organization',validation_predicate='PB_TEXT_REQUIRED')
  for flags in ({'observation_text_valid':False},{'observation_text_valid':False,'task_relation_text_valid':'PRIVATE'},{'observation_text_valid':False,'task_relation_text_valid':False,'extra':'PRIVATE'}):
   e.performance_flags=flags;self.assertNotIn('observation_text_valid',ai.failure_details(e))
  e.performance_flags=dict(observation_text_valid=False,task_relation_text_valid=False)
  self.assertFalse(ai.failure_details(e)['observation_text_valid'])
  for field in ('PRIVATE','assessment'):
   e.field=field;self.assertNotIn('observation_text_valid',ai.failure_details(e))
 def test_targeted_retry_and_internal_scope(self):
  for name in ai.legacy.CRITERIA:
   field='criteria.'+name
   for predicate in ai.VALIDATION_PREDICATES[('AI_PERFORMANCE_BASIS_INVALID',field)]:
    e=ai.InvalidAssessment('AI_PERFORMANCE_BASIS_INVALID',field,validation_predicate=predicate)
    self.assertIn('Failed contract check: '+predicate,ai.retry_instruction(e))
    self.assertEqual(ai.internal_performance_failure(e),predicate in ('PB_DERIVED_CONTEXT','PB_EXPLANATION_MATCH'))
   e=ai.InvalidAssessment('AI_PERFORMANCE_BASIS_INVALID',field)
   self.assertNotIn('Failed contract check:',ai.retry_instruction(e));self.assertFalse(ai.internal_performance_failure(e))
  self.assertFalse(ai.internal_performance_failure(ai.InvalidAssessment('AI_PERFORMANCE_BASIS_INVALID','assessment',validation_predicate='PB_DERIVED_CONTEXT')))

class ProviderTests(unittest.IsolatedAsyncioTestCase):
 async def test_proven_server_derived_failures_stop_after_one_call(self):
  original=ai.resolve
  for key in ('task_expectation','level_descriptor','explanation'):
   def corrupt(*a,**kw):
    review=original(*a,**kw);row=review['ai_assessment']['criteria']['organization']
    if key=='explanation':row[key]='Corrupted server concatenation'
    else:row['performance_basis'][key]='Corrupted server-derived field'
    ai.validate(review);return review
   helper=recovery.RecoveryTests()
   with patch.object(provider,'_get_client',recovery.client_factory),patch.object(provider.settings,'OPENAI_MODEL',ai.MODEL),patch.object(ai.catalog_builder,'build',recovery.catalog_fixture),patch.object(ai,'resolve',corrupt):
    status,result,calls,trace=await helper.evaluate(['valid','valid'])
   self.assertEqual((status,len(calls)),('REJECT',1))
   self.assertIn(trace['writing_ai_first_failures'][0]['validation_predicate'],('PB_DERIVED_CONTEXT','PB_EXPLANATION_MATCH'))

if __name__=='__main__':unittest.main()
