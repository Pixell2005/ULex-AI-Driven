"""Prompt/UI clarification leaves natural-language validation unchanged."""
import copy,unittest
from app.services import writing_ai_first as ai,writing_coverage_evidence as ev
from test_writing_ai_first import candidate,basis,GOOD
from test_writing_typed_contract import matches
import test_writing_ai_first as helpers
LEVELS=('A1','A2','B1','B2','C1','C2')
class CorrectionTests(unittest.TestCase):
 def test_primary_full_excerpt_and_representative_alignment_at_all_levels(self):
  for level in LEVELS:
   prompt=ai.contract(level)
   for phrase in ('complete corrected version of its selected evidence excerpt','Keep all parts that do not need a language correction','do not return only the changed phrase','if none is offered, correct the complete selected excerpt','never invent an ID','not a quota or an exhaustive list of errors','do not add information or change the Student','one representative excerpt need not contain every supporting detail','Correction evidence may differ from criterion evidence'):
    self.assertIn(phrase,prompt)
 def issue(self,answer,original,corrected,level):
  env,cat,d=candidate(answer=answer,level=level);row=d['criteria']['grammar'];span=next(s for s in cat.spans if s.text==original)
  row.update(score=75,finding='ISSUE_IDENTIFIED',focus='GRAMMAR_CONTROL',performance_basis=basis('grammar',env,'OBSERVED_ISSUE'),guidance='Practise the supported construction in a new sentence.',strength=None,correction_unavailable_reason=None,corrections=[dict(evidence_id=span.id,corrected_text=corrected,explanation='Correct this construction while keeping the intended meaning.')])
  return env,cat,d
 def test_complete_corrections_for_varied_constructions_and_levels(self):
  examples=[('She go to the library every Friday.','She goes to the library every Friday.'),('Yesterday we arrive at seven.','Yesterday we arrived at seven.'),('I borrowed book from the library.','I borrowed a book from the library.'),('We discussed about the project after class.','We discussed the project after class.'),('She did not went to the meeting yesterday.','She did not go to the meeting yesterday.'),('😊 The children can learns here because the teacher helps them.','😊 The children can learn here because the teacher helps them.')]
  for level in LEVELS:
   for original,corrected in examples:
    answer=original+' '+GOOD;env,cat,d=self.issue(answer,original,corrected,level)
    self.assertTrue(matches(ai.schema(ai.legacy.task.public(env),cat),d))
    review=ai.resolve(d,cat,answer,ai.legacy.task.public(env));corr=review['ai_assessment']['criteria']['grammar']['corrections'][0]
    self.assertEqual(corr['evidence']['text'],original);self.assertEqual(corr['corrected_text'],corrected)
 def test_phrase_can_be_used_only_with_exact_offered_provenance(self):
  answer='I bought a apple at the market. '+GOOD;env,cat,d=self.issue(answer,'I bought a apple at the market.','I bought an apple at the market.','B1')
  start=answer.index('a apple');span=ev.Span('we_'+'a'*32,start,start+7,'a apple');offered=ev.Catalog(answer,(*cat.spans,span))
  d['criteria']['grammar']['corrections'][0].update(evidence_id=span.id,corrected_text='an apple')
  ai.resolve(d,offered,answer,ai.legacy.task.public(env))
  with self.assertRaises(ValueError):ai.resolve(d,cat,answer,ai.legacy.task.public(env))
 def test_semantic_negative_control_stays_a_known_academic_concern(self):
  original='In the evening, the volunteers waters the garden because less water evaporates then.';answer=original+' '+GOOD
  for fragment in ('the volunteers water the garden','In the morning, the volunteers water the garden because more water evaporates then.','The volunteers water the garden and win a prize.'):
   env,cat,d=self.issue(answer,original,fragment,'A2');review=ai.resolve(d,cat,answer,ai.legacy.task.public(env))
   self.assertEqual(review['ai_assessment']['criteria']['grammar']['corrections'][0]['corrected_text'],fragment)
   # Contract acceptance is NOT semantic approval; no grammar heuristic was added.
 def test_clean_no_issue_is_not_forced_to_have_corrections(self):
  for level in LEVELS:
   env,cat,d=candidate(level=level);review=ai.resolve(d,cat,GOOD,ai.legacy.task.public(env))
   self.assertEqual(review['ai_assessment']['criteria']['grammar']['corrections'],[])
 def test_actual_evaluator_primary_valid_uses_one_call_and_new_prompt(self):
  for level in LEVELS:
   result,calls,_=helpers.SDKTests().run_case(envelope=candidate(level=level)[0])
   self.assertEqual(len(calls),1);self.assertIn('complete corrected version',calls[0]['messages'][0]['content']);self.assertTrue(ai.valid_saved(result.review))
if __name__=='__main__':unittest.main()
