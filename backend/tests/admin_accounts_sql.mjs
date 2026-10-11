import {readFile} from 'node:fs/promises';
const root=new URL('../../',import.meta.url);
let source=await readFile(new URL('phase16e2b_sql.mjs',import.meta.url),'utf8');
source=source.replace("new URL('../../', import.meta.url)",`new URL(${JSON.stringify(root.href)})`).replaceAll('phase16e2b-sql-evidence.json','admin-accounts-sql-evidence.json');
const oldInsert=`await q("INSERT INTO exercise_questions(session_id,question_index,skill,question_text,correct_index) VALUES($1,0,'reading','Fixture',1)",[session]);`;
if(!source.includes(oldInsert))throw new Error('Expected security fixture missing');
source=source.replace(oldInsert,`for(let i=0;i<5;i++) await q("INSERT INTO exercise_questions(session_id,question_index,skill,question_text,correct_index) VALUES($1,$2,'reading','Fixture',1)",[session,i]);`);
source=source.replace("assert.equal((await q('SELECT correct_index FROM exercise_questions')).length,1);","assert.equal((await q('SELECT correct_index FROM exercise_questions')).length,5);");
source=source.replace('security: answer keys and direct material/proof reads denied for every browser role','security: all five answer keys and direct material/proof reads denied for every browser role');

source=source.replace('await db.close();', `
await test('Accounts: NULL-only initial CEFR atomically assigns once; existing level and Teacher cannot be overwritten',async()=>{
 await db.exec('RESET ROLE');
 await q('UPDATE profiles SET cefr_level=NULL WHERE id=$1',[S]);
 const update=level=>q("UPDATE profiles SET cefr_level=$1 WHERE id=$2 AND role='student' AND cefr_level IS NULL RETURNING cefr_level",[level,S]);
 assert.deepEqual(await update('B1'),[{cefr_level:'B1'}]);
 assert.equal((await update('B2')).length,0);
 assert.equal((await q("UPDATE profiles SET cefr_level='B1' WHERE id=$1 AND role='student' AND cefr_level IS NULL RETURNING id",[T])).length,0);
});
await test('Accounts: duplicate Student NIM remains protected by real unique constraint',async()=>{
 await db.exec('RESET ROLE');
 await q("INSERT INTO profiles(id,name,email,role,nim) VALUES($1,'New','new@fixture.invalid','student','duplicate')",[U]);
 await denied(()=>q("UPDATE profiles SET nim='duplicate' WHERE id=$1",[S]),'23505');
});
await test('Accounts: individual enrollment adds/removes without bypassing capacity or duplicate constraints',async()=>{
 await db.exec('RESET ROLE');
 const V=uid(99);
 await q("INSERT INTO auth.users(id,email) VALUES($1,'extra@fixture.invalid')",[V]);
 await q("INSERT INTO profiles(id,name,email,role) VALUES($1,'New','new@fixture.invalid','student'),($2,'Extra','extra@fixture.invalid','student')",[U,V]);
 await q('INSERT INTO class_students(class_id,student_id) VALUES($1,$2)',[C,U]);
 await denied(()=>q('INSERT INTO class_students(class_id,student_id) VALUES($1,$2)',[C,U]),'23505');
 await denied(()=>q('INSERT INTO class_students(class_id,student_id) VALUES($1,$2)',[C,V]),'23514');
 await q('DELETE FROM class_students WHERE class_id=$1 AND student_id=$2',[C,U]);
 assert.equal((await q('SELECT * FROM class_students WHERE class_id=$1 AND student_id=$2',[C,S])).length,1);
 await q('INSERT INTO class_students(class_id,student_id) VALUES($1,$2)',[C,V]);
});
await db.close();`);
await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
