"""Current production adapter -> unchanged academic parser, offline only."""
import asyncio,copy,json,unittest
from dataclasses import replace
from app.services import writing_evaluation_transport as t, writing_v4 as v, writing_v3 as base
from app.services import writing_coverage_evidence as ev
from writing_internal_test_support import internal_wire
import test_writing_v4 as h
from test_writing_v4_derived_explanations import states,fixture
from test_writing_typed_contract import matches

ANSWER=('Prototyping helps developers and stakeholders share ideas about a product. A prototype give them a common way to discuss what the product should do. '
 'It also helps people find problems early and understand their requirements more clearly. However, a prototype can make the product look more complete than it really is. '
 'Customers may thinks it is almost ready and expect the final system too soon. For example, in an imaginary project, a team could show a prototype to customers and discuss their needs before deciding what to develop next. '
 'This example shows how communication through a prototype can support project decisions.')

def packet(answer=h.STRONG,level='B1',case='secure'):
 env,data,codes=h.candidate(answer,level,case);cat=t.build(answer)
 return env,data,cat,internal_wire(data,codes,cat)

def review(env,cat,wire):
 old=t.resolve(wire,cat,cat.answer,base.task.public(env),v.total)
 return v.resolve(old,cat,cat.answer,base.task.public(env))

class AdapterTests(unittest.TestCase):
 def test_252_mode_focus_combinations_still_match_unchanged_validator(self):
  from app.services import writing_development as dev
  answer='I go campus every morning. I study English every day. I study English with friends because practice helps me learn new ideas.'
  accepted=rejected=0
  for name in base.CRITERIA:
   for mode in dev.MODES:
    for focus in (None,*dev.DEVELOPMENT,'INVALID_FOCUS'):
     for example in (None,'PLACEHOLDER','INVALID_EXAMPLE'):
      env,data,cat,wire=packet(answer);row=wire['criteria'][name]
      row.update(mode=mode,development_kind=focus,example_kind=example)
      if mode=='LOCAL_CORRECTION':
       row.update(evidence_id=next(s.id for s in cat.spans if s.text=='I go campus every morning.'),operation=dict(start=5,end=5,replacement='to ',kind='DESTINATION_TO'))
      if name=='content' and mode=='DEVELOPMENTAL_FEEDBACK' and focus=='TASK_COVERAGE':wire['coverage'][0].update(status='NOT_FULFILLED',evidence_id=None)
      expected=(mode=='NO_ISSUE' and focus is None and example is None or mode=='LOCAL_CORRECTION' and name=='grammar' and focus is None and example is None or mode=='DEVELOPMENTAL_FEEDBACK' and focus in dev.DEVELOPMENT and dev.DEVELOPMENT[focus][0]==name and (example is None or example=='PLACEHOLDER' and dev.DEVELOPMENT[focus][4] is not None))
      with self.subTest(name=name,mode=mode,focus=focus,example=example):
       self.assertEqual(matches(t.schema(base.task.public(env),cat),wire),expected)
       if expected:self.assertTrue(v.valid_saved(review(env,cat,wire)));accepted+=1
       else:
        with self.assertRaises(ValueError):review(env,cat,wire)
        rejected+=1
  self.assertEqual((accepted,rejected),(13,239))
 def test_all_fifty_states_preserve_judgment_and_fail_closed_twelve(self):
  accepted=rejected=0
  for state in states():
   env,data,codes,answer,allowed=fixture(state);cat=t.build(answer);wire=internal_wire(data,codes,cat);before=copy.deepcopy(wire)
   with self.subTest(state=state):
    old=t.resolve(wire,cat,answer,base.task.public(env),v.total)
    self.assertEqual(old['score_breakdown'],data['score_breakdown']);self.assertEqual(old['score'],data['score'])
    self.assertEqual([r['mode'] for r in old['criteria']],[r['mode'] for r in data['criteria']])
    if allowed:
     r=review(env,cat,wire);self.assertTrue(v.valid_saved(r));accepted+=1
     self.assertEqual(r['assessment'],base.parse(ev.resolve({k:val for k,val in old.items() if k!='score_explanations'},cat,answer),answer,base.task.public(env))['assessment'])
    else:
     with self.assertRaises(v.InvalidExplanation) as caught:review(env,cat,wire)
     self.assertEqual(caught.exception.reason,'V4_REASON_CONTRADICTION');rejected+=1
    self.assertEqual(wire,before)
  self.assertEqual((accepted,rejected),(38,12))
 def test_schema_is_closed_smaller_and_no_redundant_scores_or_authored_quotes(self):
  env,data,cat,wire=packet();schema=t.schema(base.task.public(env),cat)
  self.assertTrue(matches(schema,wire));self.assertTrue(t.response_format(base.task.public(env),cat)['json_schema']['strict'])
  self.assertEqual(set(schema['properties']),{'transport_version','criteria','coverage','relevance'})
  self.assertEqual(set(schema['$defs']['operation']['properties']),{'start','end','replacement','kind'})
  self.assertNotIn('observation',json.dumps(schema));self.assertNotIn('score_breakdown',json.dumps(schema))
  from app.services.writing_evaluation_contract import schema as old_schema
  self.assertLess(len(json.dumps(schema)),len(json.dumps(old_schema(base.task.public(env),cat))))
 def test_invalid_ids_rejected_across_every_evidence_boundary(self):
  env,data,cat,wire=packet()
  for target in ('content','grammar','vocabulary','organization','relevance','coverage'):
   for key in (None,True,{},'invalid',t.build(cat.answer).spans[0].id):
    bad=copy.deepcopy(wire)
    row=bad['coverage'][0] if target=='coverage' else bad['relevance'] if target=='relevance' else bad['criteria'][target]
    row['evidence_id']=key
    with self.subTest(target=target,key=type(key).__name__),self.assertRaises(ValueError):review(env,cat,bad)
 def test_wrong_version_extra_redundant_fields_and_types_fail_closed(self):
  env,data,cat,wire=packet()
  changes=[lambda w:w.update(transport_version=True),lambda w:w.update(transport_version=2),lambda w:w.update(score=85),
   lambda w:w.update(score_breakdown=data['score_breakdown']),lambda w:w['criteria']['content'].update(observation='fiction'),
   lambda w:w['criteria'].pop('content'),lambda w:w['criteria']['content'].update(score=True),lambda w:w['criteria']['content'].update(score=101),
   lambda w:w['criteria']['organization'].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='MISSING_DETAIL'),
   lambda w:w['criteria']['grammar'].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='ORGANIZATION'),
   lambda w:w['criteria']['content'].update(operation={}),lambda w:w['coverage'][0].update(status='UNCERTAIN')]
  for change in changes:
   bad=copy.deepcopy(wire);change(bad)
   with self.assertRaises(ValueError):review(env,cat,bad)
 def test_unicode_offsets_duplicates_and_catalog_provenance(self):
  answer='Café visitors read every day. A prototype give useful ideas. A prototype give useful ideas.'
  cat=t.build(answer);span=[s for s in cat.spans if s.text=='A prototype give useful ideas.'][-1]
  env,data,_,wire=packet(answer)
  wire['criteria']['grammar'].update(mode='LOCAL_CORRECTION',evidence_id=span.id,operation={'start':12,'end':16,'replacement':'gives','kind':'PRESENT_AGREEMENT'})
  # Same request catalog is required; a freshly built packet cannot carry foreign IDs.
  wire=internal_wire(data,[],cat);wire['criteria']['grammar'].update(mode='LOCAL_CORRECTION',evidence_id=span.id,operation={'start':12,'end':16,'replacement':'gives','kind':'PRESENT_AGREEMENT'})
  old=t.resolve(wire,cat,answer,base.task.public(env),v.total)
  self.assertEqual(old['criteria'][1]['operation']['occurrence'],1)
  self.assertEqual(old['criteria'][1]['operation']['original'],span.text)
  self.assertTrue(v.valid_saved(v.resolve(old,cat,answer,base.task.public(env))))
  corrupt=replace(cat,spans=tuple(replace(s,text='fabricated') if s.id==span.id else s for s in cat.spans))
  with self.assertRaises(ValueError):t.resolve(wire,corrupt,answer,base.task.public(env),v.total)
 def test_approved_101_word_answer_both_real_grammar_patterns(self):
  import hashlib
  self.assertEqual(base.word_count(ANSWER),101)
  self.assertEqual(hashlib.sha256(ANSWER.encode()).hexdigest(),'86447fd614eb08f18e8d5a8deb4adf6af6c95f915ce527cdcf50d37e50c76b2a')
  for sentence,original,replacement,kind in [('A prototype give them a common way to discuss what the product should do.','give','gives','PRESENT_AGREEMENT'),('Customers may thinks it is almost ready and expect the final system too soon.','thinks','think','AUXILIARY_BASE')]:
   env,data,cat,wire=packet(ANSWER);span=next(s for s in cat.spans if s.text==sentence);start=sentence.index(original)
   wire['criteria']['grammar'].update(mode='LOCAL_CORRECTION',evidence_id=span.id,operation=dict(start=start,end=start+len(original),replacement=replacement,kind=kind))
   result=review(env,cat,wire);self.assertIn(replacement,result['criteria_reviews'][1]['correction']);self.assertTrue(v.valid_saved(result))
 def test_cannot_hide_mismatch_in_legacy_parser_or_saved_review(self):
  env,data,cat,wire=packet();old=t.resolve(wire,cat,cat.answer,base.task.public(env),v.total);old['score']=0
  with self.assertRaises(v.InvalidExplanation):v.resolve(old,cat,cat.answer,base.task.public(env))
  saved=review(env,cat,wire);saved['assessment']['score']=0;self.assertFalse(v.valid_saved(saved))
 def test_valid_ids_do_not_establish_semantic_truth(self):
  env,data,cat,wire=packet();wire['coverage'][0]['status']='NOT_FULFILLED';wire['coverage'][0]['evidence_id']=None
  with self.assertRaises(ValueError):review(env,cat,wire)
  # A model can still misjudge actual grammar as NO_ISSUE. Provenance is not a semantic oracle.
  env,data,cat,wire=packet(ANSWER);self.assertTrue(v.valid_saved(review(env,cat,wire)))

