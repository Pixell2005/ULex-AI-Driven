// Real isolated PostgreSQL, inherited 001-007 suite plus 008; no network.
import {readFile,writeFile} from 'node:fs/promises';
const root=new URL('../../',import.meta.url);
let source=await readFile(new URL('docs/reading-passage-variety-sql-check.mjs',root),'utf8');
source=source.replaceAll('reading-passage-variety','reading-semantic-review');
const extra=String.raw`
await db.exec('RESET ROLE');
await service();const [{result:historical}]=await persist(uid(690));await db.exec('RESET ROLE');
await q('UPDATE practice_sessions SET score=0,answers=$1 WHERE id=$2',[{'0':1,'1':1,'2':1,'3':1,'4':1},historical.session_id]);
const beforeSession=await q('SELECT score,answers FROM practice_sessions WHERE id=$1',[historical.session_id]);
const beforeRows=await q('SELECT id,reading_passage,correct_index FROM exercise_questions ORDER BY id');
assert.ok(beforeRows.length>=5);
await db.exec(await readFile(new URL('supabase/migrations/008_reading_semantic_review.sql',root),'utf8'));
await db.exec(await readFile(new URL('supabase/migrations/008_reading_semantic_review.sql',root),'utf8'));
assert.deepEqual(await q('SELECT id,reading_passage,correct_index FROM exercise_questions ORDER BY id'),beforeRows);
assert.ok((await q('SELECT review_metadata FROM exercise_questions')).every(row=>row.review_metadata===null));
assert.deepEqual(await q('SELECT score,answers FROM practice_sessions WHERE id=$1',[historical.session_id]),beforeSession);
await service();assert.deepEqual((await persist(uid(690)))[0].result,historical);await db.exec('RESET ROLE');
results.push({check:'008 applies/reapplies after 001-007 without changing historical keys/passages; old metadata stays NULL',result:'PASS'});
// Supabase supplies service_role table grants outside application migrations.
// Reproduce that platform grant only in this disposable isolated fixture.
await db.exec('GRANT SELECT,INSERT,UPDATE ON public.exercise_questions TO service_role');
const passage='The room is quiet. The lesson starts at nine.';
const makeMeta=async()=>({version:1,question_type:'detail',correct_explanation:'The lesson starts at nine, which identifies the stated time.',
 options:Array.from({length:4},(_,i)=>({option_index:i,assessment:i===0?'SUPPORTED':'NOT_SUPPORTED',explanation:i===0?'Nine is the time named for the lesson in this account.':'The time in option '+i+' is not identified for this lesson.'})),
 evidence:{start:0,end:passage.length,scope:'local',passage_sha256:(await q("SELECT encode(sha256(convert_to($1,'UTF8')),'hex') hash",[passage]))[0].hash}});
const richQuestions=async()=>{const meta=await makeMeta();return Array.from({length:5},(_,i)=>({question:'New rich question '+i,options:['Nine','Ten','Eleven','Twelve'],correct_index:0,review_metadata:structuredClone(meta)}));};
const richPersist=(action,questions)=>q('SELECT public.persist_generated_practice($1,$2,$3,$4,$5,$6,$7,$8) result',[action,S,M,'reading','A1','Read',questions,passage]);
await test('Rich Reading questions/metadata/action commit together; safe response/recovery contains no answer/review metadata',async()=>{
 const questions=await richQuestions();await service();const [{result:a}]=await richPersist(uid(700),questions);const [{result:b}]=await richPersist(uid(700),[]);
 assert.deepEqual(a,b);for(const field of ['review_metadata','correct_explanation','assessment','passage_sha256','correct_index'])assert.ok(!JSON.stringify(a).includes(field));
 const saved=await q('SELECT review_metadata FROM exercise_questions WHERE session_id=$1',[a.session_id]);assert.equal(saved.length,5);assert.ok(saved.every(r=>r.review_metadata.correct_explanation===questions[0].review_metadata.correct_explanation));
});
await test('Missing/new malformed metadata late in the question set rolls back session/questions/action',async()=>{
 const before=await q('SELECT count(*)::int n FROM practice_sessions');const questions=await richQuestions();delete questions[4].review_metadata;await service();await denied(()=>richPersist(uid(701),questions),'22023');
 assert.deepEqual(await q('SELECT count(*)::int n FROM practice_sessions'),before);assert.equal((await q('SELECT * FROM practice_generation_actions WHERE action_id=$1',[uid(701)])).length,0);
});
await test('Persisted metadata rejects every malformed canonical shape and contradictory support',async()=>{
 const base=await makeMeta();const mutations=[m=>delete m.correct_explanation,m=>m.correct_explanation='',m=>m.correct_explanation='x'.repeat(241),m=>m.options.pop(),m=>m.options.push(m.options[0]),m=>m.options[1].option_index=0,m=>delete m.options[1].option_index,m=>m.options[1].assessment='UNKNOWN',m=>m.options[0].assessment='NOT_SUPPORTED',m=>m.options[1].assessment='SUPPORTED',m=>m.options[1].explanation='',m=>m.question_type='unknown',m=>m.options[1].assessment='WRONG_CONTEXTUAL_SENSE',m=>m.evidence.passage_sha256='0'.repeat(64),m=>m.evidence.start=-1,m=>m.scratchpad='hidden',m=>m.correct_explanation='Compare the answer with the passage.',m=>m.correct_explanation='Statistics is correct because Statistics is correct.',m=>m.correct_explanation='Internal analysis: first I should consider all the options.'];
 await service();for(const mutate of mutations){const m=structuredClone(base);mutate(m);assert.equal((await q('SELECT public.valid_semantic_review($1,$2,0) valid',[m,passage]))[0].valid,false);}
});
await test('Browser anon/Student/Teacher/Admin cannot read metadata/key or execute metadata/persistence functions',async()=>{
 for(const [id,role] of [[null,'anon'],[S,'authenticated'],[T,'authenticated'],[A,'authenticated']]){
  await caller(id,role);await db.exec('SAVEPOINT read_denial');
  try {assert.equal((await q('SELECT review_metadata,correct_index FROM exercise_questions')).length,0);} catch(e){assert.equal(e.code,'42501');} finally {await db.exec('ROLLBACK TO SAVEPOINT read_denial');}
  await denied(()=>q('SELECT public.valid_semantic_review($1,$2,0)',[{},passage]),'42501');await denied(()=>richPersist(uid(702),[]),'42501');
 }
});
await test('CHECK constraint prevents malformed direct service writes; metadata function/RPC retain explicit search_path',async()=>{
 const questions=await richQuestions();await service();const [{result:r}]=await richPersist(uid(703),questions);
 await denied(()=>q("UPDATE exercise_questions SET review_metadata='{}'::jsonb WHERE session_id=$1",[r.session_id]),'23514');
 await db.exec('RESET ROLE');const f=await q("SELECT proconfig,prosecdef FROM pg_proc WHERE proname IN ('valid_semantic_review','persist_generated_practice')");assert.equal(f.length,2);assert.ok(f.every(row=>row.proconfig.some(v=>v.startsWith('search_path='))));
});
await test('Listening/Writing/Speaking RPC behavior remains unchanged and metadata stays NULL',async()=>{
 await service();for(const [i,skill] of ['listening','writing','speaking'].entries()){
  const [{result:r}]=await persist(uid(710+i),S,skill,skill==='listening'?qs:[{question:'Respond to this task'}]);assert.equal(r.script,null);
  const saved=await q('SELECT review_metadata FROM exercise_questions WHERE session_id=$1',[r.session_id]);assert.ok(saved.every(row=>row.review_metadata===null));
 }
});
`;
source=source.replace('const closeIndex=', 'const extraReview='+JSON.stringify(extra)+';\nconst closeIndex=').replace('+extraVariety', '+extraVariety+extraReview');
await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const evidencePath=new URL('docs/reading-semantic-review-sql-evidence.json',root);
const evidence=JSON.parse(await readFile(evidencePath,'utf8'));
evidence.method='isolated in-memory PostgreSQL/PGlite; real migrations 001-008; fixture Auth/Storage schemas and Supabase service_role grants; no network or live writes';
await writeFile(evidencePath,JSON.stringify(evidence,null,2));
