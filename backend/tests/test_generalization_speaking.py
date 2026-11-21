"""Mode/level and semantic-rejection boundaries; all provider verdicts mocked."""
import copy,json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock,patch
from app.services import speaking_generation as generation,speaking_source as source,speaking_task as task
from app.services.exercise_design import LEVELS
from generalization_fixtures import material_source
from test_speaking_s3 import decision,client
import test_speaking_repeat as repeat
from test_speaking_window_reproduction import LONG

class ModeMatrix(unittest.IsolatedAsyncioTestCase):pass

def install(level,mode):
 async def check(self):
  material=repeat.THIN if mode=='PERSONAL_REFLECTION' else material_source('dialogue_roleplay' if mode=='DIALOGUE_RESPONSE' else 'environment')
  packets=[]
  async def dispatch(**kwargs):
   packet=json.loads(kwargs['messages'][1]['content'])
   if 'student_view' in packet:return NS(choices=[NS(message=NS(content=json.dumps(decision())),finish_reason='stop')])
   packets.append(packet);ids=packet['allowed_context_evidence_ids'];primary=next(iter(packet['evidence_catalog']))
   form='SELF_CONTAINED' if mode=='PERSONAL_REFLECTION' else 'CONTEXT_GROUNDED'
   question={'PERSONAL_REFLECTION':'Reflect on a habit you would improve and explain your own reasons.',
    'SCENARIO_ROLEPLAY':'Imagine you join the described activities and explain how you would prepare.',
    'DIALOGUE_RESPONSE':'Respond to the other speaker and explain how you would prepare for the workshop.',
    'CONTEXT_PERSONAL_COMPARISON':'Compare the described preparation with your own approach and explain one difference.',
    'ORAL_SUMMARY':'Summarize how the people prepare for the described activities.'}[mode]
   data=dict(question=question,instruction='Give a connected spoken response with relevant reasons.',evidence_id=primary,
    expected_response_context='The supplied preparation theme and the learner response.',task_mode=mode,context_requirement=form,
    context_evidence_ids=ids[:2] if form=='CONTEXT_GROUNDED' else [])
   return NS(choices=[NS(message=NS(content=json.dumps(data)),finish_reason='stop')])
  call=AsyncMock(side_effect=dispatch)
  with patch.object(generation.provider,'_get_client',return_value=NS(chat=NS(completions=NS(create=call)))):result=await generation.generate(material,level,[],[])
  self.assertEqual(call.await_count,2);self.assertIn(mode,packets[0]['allowed_modes'])
  self.assertEqual(result.speaking_provenance['level'],level)
  self.assertEqual(result.speaking_provenance['task_mode'],mode)
  public=result.speaking_provenance['public_context']
  if mode=='PERSONAL_REFLECTION':self.assertIsNone(public)
  else:self.assertIn(public,material);self.assertLessEqual(len(public),1200)
 setattr(ModeMatrix,'test_'+level+'_'+mode.lower(),check)
for level in LEVELS:
 for mode in ('PERSONAL_REFLECTION','SCENARIO_ROLEPLAY','DIALOGUE_RESPONSE','CONTEXT_PERSONAL_COMPARISON','ORAL_SUMMARY'):install(level,mode)

class BoundaryTests(unittest.TestCase):
 def test_one_to_four_and_five_plus_all_levels(self):
  material=material_source('environment');catalog=source.evidence_catalog(material,observe=False)
  for level in LEVELS:
   for count in (1,2,3,4):self.assertIn(task.visible_context(material,catalog,list(catalog)[:count],next(iter(catalog))),material)
   with self.assertRaises(ValueError):task.visible_context(material,catalog,list(catalog)[:5],next(iter(catalog)))
 def test_widely_separated_required_anchors_do_not_drop_context(self):
  catalog=source.evidence_catalog(LONG,observe=False)
  with self.assertRaises(ValueError):task.visible_context(LONG,catalog,['E1','E7'],'E1')
 def test_no_feasible_window_and_unsuitable_source(self):
  for material in ['', 'Teacher note: This private answer key is for teachers only.', 'Vocabulary\nRoutine: a habit.']:
   with self.assertRaises(ValueError):source.select_speaking_source(material,[])

class SemanticBoundaryTests(unittest.IsolatedAsyncioTestCase):
 async def test_self_contained_unanswerable_is_not_automatically_accepted(self):
  alternative=copy.deepcopy(repeat.FIRST);alternative['evidence_id']='E2'
  fake,call=client([repeat.FIRST,repeat.NEGATIVE,alternative,repeat.NEGATIVE])
  with patch.object(generation.provider,'_get_client',return_value=fake):
   with self.assertRaises(ValueError):await generation.generate(repeat.THIN,'B1',[],[])
  self.assertEqual(call.await_count,4)

if __name__=='__main__':unittest.main()
