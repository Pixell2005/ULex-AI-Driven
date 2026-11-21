"""Exhaustive 6 x 10 x 4 synthetic contract cells, not real AI accuracy.
Complete generators use explicit mock semantic verdicts. Full route persistence,
media, lifecycle and authorization are covered by the separate regression suite.
"""
import copy
import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock,patch
from generalization_fixtures import DOMAINS,material_source,writing_case
from app.services import openai_service as service,exercise_design as design
from app.services import learning_review as review,speaking_source as source,speaking_task as task
from test_reading_semantic_verifier import verdict
from test_listening_semantics import positive
from test_speaking_s3 import decision,feedback
import test_phase16f1_generation as route_fixtures

SEED=16162026

def envelope(data):return NS(choices=[NS(message=NS(content=json.dumps(data)),finish_reason='stop')])

def candidates(packet,skill,level):
 units=packet['passage_evidence_units'] if skill=='reading' else packet['source_evidence_units']
 def locate(needle):
  return next(u['id'] for u in units if needle in u['text'].lower())
 notes=locate('written notes');quiet=locate('quiet');cause=locate('reduces mistakes');gate=locate('closed until nine')
 sequence=next(u['id'] for u in units if all(word in u['text'].lower() for word in ('review','notes','before')))
 plans={
  'detail':('What helps participants remember important information?','Written notes',notes),
  'main_idea':('Which theme connects the passage as a whole?','Preparing carefully for the described activities',units[0]['id']),
  'vocabulary':("What does 'quiet' mean in this context?",'Having very little noise',quiet),
  'cause_effect':('Why do participants review their notes?','Because careful preparation reduces mistakes',cause),
  'inference':('What can visitors conclude about entering the room at eight?','They must wait outside until nine',gate),
  'sequence':('Which activity happens before work starts?','Reviewing notes',sequence),
  'purpose':('Why do participants keep written notes?','To remember important information',notes),
  'interpretation':('How does preparing notes support the described activities?','Preparation helps people remember information and reduce mistakes',notes),
  'implication':('What does the room opening arrangement imply for early visitors?','They cannot enter before nine',gate),
 }
 rows=[]
 for i,kind in enumerate(design.LEVELS[level][1]):
  q,a,sid=plans[kind]
  evidence={'evidence_ids':[sid],'answer_support':'The cited text explicitly supplies the relevant relationship.'} if skill=='reading' else {'source_id':sid}
  rows.append(dict(question_index=i,question_type=kind,difficulty='standard',question=q,
     options=[a,'An unrelated underwater contest','A trip to an invented distant planet','Replacing every activity with shopping'],correct_index=0,evidence=evidence))
 return {'questions':rows}


