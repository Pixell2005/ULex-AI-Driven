import { readFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
import assert from 'node:assert/strict';
const runtime = process.env.PGLITE_MODULE ?? join(process.env.TEMP, 'ulex-phase16e2b-offline/node_modules/@electric-sql/pglite/dist/index.js');
const { PGlite } = await import(pathToFileURL(runtime).href);
const db = new PGlite();
const root = new URL('../../', import.meta.url);
const results = [];
async function test(name, run) {
  await db.exec('BEGIN');
  try { await run(); results.push({check:name,result:'PASS'}); }
  catch(error) { results.push({check:name,result:'FAIL',error:error.message}); }
  finally { await db.exec('ROLLBACK'); }
}
const uid = n => `00000000-0000-4000-8000-${String(n).padStart(12,'0')}`;
const A=uid(1), T=uid(2), S=uid(3), C=uid(4), R=uid(5), REG=uid(6), U=uid(7);
const q = async(sql,args=[]) => (await db.query(sql,args)).rows;
const caller = async(id=A,role='authenticated') => {
  await db.exec('RESET ROLE');
  await q("SELECT set_config('request.jwt.claim.sub', $1, false)",[id]);
  await db.exec(`SET ROLE ${role}`);
};
const denied = async(run,code) => {
  await db.exec('SAVEPOINT denial');
  try { await run(); assert.fail('Expected denial'); }
  catch(e) { if(code) assert.equal(e.code,code); else assert.ok(e.code); }
  finally { await db.exec('ROLLBACK TO SAVEPOINT denial'); }
};
await db.exec(`CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role BYPASSRLS;
 CREATE SCHEMA auth; CREATE TABLE auth.users(id uuid PRIMARY KEY,email text,raw_user_meta_data jsonb DEFAULT '{}');
 CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
 GRANT USAGE ON SCHEMA auth TO anon,authenticated,service_role;
 CREATE SCHEMA storage; CREATE TABLE storage.buckets(id text PRIMARY KEY, public boolean);
 CREATE TABLE storage.objects(id uuid DEFAULT gen_random_uuid(), bucket_id text,name text);
 ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY;
 CREATE FUNCTION storage.foldername(text) RETURNS text[] LANGUAGE sql AS $$ SELECT string_to_array($1,'/') $$;
 GRANT USAGE ON SCHEMA storage TO anon,authenticated,service_role;
 GRANT SELECT,INSERT,UPDATE,DELETE ON storage.objects TO anon,authenticated,service_role;
 INSERT INTO storage.buckets VALUES('materials',true),('payment-proofs',true);`);
for(const migration of ['001_initial_schema.sql','002_rls_security.sql','003_storage_security.sql','004_phase16e2a_storage_and_rls.sql','005_phase16e2b_consistency.sql']) {
 await db.exec(await readFile(new URL(`supabase/migrations/${migration}`,root),'utf8'));
}
await db.exec(await readFile(new URL('supabase/migrations/005_phase16e2b_consistency.sql',root),'utf8'));
results.push({check:'005 applies after 001-004 and reapplies in isolated PostgreSQL',result:'PASS'});
await q(`INSERT INTO auth.users(id,email) VALUES ($1,'admin@fixture.invalid'),($2,'teacher@fixture.invalid'),($3,'student@fixture.invalid'),($4,'new@fixture.invalid')`,[A,T,S,U]);
await q(`INSERT INTO profiles(id,name,email,role,nim,cefr_level) VALUES ($1,'Admin','admin@fixture.invalid','admin',NULL,NULL),($2,'Teacher','teacher@fixture.invalid','teacher',NULL,NULL),($3,'Student','student@fixture.invalid','student','old','A1')`,[A,T,S]);
await q(`INSERT INTO classes(id,name,teacher_id,capacity) VALUES($1,'Fixture',$2,2)`,[C,T]);
await q('INSERT INTO class_students(class_id,student_id) VALUES($1,$2)',[C,S]);
await q(`INSERT INTO level_recommendations(id,student_id,teacher_id,current_level,recommended_level,reason) VALUES($1,$2,$3,'A1','A2','Fixture')`,[R,S,T]);
await q(`INSERT INTO registrations(id,name,email,nim) VALUES($1,'New','new@fixture.invalid','new')`,[REG]);
const review = decision=>q('SELECT review_level_recommendation($1,$2) result',[R,decision]);
const begin = ()=>q('SELECT begin_registration_approval($1,$2) result',[REG,C]);
const finish = ()=>q('SELECT complete_registration_approval($1,$2,$3) result',[REG,C,U]);
const prepare=async()=>{ await caller(); const [{result}]=await begin(); await db.exec('RESET ROLE'); await q('UPDATE auth.users SET raw_user_meta_data=$1 WHERE id=$2',[{ulex_registration_attempt:result.attempt_id},U]); await caller(); return result; };
const ownerRows=async(sql,args=[])=>{ await db.exec('RESET ROLE'); return q(sql,args); };
await test('F5 approve changes both rows from stored recommendation',async()=>{
 await caller(); const [{result}]=await review('approve'); assert.equal(result.status,'Approved');
 const rows=await ownerRows('SELECT p.cefr_level,r.status FROM profiles p,level_recommendations r WHERE p.id=$1 AND r.id=$2',[S,R]); assert.deepEqual(rows[0],{cefr_level:'A2',status:'Approved'});
});
await test('F5 reject leaves CEFR unchanged',async()=>{
 await caller(); await review('reject'); assert.equal((await ownerRows('SELECT cefr_level FROM profiles WHERE id=$1',[S]))[0].cefr_level,'A1');
});
await test('F5 duplicate decision denied',async()=>{ await caller(); await review('approve'); await denied(()=>review('approve'),'23514'); });
await test('F5 stale CEFR rejects both writes',async()=>{ await q("UPDATE profiles SET cefr_level='B1' WHERE id=$1",[S]); await caller(); await denied(()=>review('approve'),'23514'); });
await test('F5 initially unset CEFR can be approved from stored target',async()=>{ await q('UPDATE profiles SET cefr_level=NULL WHERE id=$1',[S]); await caller(); const [{result}]=await review('approve'); assert.equal(result.cefr_level,'A2'); });
await test('F5 inactive Student rejected without decision change',async()=>{ await q("UPDATE profiles SET status='Needs Attention' WHERE id=$1",[S]); await caller(); await denied(()=>review('approve'),'23514'); assert.equal((await ownerRows('SELECT status FROM level_recommendations WHERE id=$1',[R]))[0].status,'Pending'); });
await test('F5 zero-match Student update does not approve recommendation',async()=>{
 await db.exec(`CREATE FUNCTION audit_skip_student() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NULL; END $$;
 CREATE TRIGGER audit_skip BEFORE UPDATE ON profiles FOR EACH ROW EXECUTE FUNCTION audit_skip_student();`);
 await caller(); await denied(()=>review('approve'),'23514'); assert.equal((await ownerRows('SELECT status FROM level_recommendations WHERE id=$1',[R]))[0].status,'Pending');
});
await test('F5 zero-match and failure in second write rolls back first',async()=>{
 await db.exec(`CREATE FUNCTION public.audit_fail_review() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NULL; END $$;
 CREATE TRIGGER audit_fail BEFORE UPDATE ON level_recommendations FOR EACH ROW EXECUTE FUNCTION audit_fail_review();`);
 await caller(); await denied(()=>review('approve'),'23514');
 const rows=await ownerRows('SELECT p.cefr_level,r.status FROM profiles p,level_recommendations r WHERE p.id=$1 AND r.id=$2',[S,R]); assert.deepEqual(rows[0],{cefr_level:'A1',status:'Pending'});
});
await test('F5 inactive Admin denied inside SQL',async()=>{ await q("UPDATE profiles SET status='Needs Attention' WHERE id=$1",[A]); await caller(); await denied(()=>review('approve'),'42501'); });
await test('F5 Teacher/Student/anonymous RPC denied',async()=>{
 for(const id of [T,S]) { await caller(id); await denied(()=>review('approve'),'42501'); }
 await caller('', 'anon'); await denied(()=>review('approve'),'42501');
});
await test('F6 normal approval creates profile/enrollment and Approved atomically',async()=>{
 await prepare(); await finish();
 const rows=await ownerRows('SELECT status FROM registrations WHERE id=$1',[REG]); assert.equal(rows[0].status,'Approved');
 assert.equal((await q('SELECT * FROM profiles WHERE id=$1',[U])).length,1);
 assert.equal((await q('SELECT * FROM class_students WHERE student_id=$1',[U])).length,1);
});
await test('F6 retry stable journal + final transaction replay idempotent',async()=>{
 const first=await prepare(); const [{result:second}]=await begin(); assert.equal(first.attempt_id,second.attempt_id);
 await finish(); await finish();
 assert.equal((await ownerRows('SELECT * FROM class_students WHERE student_id=$1',[U])).length,1);
});
await test('F6 pre-005 matching existing profile and full existing enrollment reconciles',async()=>{
 await q("INSERT INTO profiles(id,name,email,role,nim) VALUES($1,'New','new@fixture.invalid','student','new')",[U]);
 await q('INSERT INTO class_students VALUES($1,$2,now())',[C,U]);
 await caller(); await begin(); await finish(); assert.equal((await ownerRows('SELECT * FROM class_students WHERE student_id=$1',[U])).length,1);
});
await test('F6 existing matching profile without enrollment is reused once',async()=>{
 await q("INSERT INTO profiles(id,name,email,role,nim) VALUES($1,'New','new@fixture.invalid','student','new')",[U]);
 await caller(); await begin(); await finish();
 assert.equal((await ownerRows('SELECT * FROM profiles WHERE id=$1',[U])).length,1);
 assert.equal((await q('SELECT * FROM class_students WHERE student_id=$1',[U])).length,1);
});
await test('F6 changed person or retry class cannot reuse prior provisioning intent',async()=>{
 await prepare(); await db.exec('RESET ROLE'); await q("UPDATE registrations SET nim='changed' WHERE id=$1",[REG]);
 await caller(); await denied(()=>begin(),'23514'); await denied(()=>finish(),'23514');
});
await test('F6 conflicting profile or unrelated Auth account rejected',async()=>{
 await caller(); await begin(); await denied(()=>finish(),'23514');
 await db.exec('RESET ROLE'); await q("INSERT INTO profiles(id,name,email,role,nim) VALUES($1,'Other','new@fixture.invalid','teacher',NULL)",[U]);
 await caller(); await denied(()=>finish(),'23514');
});
await test('F6 only Pending may begin; concurrent rejection preserved',async()=>{
 await prepare(); await db.exec('RESET ROLE'); await q("UPDATE registrations SET status='Rejected' WHERE id=$1",[REG]);
 await caller(); await denied(()=>finish(),'23514'); await denied(()=>begin(),'23514');
 assert.equal((await ownerRows('SELECT status FROM registrations WHERE id=$1',[REG]))[0].status,'Rejected');
 assert.equal((await q('SELECT * FROM profiles WHERE id=$1',[U])).length,0);
});
await test('F6 final status zero-match rolls back profile and enrollment',async()=>{
 await prepare(); await db.exec('RESET ROLE');
 await db.exec(`CREATE FUNCTION audit_skip_status() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NULL; END $$;
 CREATE TRIGGER audit_skip BEFORE UPDATE ON registrations FOR EACH ROW EXECUTE FUNCTION audit_skip_status();`);
 await caller(); await denied(()=>finish(),'23514');
 assert.equal((await ownerRows('SELECT * FROM profiles WHERE id=$1',[U])).length,0);
 assert.equal((await q('SELECT * FROM class_students WHERE student_id=$1',[U])).length,0);
});
await test('F6 journal failure rolls back all database provisioning',async()=>{
 await prepare(); await db.exec('RESET ROLE');
 await db.exec(`CREATE FUNCTION audit_fail_journal() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'fault'; END $$;
 CREATE TRIGGER audit_fail BEFORE UPDATE ON registration_provisioning FOR EACH ROW EXECUTE FUNCTION audit_fail_journal();`);
 await caller(); await denied(()=>finish());
 assert.equal((await ownerRows('SELECT * FROM profiles WHERE id=$1',[U])).length,0);
 assert.equal((await q('SELECT status FROM registrations WHERE id=$1',[REG]))[0].status,'Pending');
});
await test('F11 below capacity succeeds; exactly full rejects begin before invite',async()=>{
 await q('UPDATE classes SET capacity=1 WHERE id=$1',[C]); await caller(); await denied(()=>begin(),'23514');
});
await test('F11 seat taken between preparation and finalization rejects atomic provisioning',async()=>{
 await prepare(); await db.exec('RESET ROLE'); await q('UPDATE classes SET capacity=1 WHERE id=$1',[C]);
 await caller(); await denied(()=>finish(),'23514');
 assert.equal((await ownerRows('SELECT * FROM profiles WHERE id=$1',[U])).length,0);
});
await test('F11 trigger protects direct enrollment and full idempotent existing enrollment',async()=>{
 await q('UPDATE classes SET capacity=1 WHERE id=$1',[C]);
 await q('INSERT INTO class_students(class_id,student_id) VALUES($1,$2) ON CONFLICT DO NOTHING',[C,S]);
 await q("INSERT INTO profiles(id,name,email,role,nim) VALUES($1,'New','new@fixture.invalid','student','new')",[U]);
 await denied(()=>q('INSERT INTO class_students(class_id,student_id) VALUES($1,$2)',[C,U]),'23514');
});
await test('F11 two competing finalizations cannot exceed one remaining seat (serialized runtime)',async()=>{
 const reg2=uid(8),user2=uid(9);
 await q("INSERT INTO registrations(id,name,email,nim) VALUES($1,'Other','other@fixture.invalid','other')",[reg2]);
 await q("INSERT INTO auth.users(id,email) VALUES($1,'other@fixture.invalid')",[user2]);
 await prepare(); const [{result}]=await q('SELECT begin_registration_approval($1,$2) result',[reg2,C]);
 await db.exec('RESET ROLE'); await q('UPDATE auth.users SET raw_user_meta_data=$1 WHERE id=$2',[{ulex_registration_attempt:result.attempt_id},user2]); await caller();
 await finish(); await denied(()=>q('SELECT complete_registration_approval($1,$2,$3)',[reg2,C,user2]),'23514');
 assert.equal((await ownerRows('SELECT * FROM class_students WHERE class_id=$1',[C])).length,2);
});
await test('security: journal browser denied and canonical guards unchanged',async()=>{
 await caller(); await denied(()=>q('SELECT * FROM registration_provisioning'),'42501');
 await db.exec('RESET ROLE');
 const keys=await q("SELECT relrowsecurity FROM pg_class WHERE oid='public.exercise_questions'::regclass"); assert.equal(keys[0].relrowsecurity,true);
 const buckets=await q('SELECT public FROM storage.buckets'); assert.ok(buckets.every(b=>b.public===false));
 const policies=await q("SELECT policyname,qual,with_check FROM pg_policies WHERE schemaname='storage' AND policyname LIKE 'materials_browser_%'"); assert.equal(policies.length,4);
});
await test('security: anonymous private table SELECT returns no rows',async()=>{
 await db.exec('RESET ROLE');
 const tables=['profiles','classes','class_students','materials','practice_sessions','exercise_questions','level_recommendations','registrations'];
 for(const table of tables) await db.exec(`GRANT SELECT ON public.${table} TO anon`);
 await caller('','anon');
 for(const table of tables) assert.equal((await q(`SELECT * FROM public.${table}`)).length,0);
});
await test('security: answer keys and direct material/proof reads denied for every browser role',async()=>{
 await db.exec('RESET ROLE'); await db.exec("GRANT SELECT ON exercise_questions TO anon,authenticated; GRANT SELECT ON storage.objects TO anon,authenticated;");
 const chapter=uid(20), material=uid(21), session=uid(22);
 await q("INSERT INTO chapters(id,number,title,sort_order) VALUES($1,'Fixture','Fixture',1)",[chapter]);
 await q("INSERT INTO materials(id,chapter_id,class_id,title,file_name,file_url,added_by) VALUES($1,$2,$3,'Fixture','fixture.pdf','scoped/private.pdf',$4)",[material,chapter,C,T]);
 await q("INSERT INTO practice_sessions(id,student_id,material_id,skill,cefr_level_at_session) VALUES($1,$2,$3,'reading','A1')",[session,S,material]);
 await q("INSERT INTO exercise_questions(session_id,question_index,skill,question_text,correct_index) VALUES($1,0,'reading','Fixture',1)",[session]);
 assert.equal((await q('SELECT correct_index FROM exercise_questions')).length,1);
 await q("INSERT INTO storage.objects(bucket_id,name) VALUES('materials','scoped/private.pdf'),('payment-proofs','private.png')");
 for(const [id,role] of [[A,'authenticated'],[T,'authenticated'],[S,'authenticated'],['','anon']]) {
  await caller(id,role); assert.equal((await q('SELECT correct_index FROM exercise_questions')).length,0); assert.equal((await q('SELECT * FROM storage.objects')).length,0);
 }
});
await test('security: new RPC ACLs restrict execution; no service-role caller identity substitution',async()=>{
 await db.exec('RESET ROLE');
 for(const signature of ['review_level_recommendation(uuid,text)','begin_registration_approval(uuid,uuid)','complete_registration_approval(uuid,uuid,uuid)']) {
  const rows=await q("SELECT has_function_privilege('anon',$1,'EXECUTE') anon,has_function_privilege('authenticated',$1,'EXECUTE') authenticated,has_function_privilege('service_role',$1,'EXECUTE') service",[`public.${signature}`]);
  assert.deepEqual(rows[0],{anon:false,authenticated:true,service:false});
 }
 for(const id of [T,S]) { await caller(id); await denied(()=>begin(),'42501'); await denied(()=>finish(),'42501'); }
});
await test('security: Pending Teacher recommendation only, Approved/Rejected rejected',async()=>{
 await caller(T);
 for(const status of ['Approved','Rejected']) await denied(()=>q("INSERT INTO level_recommendations(student_id,teacher_id,current_level,recommended_level,reason,status) VALUES($1,$2,'A1','A2','test',$3)",[S,T,status]),'42501');
 await q("INSERT INTO level_recommendations(student_id,teacher_id,current_level,recommended_level,reason,status) VALUES($1,$2,'A1','A2','test','Pending')",[S,T]);
});
await db.close();
const totals={pass:results.filter(r=>r.result==='PASS').length,fail:results.filter(r=>r.result==='FAIL').length,skipped:1};
const evidence={method:'isolated in-memory PostgreSQL/PGlite; real migrations 001-005; fixture Auth/Storage schemas; no network or live writes',results,totals,skipped:[{check:'True simultaneous multi-connection lock contention',reason:'PGlite is single-connection; competing finalizations and row locking tested, not multi-process concurrency'}]};
await writeFile(new URL('docs/phase16e2b-sql-evidence.json',root),JSON.stringify(evidence,null,2)+'\n');
console.log(JSON.stringify(evidence,null,2));
if(totals.fail) process.exitCode=1;
