"""Actual Writing routes + canonical task reader, synthetic auth/DB/SDK only."""
import asyncio,copy,json,uuid,unittest
from unittest.mock import patch
import httpx,openai
from fastapi import FastAPI,Request
from app.routes import evaluate as route
from app.core import authorization
from app.core.auth import AuthenticatedUser,get_current_user
from app.services import writing_ai_first as ai,writing_task as task,writing_coverage_evidence as evidence,openai_service as provider
from app.services import writing_saved_review as saved
from app.services.learning_review import REVIEW_KEY,stored_review
from app.services import evaluation_singleflight
from evaluation_singleflight_test_support import EvaluationRpcFixture
import test_writing_ai_first as fixtures
import test_writing_v3 as old
uid=lambda value:str(uuid.uuid5(uuid.NAMESPACE_URL,'saved-writing-'+value))
clone=copy.deepcopy
class SavedReviewTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  self.owner=old.USER;self.rows={};self.questions={};self.actions={};self.envs={};self.reads=[];self.provider_calls=0;self.writes=0
  self.fault=None;self.write_mode='normal'
  def one(table,filters,columns='*'):
   self.reads.append(table)
   if table=='profiles':return dict(id=filters['id'],role='student',status='Active')
   if table=='practice_sessions':return clone(self.rows.get(filters['id']))
   if table=='exercise_questions':
    if self.fault=='question':raise RuntimeError('synthetic read failure')
    return clone(self.questions.get(filters['session_id']))
   raise AssertionError('unexpected read')
  def select(table,params):
   self.reads.append(table);self.assertEqual(table,'practice_generation_actions')
   if self.fault=='action':raise RuntimeError('synthetic read failure')
   return clone(self.actions.get(params['session_id'][3:],[]))
  def update(table,filters,data):
   self.assertEqual(table,'practice_sessions');row=self.rows.get(filters['id'])
   if self.write_mode=='fail':raise RuntimeError('synthetic write failure')
   if not row or row['score'] is not None or filters['student_id']!=row['student_id']:return None
   self.assertIsNone(filters['score'])
   if self.write_mode=='unconfirmed':return {'id':row['id']}
   row.update(clone(data));self.writes+=1
   if self.write_mode=='ack_lost':raise RuntimeError('synthetic lost acknowledgement')
   if self.write_mode=='mismatch':row['score']=1
   return {'id':row['id']} if self.write_mode=='partial' else clone(row)
  async def reply(request):
   self.provider_calls+=1;sent=json.loads(request.content);ctx=json.loads(sent['messages'][1]['content'])
   env=self.envs[ctx['task']['action_id']]
   from app.services.writing_pdf import evaluation_context
   self.assertEqual(ctx['task'],task.public(env));self.assertEqual(ctx['source_evidence'],evaluation_context(env))
   cat=evidence.Catalog(ctx['student_answer'],tuple(evidence.Span(**s) for s in ctx['answer_evidence']))
   _,_,data=fixtures.candidate(answer=ctx['student_answer'],envelope=env,catalog=cat)
   from writing_structured_test_support import packet
   data=packet(data,cat)
   await asyncio.sleep(.005)
   return httpx.Response(200,json=dict(id='synthetic',object='chat.completion',created=0,model=ai.MODEL,choices=[dict(index=0,finish_reason='stop',message=dict(role='assistant',content=json.dumps(data)))]))
  self.sdk=openai.AsyncOpenAI(api_key='offline-placeholder',max_retries=0,http_client=httpx.AsyncClient(transport=httpx.MockTransport(reply)))
  app=FastAPI();app.include_router(route.router)
  async def auth(request:Request):return AuthenticatedUser(request.headers.get('x-synthetic-owner',self.owner),None)
  app.dependency_overrides[get_current_user]=auth
  self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app,raise_app_exceptions=False),base_url='https://offline.invalid')
  for p in (patch.object(route,'supabase_get_one',one),patch.object(route,'supabase_select',select),patch.object(route,'supabase_update_one',update),patch.object(task,'supabase_select',select),patch.object(authorization,'supabase_get_one',one),patch.object(provider,'_get_client',lambda **kw:self.sdk),patch.object(evaluation_singleflight,'rpc',EvaluationRpcFixture())):
   p.start();self.addCleanup(p.stop)
 async def asyncTearDown(self):await self.client.aclose();await self.sdk.close()
 def make(self,label,answer=fixtures.GOOD,complete=True,zero=False):
  identity=dict(owner_id=self.owner,material_id=uid(label+'material'),action_id=uid(label+'action'))
  env=old.create_fixture(dict(objective='Describe study activities throughout a day.',requirements=['Describe study activities and their order.'],source_id=old.OFFERED_ID),
    'Students attend classes, discuss their notes, finish assignments and read in the evening. Discussion helps learning.', 'B1',identity)
  sid=uid(label+'session');self.envs[env['action_id']]=env
  row=dict(id=sid,student_id=self.owner,material_id=env['material_id'],skill='writing',cefr_level_at_session='B1',score=None,writing_text=None,score_breakdown=None,answers={},feedback=None,strengths=None,improvements=None)
  self.rows[sid]=row;self.questions[sid]=dict(id=uid(label+'question'),question_text=env['question'])
  self.actions[sid]=[dict(action_id=env['action_id'],owner_id=self.owner,session_id=sid,material_id=env['material_id'],skill='writing',cefr_level='B1',safe_response=dict(session_id=sid,material_id=env['material_id'],skill='writing',level='B1',question=env['question'],instruction=task.encode(env)))]
  if complete:
   _,cat,data=fixtures.candidate(answer=answer,envelope=env,weak=zero)
   if zero:
    for r in data['criteria'].values():r['score']=0
   review=ai.resolve(data,cat,answer,task.public(env));row.update(score=review['ai_assessment']['score'],writing_text=answer.strip(),answers={REVIEW_KEY:review},**ai.fields(review))
  return sid,env
 async def get(self,sid,**kw):return await self.client.get('/api/ai/review/'+sid,**kw)
 async def post(self,sid,answer=fixtures.GOOD,**kw):return await self.client.post('/api/ai/evaluate',json=dict(session_id=sid,answer=answer),**kw)
 def basic(self,response,score,temporary=False):
  self.assertEqual(response.status_code,200,response.text);d=response.json()
  self.assertEqual(d['score'],score);self.assertIsNone(d['review']);self.assertIsNone(d['score_breakdown'])
  self.assertEqual(d['strengths'],[]);self.assertEqual(d['improvements'],[])
  self.assertEqual(d['feedback'],saved.TEMPORARY if temporary else saved.UNAVAILABLE)
 async def test_valid_fresh_committed_result_get_and_recovery_share_projection(self):
  sid,env=self.make('fresh',complete=False);p=await self.post(sid)
  self.assertEqual(p.status_code,200,p.text);self.assertEqual(self.provider_calls,1);self.assertEqual(self.writes,1)
  self.assertEqual(self.reads.count('exercise_questions'),1);self.assertEqual(self.reads.count('practice_generation_actions'),1)
  g=await self.get(sid);r=await self.post(sid)
  self.assertEqual(p.json()['review'],g.json()['review']);self.assertEqual(p.json()['review'],r.json()['review'])
  self.assertEqual(self.provider_calls,1);self.assertEqual(self.writes,1)
 async def test_eight_independent_mismatches_get_post_basic_only(self):
  for variant in ('answer','total','breakdown','level','material','task','action','foreign'):
   sid,env=self.make(variant);row=self.rows[sid]
   if variant=='answer':row['writing_text']=fixtures.GOOD.replace('usually','often')
   elif variant=='total':row['score']=1
   elif variant=='breakdown':row['score_breakdown']['grammar']=1
   elif variant=='level':row['cefr_level_at_session']='C2'
   elif variant=='material':row['material_id']=uid('foreign-material')
   elif variant=='action':row['answers'][REVIEW_KEY]['task']['action_id']=uid('stale-action')
   elif variant=='task':
    changed=clone(env);changed['objective']='Explain another learning task.';changed['question']=task.render(changed['objective'],changed['requirements'])
    self.questions[sid]['question_text']=changed['question'];self.actions[sid][0]['safe_response'].update(question=changed['question'],instruction=task.encode(changed))
   else:
    other,_=self.make('other-review',answer=fixtures.GOOD+' This is another synthetic answer.')
    row['answers'][REVIEW_KEY]=clone(self.rows[other]['answers'][REVIEW_KEY])
   self.assertTrue(ai.valid_saved(row['answers'][REVIEW_KEY]))
   for response in (await self.get(sid),await self.post(sid,row['writing_text'])):self.basic(response,row['score'])
  self.assertEqual(self.provider_calls,0);self.assertEqual(self.writes,0)
 async def test_outer_whitespace_unicode_repeated_text_and_offsets_unchanged(self):
  answer=' \n😊 I read the same note. I read the same note. '+fixtures.GOOD+'\t\n'
  sid,_=self.make('unicode',answer,complete=False);p=await self.post(sid,answer)
  self.assertEqual(p.status_code,200,p.text);review=p.json()['review'];self.assertEqual(review['answer_text'],answer)
  g=await self.get(sid);r=await self.post(sid,answer.strip());self.assertEqual(g.json()['review'],review);self.assertEqual(r.json()['review'],review)
  for row in review['ai_assessment']['criteria'].values():
   s=row['evidence'];self.assertEqual(answer[s['start']:s['end']],s['text'])
  self.rows[sid]['writing_text']=answer.strip().replace('same note','same  note',1)
  self.basic(await self.get(sid),85)
 async def test_missing_authority_get_post_parity_and_different_answer_conflict(self):
  for what in ('question','action'):
   sid,_=self.make('missing-'+what)
   if what=='question':self.questions.pop(sid)
   else:self.actions[sid]=[]
   self.basic(await self.get(sid),85);self.basic(await self.post(sid),85)
   self.assertEqual((await self.post(sid,fixtures.GOOD+' New text.')).status_code,409)
  self.assertEqual(self.provider_calls,0)
 async def test_transient_authority_reads_are_temporary_not_invalid_claims(self):
  for fault in ('question','action'):
   sid,_=self.make('transient-'+fault);self.fault=fault
   self.basic(await self.get(sid),85,True);self.basic(await self.post(sid),85,True)
   self.fault=None;self.assertIsNotNone((await self.get(sid)).json()['review'])
 async def test_owner_missing_pending_and_invalid_basic_score_fail_safely(self):
  sid,_=self.make('auth');headers={'x-synthetic-owner':uid('student-b')}
  self.assertEqual((await self.get(sid,headers=headers)).status_code,403);self.assertEqual((await self.post(sid,headers=headers)).status_code,403)
  self.assertEqual((await self.get(uid('absent'))).status_code,404);self.assertEqual((await self.post(uid('absent'))).status_code,404)
  pending,_=self.make('pending',complete=False);self.assertEqual((await self.get(pending)).status_code,409)
  for value in (True,'85',-1,101):
   self.rows[sid]['score']=value
   self.assertEqual((await self.get(sid)).status_code,502);self.assertEqual((await self.post(sid)).status_code,502)
  self.assertEqual(self.provider_calls,0)
 async def test_score_zero_and_malformed_saved_detail_basic(self):
  sid,_=self.make('zero',zero=True)
  for response in (await self.get(sid),await self.post(sid)):
   self.assertEqual(response.status_code,200,response.text);self.assertEqual(response.json()['score'],0);self.assertIsNotNone(response.json()['review'])
  self.rows[sid]['answers'][REVIEW_KEY]={'version':5,'ai_assessment':{}}
  self.basic(await self.get(sid),0);self.basic(await self.post(sid),0)
 async def test_ack_lost_partial_representation_and_unconfirmed_commit(self):
  for mode in ('ack_lost','partial','unconfirmed','fail','mismatch'):
   self.write_mode=mode;sid,_=self.make(mode,complete=False);res=await self.post(sid)
   if mode in ('ack_lost','partial'):
    self.assertEqual(res.status_code,200,res.text);self.assertIsNotNone(res.json()['review'])
    before=self.provider_calls;self.assertEqual((await self.post(sid)).json()['review'],res.json()['review']);self.assertEqual(self.provider_calls,before)
   elif mode=='mismatch':self.basic(res,1)
   else:self.assertEqual(res.status_code,503 if mode=='fail' else 409);self.assertIsNone(self.rows[sid]['score'])
  self.assertEqual(self.provider_calls,5)
 async def test_concurrent_winner_same_and_different_answer_no_overwrite(self):
  for different in (False,True):
   sid,_=self.make('race'+str(different),complete=False);before=(self.provider_calls,self.writes)
   started, release = asyncio.Event(), asyncio.Event()
   original = self.sdk._client._transport.handler
   async def hold(request):
    started.set()
    await release.wait()
    return await original(request)
   with patch.object(self.sdk._client._transport,'handler',hold):
    winner=asyncio.create_task(self.post(sid))
    try:
     await asyncio.wait_for(started.wait(),5)
     contender=await self.post(sid,fixtures.GOOD+(' A different final idea.' if different else ''))
     self.assertEqual(contender.status_code,409)
     self.assertEqual(contender.json()['detail']['code'],'evaluation_in_progress')
    finally:
     release.set()
    result=await winner
   self.assertEqual(result.status_code,200)
   self.assertEqual(result.json()['review'],self.rows[sid]['answers'][REVIEW_KEY])
   self.assertEqual(self.writes-before[1],1);self.assertEqual(self.provider_calls-before[0],1)
 async def test_legacy_readers_unchanged_but_unbound_details_basic_only(self):
  import test_writing_development as v2
  legacy=dict(version=1,skill='writing',basis='Synthetic legacy review.',improved_version=None,criteria_reviews=[dict(criterion=n,score=70,what_was_good='Clear writing.',explanation='A synthetic historical explanation.',practice_tip='Practise this task.',issue=None,evidence_from_student_answer=None,correction=None,improved_example=None) for n in ai.legacy.CRITERIA])
  for r in (legacy,v2.parse(v2.packet())):
   self.assertEqual(stored_review(r),r);sid,_=self.make('legacy'+str(r['version']));self.rows[sid]['answers'][REVIEW_KEY]=clone(r)
   before=clone(r);self.basic(await self.get(sid),85);self.basic(await self.post(sid),85);self.assertEqual(self.rows[sid]['answers'][REVIEW_KEY],before)
 async def test_historical_v3_v4_full_binding_and_no_regrading(self):
  import test_writing_v4 as v4
  v3=ai.legacy.parse(old.packet(),old.ANSWER,task.public(old.envelope()))
  for review,env in ((v3,old.envelope()),(v4.saved(),v4.candidate()[0])):
   sid,_=self.make('version'+str(review['version']));row=self.rows[sid]
   row.update(student_id=env['owner_id'],material_id=env['material_id'],cefr_level_at_session=env['level'],writing_text=review['answer_text'].strip(),score=review['assessment']['score'],score_breakdown=review['assessment']['score_breakdown'],answers={REVIEW_KEY:review})
   self.questions[sid]['question_text']=env['question'];self.actions[sid][0].update(owner_id=env['owner_id'],action_id=env['action_id'],material_id=env['material_id'],cefr_level=env['level'],safe_response=dict(session_id=sid,material_id=env['material_id'],skill='writing',level=env['level'],question=env['question'],instruction=task.encode(env)))
   self.assertEqual((await self.get(sid)).json()['review'],review);self.assertEqual((await self.post(sid,review['answer_text'])).json()['review'],review)
if __name__=='__main__':unittest.main()