class MultiLevelTests(unittest.TestCase):
 def test_all_levels_null_coverage_and_uncertainty(self):
  for level in v.POLICY['levels']:
   env,data,cat,wire=packet(level=level,case='offtopic');self.assertTrue(v.valid_saved(review(env,cat,wire)))
   for mutate in (lambda w:w['relevance'].update(status='UNCERTAIN',evidence_id=None),lambda w:w['criteria']['content'].update(confidence='MATERIAL_UNCERTAINTY')):
    bad=copy.deepcopy(wire);mutate(bad)
    with self.assertRaises(base.AssessmentUncertain):review(env,cat,bad)


class SDK101IntegrationTests(unittest.TestCase):
 def run_route(self,fail=False):
  import httpx,openai
  from unittest.mock import patch
  from fastapi.testclient import TestClient
  from app.main import app
  from app.core.auth import get_current_user
  from app.services import openai_service as provider
  from app.services.learning_review import REVIEW_KEY
  from app.core import evaluation_diagnostics as diag
  env=h.h.create_fixture({'objective':'Discuss the role of communication in prototyping and how it affects product development.',
   'requirements':['Explain how prototyping facilitates communication between developers and stakeholders.',
    'Describe how prototypes can aid in requirements elicitation.',
    'Discuss the potential risks of using prototypes in terms of customer expectations.',
    'Provide an example of how prototyping supports decision making in a project.'],
   'source_id':h.h.OFFERED_ID},'Prototypes help developers and stakeholders discuss requirements. Early examples may appear complete before development is finished. Teams use prototypes to discuss needs and choose the next step.','B1',h.h.IDENTITY_FIELDS)
  _,data,_=h.candidate(ANSWER);data['task_id']=env['action_id'];data['coverage']=[dict(id=r['id'],status='FULFILLED',evidence=ANSWER.split('. ')[0]+'.') for r in env['requirements']]
  calls=[];clients=[];trace={};previous=dict(app.dependency_overrides)
  sentence='A prototype give them a common way to discuss what the product should do.'
  def respond(request):
   sent=json.loads(request.content);calls.append(sent);packet=json.loads(sent['messages'][1]['content'])
   self.assertEqual(packet['student_answer'],ANSWER);self.assertEqual(len(packet['task']['requirements']),4)
   cat=ev.Catalog(ANSWER,tuple(ev.Span(**s) for s in packet['coverage_evidence']));wire=internal_wire(data,[],cat)
   wire['criteria']['grammar'].update(mode='LOCAL_CORRECTION',evidence_id=next(s.id for s in cat.spans if s.text==sentence),operation=dict(start=12,end=16,replacement='gives',kind='PRESENT_AGREEMENT'))
   if fail:wire['criteria']['content']['score']=70
   self.assertEqual(sent['response_format'],t.response_format(base.task.public(env),cat))
   self.assertTrue(matches(sent['response_format']['json_schema']['schema'],wire))
   return httpx.Response(200,json={'id':'offline','object':'chat.completion','created':1,'model':'offline','choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(wire)}}]})
  def client(**kw):
   self.assertEqual(kw,{'max_retries':0,'timeout':60.0})
   c=openai.AsyncOpenAI(api_key='offline-only',base_url='https://offline.invalid/v1/',max_retries=kw['max_retries'],http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)));clients.append(c);return c
  row=dict(id=h.h.SESSION,student_id=h.h.USER,material_id=h.h.MATERIAL,skill='writing',score=None,answers={},cefr_level_at_session='B1')
  token=diag._current.set(trace)
  try:
   app.dependency_overrides[get_current_user]=lambda:h.h.IDENTITY
   with patch('app.services.writing_ai_first.evaluate',side_effect=v.evaluate),TestClient(app,raise_server_exceptions=False) as browser,patch.object(provider,'_get_client',side_effect=client),patch('app.core.authorization.supabase_get_one',return_value=h.h.ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=lambda table,*a,**kw:row if table=='practice_sessions' else {'question_text':env['question']}),patch.object(base.task,'load',return_value=env),patch('app.routes.evaluate.supabase_update_one') as update:
    update.side_effect=lambda **kw:{**row,**kw['data']}
    response=browser.post('/api/ai/evaluate',json={'session_id':h.h.SESSION,'answer':ANSWER})
   if fail:self.assertEqual(response.status_code,422);update.assert_not_called();self.assertEqual(len(calls),2)
   else:
    self.assertEqual(response.status_code,200);self.assertEqual(update.call_count,1);self.assertEqual(len(calls),1)
    saved=update.call_args.kwargs['data'];self.assertEqual(saved['writing_text'],ANSWER);r=saved['answers'][REVIEW_KEY];self.assertTrue(v.valid_saved(r));self.assertEqual(saved['score'],v.total(r['assessment']['score_breakdown']))
    from app.routes.evaluate import get_session_review
    from writing_saved_review_test_support import read
    with patch('app.routes.evaluate._get_profile',return_value=h.h.ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=read({**row,**saved},env)),patch.object(base.task,'load',return_value=env):trusted=asyncio.run(get_session_review(h.h.SESSION,h.h.IDENTITY))
    self.assertEqual(trusted['review'],r);self.assertEqual(v.fields(trusted['review']),v.fields(r))
  finally:
   diag._current.reset(token);app.dependency_overrides.clear();app.dependency_overrides.update(previous)
   for c in clients:asyncio.run(c.close())
 def test_101_word_task_mocked_persistence_and_trusted_history(self):self.run_route()
 def test_101_word_task_invalid_assessment_never_completes(self):self.run_route(True)
