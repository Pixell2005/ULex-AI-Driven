// Isolated migrations 001-009. Keep the old 008 tests before applying 009.
import {readFile,writeFile} from 'node:fs/promises';
const root=new URL('../../',import.meta.url);
let source=await readFile(new URL('backend/tests/semantic_review_sql.mjs',root),'utf8');
source=source.replace("const root=new URL('../../',import.meta.url);",'const root='+JSON.stringify(root.href)+';');
source=source.replace("source=source.replaceAll('reading-passage-variety','reading-semantic-review');","source=source.replaceAll('reading-passage-variety','reading-semantic-review-meaning');");
source=source.replaceAll('docs/reading-semantic-review-sql-evidence.json','docs/reading-semantic-review-meaning-sql-evidence.json');
const extra=String.raw`
await db.exec('RESET ROLE');
const historyBefore=await q('SELECT id,score,answers FROM practice_sessions ORDER BY id');
const questionsBefore=await q('SELECT id,reading_passage,correct_index,review_metadata FROM exercise_questions ORDER BY id');
const policiesBefore=await q('SELECT * FROM pg_policies ORDER BY schemaname,tablename,policyname');
const grantsBefore=await q("SELECT proacl::text acl,proconfig FROM pg_proc WHERE oid='public.valid_semantic_review(jsonb,text,integer)'::regprocedure");
await db.exec(await readFile(new URL('supabase/migrations/009_semantic_review_meaning_validation.sql',root),'utf8'));
await db.exec(await readFile(new URL('supabase/migrations/009_semantic_review_meaning_validation.sql',root),'utf8'));
assert.deepEqual(await q('SELECT id,score,answers FROM practice_sessions ORDER BY id'),historyBefore);
assert.deepEqual(await q('SELECT id,reading_passage,correct_index,review_metadata FROM exercise_questions ORDER BY id'),questionsBefore);
assert.deepEqual(await q('SELECT * FROM pg_policies ORDER BY schemaname,tablename,policyname'),policiesBefore);
assert.deepEqual(await q("SELECT proacl::text acl,proconfig FROM pg_proc WHERE oid='public.valid_semantic_review(jsonb,text,integer)'::regprocedure"),grantsBefore);
results.push({check:'009 applies/reapplies after 008; historical scores/answers/passages/keys/metadata and policies/validator ACL/search_path unchanged',result:'PASS'});
const parity=JSON.parse(await readFile(new URL('docs/reading-semantic-review-meaning-parity-fixtures.json',root),'utf8'));
await test('Python/SQL parity for invented paraphrases, all 72 type/status pairs and malformed/unsafe metadata',async()=>{
 for(const fixture of parity){
  const [{valid}]=await q('SELECT public.valid_semantic_review($1,$2,$3) valid',[fixture.metadata,fixture.passage,fixture.key]);
  assert.equal(valid,fixture.expected,fixture.name);
 }
});
await test('Meaning paraphrases commit five rich questions atomically and recover the same sanitized action',async()=>{
 const main=parity.find(f=>f.name==='paraphrase/main_idea');
 const questions=(await richQuestions()).map(q=>({...q,review_metadata:main.metadata}));
 await service();
 const [{result:a}]=await q('SELECT public.persist_generated_practice($1,$2,$3,$4,$5,$6,$7,$8) result',[uid(901),S,M,'reading','A1','Read',questions,main.passage]);
 const [{result:b}]=await q('SELECT public.recover_generated_practice($1,$2,$3,$4,$5) result',[uid(901),S,M,'reading','A1']);
 assert.deepEqual(a,b);
 for(const field of ['review_metadata','correct_explanation','assessment','correct_index'])assert.ok(!JSON.stringify(a).includes(field));
 const saved=await q('SELECT review_metadata FROM exercise_questions WHERE session_id=$1',[a.session_id]);assert.equal(saved.length,5);
 assert.ok(saved.every(q=>q.review_metadata.correct_explanation===main.metadata.correct_explanation));
});
await test('009 preserves late-failure rollback and browser execution/read denial',async()=>{
 const main=parity.find(f=>f.name==='paraphrase/main_idea');
 await db.exec('RESET ROLE');const before=await q('SELECT count(*)::int n FROM practice_sessions');
 const questions=(await richQuestions()).map(q=>({...q,review_metadata:structuredClone(main.metadata)}));
 questions[4].review_metadata.options[0].assessment='NOT_SUPPORTED';
 await service();await denied(()=>q('SELECT public.persist_generated_practice($1,$2,$3,$4,$5,$6,$7,$8) result',[uid(902),S,M,'reading','A1','Read',questions,main.passage]),'22023');
 await db.exec('RESET ROLE');assert.deepEqual(await q('SELECT count(*)::int n FROM practice_sessions'),before);
 for(const role of ['anon','authenticated']){
  await db.exec('SET ROLE '+role);
  await denied(()=>q('SELECT public.valid_semantic_review($1,$2,$3)',[main.metadata,main.passage,0]),'42501');
  await db.exec('RESET ROLE');
 }
 for(const owner of [S,T,A]){
  await caller(owner);await db.exec('SAVEPOINT meaning_read');
  try {assert.equal((await q('SELECT review_metadata,correct_index FROM exercise_questions')).length,0);}catch(e){assert.equal(e.code,'42501');}
  finally {await db.exec('ROLLBACK TO SAVEPOINT meaning_read');}
  await db.exec('RESET ROLE');
 }
});
`;
if(!/`;\r?\nsource=source\.replace/.test(source))throw new Error('008 fixture injection point missing');
source=source.replace(/`;\r?\nsource=source\.replace/,extra+'`;\nsource=source.replace');
await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const evidencePath=new URL('docs/reading-semantic-review-meaning-sql-evidence.json',root);
const evidence=JSON.parse(await readFile(evidencePath,'utf8'));
evidence.method='isolated PostgreSQL/PGlite; real migrations 001-009 with fixture Auth/Storage; no live writes or provider requests';
await writeFile(evidencePath,JSON.stringify(evidence,null,2));
