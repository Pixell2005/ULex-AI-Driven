// Local read-only acceptance artifact; never imported by the production app.
import './phase16e2b-live';
import {supabase} from '../src/lib/supabase';
const button=document.querySelector<HTMLButtonElement>('#acceptance')!;
const output=document.querySelector('#acceptance-results')!;
const frame=document.querySelector<HTMLIFrameElement>('#pages')!;
type Row=Record<string,any>;
button.onclick=async()=>{
 button.disabled=true;const results:Row[]=[];let role='anonymous';
 const report=(check:string,result:string,evidence:any)=>{results.push({check,result,evidence});output.textContent=JSON.stringify({actor:role,results,complete:false},null,2);};
 try {
  const {data:{session}}=await supabase.auth.getSession();let identity='';
  if(session){const {data,error}=await supabase.auth.getUser();const {data:profile,error:pe}=await supabase.from('profiles').select('role,status').eq('id',session.user.id).maybeSingle();if(error||pe||data.user?.id!==session.user.id||profile?.status!=='Active')throw new Error('Unverified actor');role=profile.role;identity=session.user.id;}
  report('verified actor','PASS',{role});
  const c=await fetch('/tests/.phase16e2a-targets.json').then(r=>r.json());
  const base=import.meta.env.VITE_SUPABASE_URL;const headers:Record<string,string>={apikey:import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY};if(session)headers.Authorization=`Bearer ${session.access_token}`;
  const classes=c.classes.filter((r:Row)=>role==='admin'||(role==='teacher'?r.teacher_id===identity:c.enrollments.some((e:Row)=>e.student_id===identity&&e.class_id===r.id))).map((r:Row)=>r.id);
  const students=c.enrollments.filter((e:Row)=>classes.includes(e.class_id)).map((e:Row)=>e.student_id);
  const definitions:Record<string,string>={profiles:'id,role',classes:'id,teacher_id',class_students:'class_id,student_id',materials:'id,class_id',practice_sessions:'id,student_id',level_recommendations:'id,student_id,teacher_id',registrations:'id',exercise_questions:'id,correct_index'};
  for(const [table,columns] of Object.entries(definitions)){
   const response=await fetch(`${base}/rest/v1/${table}?select=${columns}&limit=1000`,{headers});const data=await response.json();const rows=Array.isArray(data)?data:[];
   const expected=table==='exercise_questions'||role==='anonymous'?[]:role==='admin'?null:table==='profiles'?[identity,...(role==='teacher'?students:[])]:table==='classes'||table==='materials'?classes:table==='class_students'?role==='student'?[identity]:classes:table==='practice_sessions'?role==='student'?[identity]:[identity,...students]:table==='level_recommendations'?[identity]:[];
   const field=table==='classes'||table==='profiles'?'id':table==='materials'?'class_id':table==='class_students'?role==='student'?'student_id':'class_id':table==='level_recommendations'&&role==='teacher'?'teacher_id':'student_id';
   const valid=(response.ok||[401,403].includes(response.status))&&(expected===null?response.ok:rows.every((r:Row)=>expected.includes(r[field])));
   report(`${role} ${table} read scope`,valid?'PASS':'FAIL',{status:response.status,visibleRows:rows.length,scopeVerified:valid});
   if(role==='admin'&&table!=='exercise_questions'){
    const source=table==='class_students'?c.enrollments:table==='practice_sessions'?c.sessions:table==='level_recommendations'?c.recommendations:table==='materials'?c.materialRows:c[table];
    report(`Admin ${table} inventory visibility`,response.ok&&rows.length===source.length?'PASS':'FAIL',{visibleRows:rows.length,expectedRows:source.length});
   }
  }
  if(role==='teacher'&&!c.classes.some((r:Row)=>r.teacher_id!==identity))report('cross-Teacher fixture','SKIPPED','No other Teacher class fixture');
  const zero='00000000-0000-0000-0000-000000000000';
  const own=c.sessions.find((r:Row)=>r.student_id===identity&&r.score===0)??c.sessions.find((r:Row)=>r.student_id===identity);
  const unfinished=c.sessions.find((r:Row)=>r.student_id===identity&&r.score==null);
  const material=c.materialRows.find((r:Row)=>classes.includes(r.class_id));
  const student=students[0]??c.profiles.find((r:Row)=>r.role==='student')?.id;
  const pages:[string,string,RegExp?][]=[];
  if(role==='student'||role==='anonymous')pages.push(['Landing','/'],['Login','/login'],['Register','/register'],['Forgot Password','/forgot-password'],['Reset Password','/reset-password',/valid password recovery link/],['Accept Invite','/accept-invite']);
  for(const other of ['student','teacher','admin'].filter(r=>r!==role))pages.push([`${other} root denied`,`/${other}`],[`${other} nested denied`,`/${other}/profile`]);
  if(role==='student'){
   pages.push(['Student Dashboard','/student'],['ChooseChapter','/student/practice'],['Result missing-state safety','/student/result',/No result available/],['History','/student/history'],['Progress','/student/progress'],['Student Profile','/student/profile']);
   if(material)pages.push(['ChooseMaterial',`/student/practice/${material.chapter_id}`],['MaterialDetail',`/student/practice/${material.chapter_id}/${material.id}`],['GeneratePractice',`/student/practice/${material.chapter_id}/${material.id}/generate`,/Ready to start/]);
   if(own)pages.push(['PracticeDetail completed zero',`/student/history/${own.id}`,own.score===0?/0%/:undefined]);
   if(unfinished)pages.push(['PracticeDetail unfinished',`/student/history/${unfinished.id}`,/Practice not completed/]);else report('live unfinished detail','SKIPPED','No current own unfinished session');
   report('live Exercise generation/evaluation','SKIPPED','Paid AI and persistence skipped; real private extraction with mocked AI/inserts and component/backend tests used');
  }
  if(role==='teacher'){
   pages.push(['Teacher Dashboard','/teacher'],['Teacher Students','/teacher/students'],['Teacher Materials','/teacher/materials'],['AddMaterial','/teacher/materials/add'],['Teacher Profile','/teacher/profile']);
   if(student)pages.push(['StudentAnalytics',`/teacher/students/${student}`],['LevelRecommendation',`/teacher/students/${student}/recommend`]);
  }
  if(role==='admin'){
   pages.push(['Admin Dashboard','/admin'],['Registrations','/admin/registrations'],['Classes','/admin/classes'],['Admin Students','/admin/students'],['Teachers','/admin/teachers'],['Levels','/admin/levels'],['Recommendations','/admin/recommendations'],['Admin Profile','/admin/profile']);
   if(student)pages.push(['StudentDetail',`/admin/students/${student}`]);
   if(c.registrations[0])pages.push(['RegistrationDetail',`/admin/registrations/${c.registrations[0].id}`]);
   if(c.recommendations[0])pages.push(['RecommendationReview',`/admin/recommendations/${c.recommendations[0].id}`]);else{pages.push(['RecommendationReview safe absent target',`/admin/recommendations/${zero}`,/Recommendation not found/]);report('populated RecommendationReview','SKIPPED','No existing recommendation; component/isolated SQL tests cover it');}
  }
  for(const [name,path,expectedText] of pages){
   const denied=name.endsWith('denied');const target=denied?(role==='anonymous'?'/login':`/${role}`):path;
   await new Promise<void>(resolve=>{frame.onload=()=>resolve();frame.src=path;});
   let body='',settled=false;const deadline=Date.now()+25000;
   while(Date.now()<deadline){await new Promise(r=>setTimeout(r,200));body=frame.contentDocument?.body.innerText??'';
    if(frame.contentWindow?.location.pathname===target&&body.trim()&&!/Loading(?:\s|\u2026|\.\.\.)|Checking recovery link/.test(body)){settled=true;break;}}
   const noFailure=!/Could not load|Failed to load|Unexpected Application Error|Something went wrong/i.test(body);
   const valid=settled&&noFailure&&(!expectedText||expectedText.test(body));
   report(`page ${name}`,valid?'PASS':'FAIL',{expectedDestinationReached:frame.contentWindow?.location.pathname===target,settled,expectedContentMatched:expectedText?expectedText.test(body):null,noVisibleLoadFailure:noFailure,directDocumentNavigation:true,mutation:false});
  }
  frame.src='about:blank';
 }catch{report('acceptance completion','FAIL','Read-only check unavailable; provider details suppressed');}
 const totals={pass:results.filter(r=>r.result==='PASS').length,fail:results.filter(r=>r.result==='FAIL').length,skipped:results.filter(r=>r.result==='SKIPPED').length};output.textContent=JSON.stringify({actor:role,results,totals,complete:true},null,2);button.disabled=false;
};
