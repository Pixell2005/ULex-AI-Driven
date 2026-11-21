"""General A+B primary guidance; unchanged academic envelope, synthetic SDK only."""
import ast,copy,unittest
from pathlib import Path
from unittest.mock import patch
from app.services import writing_ai_first as ai,openai_service as provider
import test_writing_reliability_recovery as recovery
from test_writing_ai_first import candidate,GOOD
import writing_academic_feedback_preservation_support as preservation
LEVELS=('A1','A2','B1','B2','C1','C2')
def previous_contract():
 tree=ast.parse(preservation.previous_bytes())
 node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='contract')
 scope=dict(vars(ai));exec(compile(ast.Module(body=[node],type_ignores=[]),'<approved-previous-contract>','exec'),scope)
 return scope['contract']
class PromptTests(unittest.TestCase):
 def test_four_integrated_clarifications_at_all_levels(self):
  for level in LEVELS:
   prompt=ai.contract(level)
   for phrase in ('Distinguish logical progression and coherence from visible formatting','only when they are actually present in the answer',
    'a single paragraph can organize ideas well','name a concrete feature or decision in the FULL answer','reasonably illustrates it',
    'one representative excerpt need not contain every supporting detail','do not merely say that grammar, vocabulary or organization is important',
    'a stated fact that contradicts the visible context','required information that is missing','when both affect one requirement',
    'hypothetical example or personal opinion','Review Grammar and Vocabulary across the COMPLETE answer',
    'countability, quantity expressions and natural word choice','not a closed checklist or a requirement to find errors'):
    self.assertIn(phrase,prompt)
 def test_no_sample_answers_or_forced_issues(self):
  for level in LEVELS:
   prompt=ai.contract(level)
   for phrase in ('Community Garden','fewer traffic','register by Friday','twenty places','Urban Tree Policy','museum has not measured','prototype give','may thinks'):
    self.assertNotIn(phrase,prompt)
   for phrase in ('otherwise NO_ISSUE remains valid','Do not force an issue, a score penalty or a minimum correction count',
    'not a quota or an exhaustive list of errors','never aim for a sample score','Do not invent an error or force a correction',
    'complete corrected version of its selected evidence excerpt','Keep all parts that do not need a language correction',
    'focus=null, corrections=[]','correction_unavailable_reason=null','equal 25% half-up'):
    self.assertIn(phrase,prompt)
 def test_only_contract_ast_changed_and_new_text_is_not_end_appendix(self):
  from writing_native_pdf_preservation_support import before_native
  before=ast.parse(preservation.previous_bytes());after=ast.parse(before_native(preservation.TARGET,Path(ai.__file__).read_bytes()))
  old=next(n for n in before.body if isinstance(n,ast.FunctionDef) and n.name=='contract')
  new=next(n for n in after.body if isinstance(n,ast.FunctionDef) and n.name=='contract')
  self.assertNotEqual(ast.dump(old),ast.dump(new));after.body[after.body.index(new)]=old
  self.assertEqual(ast.dump(before),ast.dump(after))
  for level in LEVELS:
   old_text=previous_contract()(level);new_text=ai.contract(level)
   self.assertEqual(old_text[old_text.index('All explanations, corrections and feedback'):],new_text[new_text.index('All explanations, corrections and feedback'):])

class SDKTests(unittest.IsolatedAsyncioTestCase):
 async def test_valid_one_call_retry_two_and_terminal_one_at_all_levels(self):
  helper=recovery.RecoveryTests()
  with patch.object(provider,'_get_client',recovery.client_factory),patch.object(provider.settings,'OPENAI_MODEL',ai.MODEL),patch.object(ai.catalog_builder,'build',recovery.catalog_fixture):
   for level in LEVELS:
    env=candidate(level=level,catalog=recovery.BUILD(GOOD))[0]
    for plan,fault,status,count in [(['valid'],None,'ACCEPT',1),(['malformed','valid'],None,'ACCEPT',2),(['malformed','malformed'],None,'REJECT',2),(['valid','valid'],'binding','REJECT',1)]:
     actual,result,calls,trace=await helper.evaluate(plan,level=level,envelope=env,fault=fault)
     self.assertEqual((actual,len(calls)),(status,count))
     self.assertIn('visible formatting',calls[0]['messages'][0]['content'])
     if result:self.assertTrue(ai.valid_saved(result.review));self.assertEqual(result.score,85)
 async def test_existing_review_and_schema_differential_before_after(self):
  helper=recovery.RecoveryTests();old_contract=previous_contract()
  with patch.object(provider,'_get_client',recovery.client_factory),patch.object(provider.settings,'OPENAI_MODEL',ai.MODEL),patch.object(ai.catalog_builder,'build',recovery.catalog_fixture):
   for level in LEVELS:
    env=candidate(level=level,catalog=recovery.BUILD(GOOD))[0]
    current=await helper.evaluate(['valid'],level=level,envelope=env)
    with patch.object(ai,'contract',old_contract):old=await helper.evaluate(['valid'],level=level,envelope=env)
    self.assertEqual(current[1].review,old[1].review)
    # Opaque request-local enum IDs necessarily differ; resolve to the same spans.
    for packet in (current[2][0],old[2][0]):
     self.assertTrue(packet['response_format']['json_schema']['strict'])
     self.assertEqual(packet['model'],'gpt-5.5')
     self.assertEqual(packet['max_completion_tokens'],8000);self.assertEqual(packet['reasoning_effort'],'low');self.assertNotIn('temperature',packet)
    self.assertEqual(len(current[2]),1);self.assertEqual(len(old[2]),1)
if __name__=='__main__':unittest.main()