class FourSkillMatrix(unittest.IsolatedAsyncioTestCase):
 async def run_cell(self,level,domain,skill):
  material=material_source(domain);packets=[];wire=[];data=None
  async def dispatch(**kwargs):
   nonlocal data
   wire.append(copy.deepcopy(kwargs));name=kwargs.get('response_format',{}).get('json_schema',{}).get('name')
   packet=json.loads(kwargs['messages'][1]['content'])
   if name=='ulex_reading_semantic_verdicts':return envelope({'results':[verdict(i,row['question_type']) for i,row in enumerate(packet['candidates'])]})
   if name=='ulex_listening_semantic_verdicts':return envelope({'results':[positive(i) for i in range(len(packet['candidates']))]})
   if 'candidate_index' in packet and 'student_view' in packet:return envelope(decision())
   packets.append(packet)
   if skill in ('reading','listening'):data=candidates(packet,skill,level)
   elif skill=='writing':
    quote=DOMAINS[domain]['source'].split('. ')[0]
    if not quote.endswith(('.', '!', '?')):quote+='.'
    data={'instruction':'Respond using your own information.','question':writing_case(domain,'NO_ISSUE')[0], 'source_quote':quote}
   else:
    ids=list(packet['evidence_catalog']);grounded=packet['context_grounded_allowed']
    data={'question':'Explain how the people prepare for the activities described in the context.',
      'instruction':'Use the visible information and explain one relevant reason.','evidence_id':ids[0],
      'task_mode':'CONTEXT_EXPLANATION' if grounded else 'PERSONAL_DESCRIPTION',
      'context_requirement':'CONTEXT_GROUNDED' if grounded else 'SELF_CONTAINED',
      'context_evidence_ids':[ids[0]] if grounded else [],'expected_response_context':'The preparation activities in the supplied material.'}
   return envelope(data)
  call=AsyncMock(side_effect=dispatch)
  with patch.object(service,'_get_client',return_value=NS(chat=NS(completions=NS(create=call)))):
   result=await service.generate_exercise(material,level,skill,[],[],action_id=f'{SEED}-{level}-{domain}-{skill}',material_id='synthetic-'+domain)
  self.assertTrue(packets)
  if skill in ('reading','listening'):
   text=result.passage if skill=='reading' else result.script
   self.assertIn(text,material);self.assertEqual(len(result.questions),5)
   self.assertEqual([q.question_type for q in result.questions],design.LEVELS[level][1])
   self.assertTrue(all(q.evidence['source_quote'] in text for q in result.questions))
   rows=[dict(question_index=i,question_text=q.question,options=q.options,correct_index=q.correct_index,reading_passage=text,review_metadata=q.review_metadata) for i,q in enumerate(result.questions)]
   saved=review.objective_review(rows,{str(i):0 for i in range(5)},skill)
   self.assertEqual(saved['correct_count'],5);self.assertIsNotNone(review.stored_review(saved))
   fixture=route_fixtures.RouteTests();fixture.setUp()
   try:
    response,_,update=fixture.evaluate({str(i):0 for i in range(5)},skill,rows=rows)
    self.assertEqual(response.status_code,200);self.assertEqual(response.json()['score'],100)
    self.assertIsNone(update.call_args.kwargs['filters']['score'])
   finally:fixture.tearDown();fixture.doCleanups()
   self.assertLessEqual(call.await_count,3)
  elif skill=='speaking':
   saved=result.speaking_provenance
   self.assertEqual(saved['level'],level)
   self.assertIn(saved['public_context'],material);self.assertLessEqual(len(saved['public_context']),1200)
   self.assertEqual(call.await_count,2)
   transcript=saved['quote'];evaluation=feedback(scores=(80,80,80,80),answer=transcript)
   evaluation.update(feedback='The response addresses the supplied context.',strengths=['Relevant context words.'],improvements=['Keep linking ideas clearly.'],improved_version=transcript)
   for row in evaluation['criteria_reviews']:row['what_was_good']='The response includes words from the supplied context.'
   evaluate_call=AsyncMock(side_effect=[envelope(evaluation),envelope(decision('feedback'))])
   with patch.object(service,'_get_client',return_value=NS(chat=NS(completions=NS(create=evaluate_call)))):
    evaluated=await service.evaluate_speaking(result.question,transcript,level,task.grading_source(saved))
   self.assertEqual(evaluated.score,80);self.assertEqual(evaluate_call.await_count,2)
   self.assertIsNotNone(review.stored_review(evaluated.review))
  else:
   self.assertEqual(result.question,data['question']);self.assertLessEqual(call.await_count,3)
   question,answer,wire_data=writing_case(domain,'NO_ISSUE')
   evaluate_call=AsyncMock(return_value=envelope(wire_data))
   with patch.object(service,'_get_client',return_value=NS(chat=NS(completions=NS(create=evaluate_call)))):
    evaluated=await service.evaluate_writing(question,answer,level)
   self.assertIsNotNone(review.stored_review(evaluated.review));self.assertEqual(evaluate_call.await_count,1)


def install(level,domain,skill):
 async def check(self):await self.run_cell(level,domain,skill)
 setattr(FourSkillMatrix,'test_'+level+'_'+domain+'_'+skill,check)
for level in design.LEVELS:
 for domain in DOMAINS:
  for skill in ('reading','listening','writing','speaking'):install(level,domain,skill)


class AssociationTests(unittest.TestCase):
 def test_history_filters_all_user_material_skill_combinations(self):
  import uuid
  for user in ('user-A','user-B'):
   for domain in DOMAINS:
    for skill in ('reading','listening','writing','speaking'):
     session=str(uuid.uuid5(uuid.NAMESPACE_DNS,user+domain+skill))
     with patch.object(design,'supabase_select',side_effect=[[{'id':session}],[{'question_text':domain+'-'+skill}],[{'score':0}]]) as read:
      questions,scores=design.load_recent_context(user,domain,skill)
     self.assertEqual(questions,[domain+'-'+skill]);self.assertEqual(scores,[0])
     for index in (0,2):
      filters=read.call_args_list[index].args[1]
      self.assertEqual((filters['student_id'],filters['material_id'],filters['skill']),(f'eq.{user}',f'eq.{domain}',f'eq.{skill}'))
 def test_foreign_material_quotes_are_not_reused(self):
  for left,right in zip(DOMAINS,list(DOMAINS)[1:]):
   quote=DOMAINS[left]['source'].split('. ')[0]+'.'
   with self.assertRaises(ValueError):design.parse_exercise({'question':'Write about the selected topic.','instruction':'Respond.','source_quote':quote},'writing','B1',material_source(right),'standard')
 def test_authoritative_generation_level_all_supported_levels(self):
  # Existing real FastAPI route fixture: request C2/other Student cannot override profile.
  fixture=route_fixtures.RouteTests();fixture.setUp()
  try:
   from test_phase16_security import ACTIVE
   for level in design.LEVELS:
    response,ai,rpc,_,_,_=fixture.generation('listening',profile={**ACTIVE,'cefr_level':level})
    self.assertEqual(response.status_code,200);self.assertEqual(response.json()['level'],level)
    self.assertEqual(ai.call_args.kwargs['level'],level)
    self.assertEqual(rpc.call_args.args[1]['p_level'],level)
  finally:fixture.tearDown();fixture.doCleanups()


if __name__=='__main__':unittest.main()
