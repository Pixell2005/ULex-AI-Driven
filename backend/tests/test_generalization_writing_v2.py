"""Generalization contract matrix and explicit observed gaps, not AI quality proof.
The suite can pass while the acceptance report records reproduced product FAILs.
All provider calls and all database IO are mocked or blocked by the offline runner.
"""
import copy
import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock,patch
from app.services import openai_service as service,exercise_design as design
from app.services import learning_review as review,writing_development as dev
from generalization_fixtures import DOMAINS,FOCUSES,writing_case


def reply(data):return NS(choices=[NS(message=NS(content=json.dumps(data)))])
def fake(data):
 call=AsyncMock(return_value=reply(data));return NS(chat=NS(completions=NS(create=call))),call


class MatrixTests(unittest.IsolatedAsyncioTestCase):pass


def matrix_case(level,domain,mode,focus):
 async def check(self):
  question,answer,data=writing_case(domain,mode,focus);material=DOMAINS[domain]['source']
  quote=material.split('. ')[0]
  if not quote.endswith(('.', '!', '?')):quote+='.'
  generated={'question':question,'instruction':'Use your own information and respond to the task.','source_quote':quote}
  client,call=fake(generated)
  with patch.object(service,'_get_client',return_value=client) as setup:
   exercise=await service.generate_exercise(material,level,'writing',[],[])
  self.assertEqual(exercise.question,question);self.assertEqual(call.await_count,1)
  self.assertEqual(setup.call_args.kwargs,{'max_retries':0,'timeout':45.0})
  prompt=call.await_args.kwargs['messages'];self.assertIn('CEFR '+level,prompt[0]['content'])
  self.assertIn(design.LEVELS[level][0],prompt[0]['content']);self.assertEqual(json.loads(prompt[1]['content'])['skill'],'writing')
  client,call=fake(data)
  with patch.object(service,'_get_client',return_value=client) as setup:
   evaluated=await service.evaluate_writing(exercise.question,answer,level)
  self.assertEqual(call.await_count,1);self.assertEqual(setup.call_args.kwargs,{'max_retries':0,'timeout':60.0})
  self.assertIn('assessing CEFR '+level,call.await_args.kwargs['messages'][0]['content'])
  saved=evaluated.review;self.assertEqual(saved['version'],2);self.assertEqual(saved['task_reference'],question)
  self.assertEqual(saved['answer_word_count'],len(answer.split()));self.assertEqual(evaluated.score,70)
  self.assertEqual(len(saved['criteria_reviews']),4);self.assertEqual(set(evaluated.score_breakdown),set(review.CRITERIA))
  self.assertIsNotNone(review.stored_review(json.loads(json.dumps(saved))))
  if mode=='LOCAL_CORRECTION':self.assertEqual(saved['criteria_reviews'][1]['correction'],DOMAINS[domain]['corrected'])
  if mode=='DEVELOPMENTAL_FEEDBACK':
   row=next(r for r in saved['criteria_reviews'] if r['development_kind']==focus)
   self.assertIsNone(row['correction']);self.assertIsNone(row['improved_example']);self.assertIsNotNone(row['issue'])
  if mode=='NO_ISSUE':self.assertTrue(all(r['issue'] is None for r in saved['criteria_reviews']))
 return check

for level in design.LEVELS:
 for domain in DOMAINS:
  for mode,focus in [('NO_ISSUE',None),('LOCAL_CORRECTION',None)]+[('DEVELOPMENTAL_FEEDBACK',f) for f in FOCUSES]:
   setattr(MatrixTests,'test_'+level+'_'+domain+'_'+(focus or mode).lower(),matrix_case(level,domain,mode,focus))


