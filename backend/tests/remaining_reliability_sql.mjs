// Isolated real PostgreSQL semantics plus existing 001-005/security/account suite.
import {readFile} from 'node:fs/promises';
const root=new URL('../../',import.meta.url);
let wrapper=await readFile(new URL('admin_accounts_sql.mjs',import.meta.url),'utf8');
wrapper=wrapper.replace("const root=new URL('../../',import.meta.url);",`const root=new URL(${JSON.stringify(root.href)});`)
 .replace("new URL('phase16e2b_sql.mjs',import.meta.url)",`new URL(${JSON.stringify(new URL('phase16e2b_sql.mjs',import.meta.url).href)})`)
 .replaceAll('admin-accounts-sql-evidence.json','phase16f2b-sql-evidence.json')
 .replace('real migrations 001-005','real migrations 001-007');
const extra=String.raw`
await db.exec('RESET ROLE');
await db.exec(await readFile(new URL('supabase/migrations/006_critical_reliability.sql',root),'utf8'));
await db.exec(await readFile(new URL('supabase/migrations/006_critical_reliability.sql',root),'utf8'));
results.push({check:'006 applies after 001-005 and reapplies',result:'PASS'});
const M=uid(20), CH=uid(21), ACT=uid(22), S2=uid(23);
await q("INSERT INTO chapters(id,number,title,sort_order) VALUES($1,'fixture-critical','Fixture',99)",[CH]);
await q("INSERT INTO materials(id,class_id,chapter_id,title,file_name,file_url,added_by) VALUES($1,$2,$3,'Fixture','fixture.pdf','private.pdf',$4)",[M,C,CH,T]);
await q("INSERT INTO auth.users(id,email) VALUES($1,'other@fixture.invalid')",[S2]);
await q("INSERT INTO profiles(id,name,email,role,cefr_level) VALUES($1,'Other','other@fixture.invalid','student','A1')",[S2]);
const qs=Array.from({length:5},(_,i)=>({question:'Unique question '+i,options:['A','B','C','D'],correct_index:0}));
const persist=(action=ACT,owner=S,skill='reading',questions=qs,material=M,level='A1')=>q('SELECT public.persist_generated_practice($1,$2,$3,$4,$5,$6,$7,$8) result',[action,owner,material,skill,level,'Read',questions,'PRIVATE SCRIPT']);
const recover=(action=ACT,owner=S,skill='reading',material=M,level='A1')=>q('SELECT public.recover_generated_practice($1,$2,$3,$4,$5) result',[action,owner,material,skill,level]);
const service=()=>db.exec('SET ROLE service_role');
await test('One action persists one session and exactly five questions; lost acknowledgement retry recovers same safe result',async()=>{
 await service(); const [{result:a}]=await persist(); const [{result:b}]=await persist(); const [{result:c}]=await recover();
 assert.deepEqual(b,a); assert.deepEqual(c,a); assert.equal(a.questions.length,5); assert.ok(!JSON.stringify(a).includes('correct_index'));
 await db.exec('RESET ROLE'); assert.equal((await q('SELECT * FROM practice_generation_actions WHERE action_id=$1',[ACT])).length,1);
 assert.equal((await q('SELECT * FROM exercise_questions WHERE session_id=$1',[a.session_id])).length,5);
});
await test('Different action IDs allow distinct practices; ordered same-action requests cannot duplicate',async()=>{
 await service(); const [{result:a}]=await persist(); const [{result:b}]=await persist(uid(24)); assert.notEqual(a.session_id,b.session_id);
 const [{result:c}]=await persist(); assert.equal(a.session_id,c.session_id);
});
await test('Question failure after session and earlier questions rolls back entire RPC, leaving no orphan or action',async()=>{
 const before=await q('SELECT count(*)::int n FROM practice_sessions');
 await service(); const bad=qs.map(x=>({...x})); bad[4].correct_index=9; await denied(()=>persist(ACT,S,'reading',bad),'22023');
 await db.exec('RESET ROLE'); assert.deepEqual(await q('SELECT count(*)::int n FROM practice_sessions'),before);
 assert.equal((await q('SELECT * FROM practice_generation_actions WHERE action_id=$1',[ACT])).length,0);
 assert.equal((await recover())[0].result,null);
});
await test('Cross-owner collision rejects even when both Students are authorized',async()=>{
 await q('INSERT INTO class_students(class_id,student_id) VALUES($1,$2)',[C,S2]); await service(); await persist();
 await denied(()=>recover(ACT,S2),'42501'); await denied(()=>persist(ACT,S2),'42501');
});
await test('Action context mismatch rejects skill/material/CEFR reuse',async()=>{
 const M2=uid(25);await q('INSERT INTO materials(id,class_id,chapter_id,title,file_name,file_url,added_by) SELECT $1,class_id,chapter_id,title,file_name,file_url,added_by FROM materials WHERE id=$2',[M2,M]);
 await service(); await persist(); await denied(()=>recover(ACT,S,'writing'),'23514');
 await denied(()=>recover(ACT,S,'reading',M2),'23514');
 await denied(()=>recover(ACT,S,'reading',M,'A2'),'23514');
});
await test('All generation helpers retain explicit secure search_path and service-only execute grants',async()=>{
 await db.exec('RESET ROLE');
 const functions=await q("SELECT p.proname,p.prosecdef,p.proconfig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public' AND p.proname IN ('assert_generation_access','recover_generated_practice','persist_generated_practice')");
 assert.equal(functions.length,3);for(const f of functions){assert.equal(f.prosecdef,true);assert.ok(f.proconfig.some(v=>v.startsWith('search_path=')));}
});
await test('Generation access rechecks Active and enrollment; browser roles cannot execute RPC or read action ledger',async()=>{
 await service(); await denied(()=>persist(ACT,S2),'42501'); await db.exec('RESET ROLE');
 await q("UPDATE profiles SET status='Needs Attention' WHERE id=$1",[S]); await service(); await denied(()=>persist(),'42501');
 for(const role of ['anon','authenticated']) { await db.exec('RESET ROLE'); await db.exec('SET ROLE '+role); await denied(()=>recover(),'42501'); await denied(()=>persist(),'42501'); await denied(()=>q('SELECT * FROM practice_generation_actions'),'42501'); }
});
await test('All four skills persist correct counts; Listening safe response never includes script',async()=>{
 await service(); for(const [i,skill] of ['reading','listening','writing','speaking'].entries()) {
  const [{result}]=await persist(uid(30+i),S,skill,skill==='reading'||skill==='listening'?qs:[{question:'Respond to this task'}]);
  assert.equal(result.script,null); if(skill==='listening') assert.ok(!JSON.stringify(result).includes('PRIVATE SCRIPT'));
  await db.exec('RESET ROLE'); assert.equal((await q('SELECT * FROM exercise_questions WHERE session_id=$1',[result.session_id])).length,skill==='reading'||skill==='listening'?5:1); await service();
 }
});
await test('Real conditional completion at scores zero and 100 refuses a competing replacement',async()=>{
 await service(); const [{result}]=await persist(); await db.exec('RESET ROLE');
 const complete=score=>q('UPDATE practice_sessions SET score=$1,answers=$2 WHERE id=$3 AND student_id=$4 AND score IS NULL RETURNING score',[score,{'0':1,'1':1,'2':1,'3':1,'4':1},result.session_id,S]);
 assert.deepEqual(await complete(0),[{score:0}]); assert.equal((await complete(100)).length,0);
 const [{result:second}]=await persist(uid(36)); await db.exec('RESET ROLE'); await q('UPDATE practice_sessions SET score=100 WHERE id=$1 AND score IS NULL',[second.session_id]);
 assert.equal((await q('UPDATE practice_sessions SET score=0 WHERE id=$1 AND score IS NULL RETURNING id',[second.session_id])).length,0);
});
`;
// Append tests before the existing evidence output/close, retaining inherited checks.
const extraB=String.raw`
await db.exec('RESET ROLE');
await db.exec(await readFile(new URL('supabase/migrations/007_material_delete_reconciliation.sql',root),'utf8'));
await db.exec('GRANT SELECT,UPDATE,DELETE ON public.materials TO service_role; GRANT SELECT ON public.practice_sessions TO service_role;');
results.push({check:'007 applies offline after 001-006',result:'PASS'});
const D=uid(70);
await q("INSERT INTO materials(id,class_id,chapter_id,title,file_name,file_url,added_by) VALUES($1,$2,$3,'Delete fixture','fixture.pdf','private-scoped.pdf',$4)",[D,C,CH,T]);
await test('007: durable pending state hides Student material while Teacher/Admin retain cleanup visibility',async()=>{
 await service(); await q("UPDATE materials SET deletion_state='pending_delete' WHERE id=$1",[D]);
 await caller(S); assert.equal((await q('SELECT id FROM materials WHERE id=$1',[D])).length,0);
 await caller(T); assert.equal((await q('SELECT id FROM materials WHERE id=$1',[D])).length,1);
 await caller(A); assert.equal((await q('SELECT id FROM materials WHERE id=$1',[D])).length,1);
});
await test('007: browser cannot mark a material pending',async()=>{
 await caller(T); await denied(()=>q("UPDATE materials SET deletion_state='pending_delete' WHERE id=$1",[D]),'42501');
});
await test('007: pending material prevents generation RPC with complete rollback',async()=>{
 await service(); await q("UPDATE materials SET deletion_state='pending_delete' WHERE id=$1",[D]);
 await denied(()=>persist(uid(71),S,'reading',qs,D),'23514');
 await db.exec('RESET ROLE'); assert.equal((await q('SELECT id FROM practice_sessions WHERE material_id=$1',[D])).length,0);
 assert.equal((await q('SELECT action_id FROM practice_generation_actions WHERE action_id=$1',[uid(71)])).length,0);
});
await test('007: pending locator immutable and no reactivation',async()=>{
 await service(); await q("UPDATE materials SET deletion_state='pending_delete' WHERE id=$1",[D]);
 await denied(()=>q("UPDATE materials SET deletion_state='active' WHERE id=$1",[D]),'23514');
 await denied(()=>q("UPDATE materials SET file_url='replacement.pdf' WHERE id=$1",[D]),'23514');
});
await test('007: history referenced material cannot enter destructive cleanup',async()=>{
 await service(); await persist(uid(72));
 await denied(()=>q("UPDATE materials SET deletion_state='pending_delete' WHERE id=$1",[M]),'23514');
});
await test('007: metadata cleanup idempotent under expected pending locator',async()=>{
 await service(); await q("UPDATE materials SET deletion_state='pending_delete' WHERE id=$1",[D]);
 assert.equal((await q("DELETE FROM materials WHERE id=$1 AND deletion_state='pending_delete' RETURNING id",[D])).length,1);
 assert.equal((await q("DELETE FROM materials WHERE id=$1 AND deletion_state='pending_delete' RETURNING id",[D])).length,0);
});
`;
const closeIndex=wrapper.lastIndexOf('await db.close();');
wrapper=wrapper.slice(0,closeIndex)+extra+extraB+'\n'+wrapper.slice(closeIndex);
await import('data:text/javascript;base64,'+Buffer.from(wrapper).toString('base64'));