class NegativeMatrixTests(unittest.TestCase):
 def test_fabricated_developmental_fields_across_all_levels_and_domains(self):
  for level in design.LEVELS:
   for domain in DOMAINS:
    question,answer,data=writing_case(domain,'DEVELOPMENTAL_FEEDBACK','MISSING_DETAIL')
    for field,text in [('correction','I traveled to Paris.'),('issue','You visited Maria.'),('evidence_from_student_answer','I visited Maria.'),
        ('improved_example','I completed a fictional activity.'),('guidance','Replace morning with evening.')]:
     bad=copy.deepcopy(data);bad['criteria_reviews'][0][field]=text
     with self.subTest(level=level,domain=domain,field=field):
      with self.assertRaises(ValueError):review.parse_corrective_feedback(bad,answer,False,structured_writing=True,writing_question=question)
 def test_foreign_material_evidence_and_empty_source_are_rejected(self):
  for domain,d in DOMAINS.items():
   data={'question':'Write about '+d['topic']+'.','instruction':'Respond in English.','source_quote':'A completely absent private island.'}
   with self.assertRaises(ValueError):design.parse_exercise(data,'writing','B1',d['source'],'standard')
   data['source_quote']=''
   with self.assertRaises(ValueError):design.parse_exercise(data,'writing','B1','','standard')
 def test_mode_contradictions_do_not_hide_an_explicit_weakness(self):
  for domain in DOMAINS:
   question,answer,data=writing_case(domain,'DEVELOPMENTAL_FEEDBACK','MISSING_DETAIL')
   data['criteria_reviews'][0]['feedback_mode']='NO_ISSUE'
   with self.assertRaises(ValueError):review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question)
 def test_past_tense_correction_outside_closed_operations_is_rejected(self):
  from test_writing_operations import case,parse
  with self.assertRaises(ValueError):parse(case('I play games yesterday.','I played games yesterday.',old='play',new='played'),'I play games yesterday.')


class ObservedGapTests(unittest.IsolatedAsyncioTestCase):
 async def test_observed_provider_word_target_can_contradict_fixed_ui_target(self):
  material=DOMAINS['daily_routines']['source']
  data={'question':'Describe a morning routine.','instruction':'Write exactly 500 words.',
        'source_quote':material.split('. ')[0]+'.'}
  for level in design.LEVELS:
   client,_=fake(data)
   with patch.object(service,'_get_client',return_value=client):result=await service.generate_exercise(material,level,'writing',[],[])
   # Pre-fix G5 reproduced acceptance; now length wording is server-owned.
   from app.services.writing_policy import instruction
   self.assertEqual(result.instruction,instruction(level))
 async def test_observed_metadata_only_writing_source_can_be_accepted(self):
  data={'question':'Describe your study activities.','instruction':'Write a response.','source_quote':'Page 1'}
  client,_=fake(data)
  with patch.object(service,'_get_client',return_value=client) as setup:
   with self.assertRaises(ValueError):await service.generate_exercise('Page 1','B1','writing',[],[])
  setup.assert_not_called()
 async def test_observed_unrelated_writing_prompt_with_real_quote_is_accepted(self):
  # Acceptance finding G1=FAIL. Reproduction assertions describe actual behavior.
  material=DOMAINS['daily_routines']['source'];data={'question':'Explain how spacecraft dock in orbit.','instruction':'Write in English.','source_quote':material.split('. ')[0]+'.'}
  client,call=fake(data)
  with patch.object(service,'_get_client',return_value=client):result=await service.generate_exercise(material,'A1','writing',[],[])
  self.assertEqual(result.question,data['question']);self.assertEqual(call.await_count,1)
 async def test_observed_unrelated_root_factual_claim_survives_evaluation(self):
  # Acceptance finding G2=FAIL: closed developmental ROWS do not validate root prose.
  question,answer,data=writing_case('academic_subjects','DEVELOPMENTAL_FEEDBACK','MISSING_DETAIL')
  data['feedback']='You visited Paris with Maria and won a competition.'
  client,call=fake(data)
  with patch.object(service,'_get_client',return_value=client):result=await service.evaluate_writing(question,answer,'A1')
  self.assertEqual(result.feedback,data['feedback']);self.assertEqual(call.await_count,1)
 async def test_observed_no_issue_cannot_independently_detect_task_omission(self):
  # Acceptance finding G3=FAIL: structural validation does not detect an unreported weakness.
  _,_,data=writing_case('daily_routines','NO_ISSUE');question='Name two activities and explain a reason for each.';answer='I study English.'
  client,_=fake(data)
  with patch.object(service,'_get_client',return_value=client):result=await service.evaluate_writing(question,answer,'A1')
  self.assertTrue(all(r['feedback_mode']=='NO_ISSUE' for r in result.review['criteria_reviews']))
 async def test_observed_feedback_guidance_does_not_adapt_to_level(self):
  # Acceptance finding G4=FAIL for demonstrated level adaptation of guidance.
  question,answer,data=writing_case('environment','DEVELOPMENTAL_FEEDBACK','IDEA_DEVELOPMENT');observed=[]
  for level in design.LEVELS:
   client,_=fake(data)
   with patch.object(service,'_get_client',return_value=client):result=await service.evaluate_writing(question,answer,level)
   observed.append(result.review['criteria_reviews'][0]['guidance'])
  self.assertEqual(len(set(observed)),len(design.LEVELS))


if __name__=='__main__':unittest.main()
