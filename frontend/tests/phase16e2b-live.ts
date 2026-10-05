// Read-only/no-effect error probes. Never approves a real recommendation,
// begins a Pending approval, creates invitations or deletes an existing material.
import './phase16e2a-live';
import { supabase } from '../src/lib/supabase';
import { authenticatedFetch } from '../src/lib/backend';
const button=document.querySelector<HTMLButtonElement>('#run')!;
const output=document.querySelector('#results')!;
const baseline=button.onclick!;
const base=import.meta.env.VITE_SUPABASE_URL;
const key=import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
const missing='00000000-0000-0000-0000-000000000000';
button.onclick=async function(event) {
 await baseline.call(button,event);
 button.disabled=true;
 const audit=JSON.parse(output.textContent!);
 const report=(check:string,result:'PASS'|'FAIL'|'SKIPPED',evidence:unknown)=>{audit.results.push({check,result,evidence});output.textContent=JSON.stringify(audit,null,2);};
 const role=audit.actor;
 try {
  const {data:{session}}=await supabase.auth.getSession();
  if(!session) throw new Error('No verified session');
  const headers={apikey:key,Authorization:`Bearer ${session.access_token}`,'Content-Type':'application/json'};
  const invalidReview={p_recommendation_id:missing,p_decision:'__verification_invalid__'};
  for(const [actor,authHeaders] of [['anonymous',{apikey:key,'Content-Type':'application/json'}],[role,headers]] as const) {
   const response=await fetch(`${base}/rest/v1/rpc/review_level_recommendation`,{method:'POST',headers:authHeaders,body:JSON.stringify(invalidReview)});
   const data=await response.json();
   const expected=actor==='admin'?'23514':'42501';
   report(`${actor} live review RPC authorization/no-effect invalid decision`,!response.ok&&data.code===expected?'PASS':'FAIL',{status:response.status,code:data.code??null,expected,mutation:false});
   const journal=await fetch(`${base}/rest/v1/registration_provisioning?select=registration_id&limit=1`,{headers:authHeaders});
   const rows=await journal.json();
   report(`${actor} private provisioning journal denied`,[401,403].includes(journal.status)&&rows.code==='42501'?'PASS':'FAIL',{status:journal.status,errorCode:rows.code??null,contentsPrinted:false});
  }
  for(const name of ['begin_registration_approval','complete_registration_approval']) {
   const args:Record<string,string>={p_registration_id:missing,p_class_id:missing};
   if(name==='complete_registration_approval')args.p_auth_user_id=missing;
   const response=await fetch(`${base}/rest/v1/rpc/${name}`,{method:'POST',headers,body:JSON.stringify(args)});
   const data=await response.json();
   report(`${role} ${name} no-effect probe`,data.code===(role==='admin'?'P0002':'42501')?'PASS':'FAIL',{status:response.status,code:data.code??null,mutation:false});
  }
  const unsigned=await fetch(`${import.meta.env.VITE_BACKEND_URL}/api/admin/recommendations/${missing}/review`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({decision:'approve'})});
  report('anonymous backend review denied',unsigned.status===401?'PASS':'FAIL',{status:unsigned.status});
  // Active Admin's SELECT access establishes that the target is absent before
  // invoking the valid-decision backend route. Other roles cannot pass its gate.
  let missingConfirmed=role!=='admin';
  if(role==='admin') {
   const rec=await supabase.from('level_recommendations').select('id').eq('id',missing).maybeSingle();
   missingConfirmed=!rec.error&&!rec.data;
  }
  if(missingConfirmed) {
   const response=await authenticatedFetch(`/api/admin/recommendations/${missing}/review`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({decision:'approve'})});
   report(`${role} backend atomic review path`,response.status===(role==='admin'?404:403)?'PASS':'FAIL',{status:response.status,missingTarget:true,mutation:false});
  } else report('Admin missing recommendation probe','SKIPPED','Missing target not established');
  if(role==='admin') {
   const {data:registrations,error}=await supabase.from('registrations').select('id,status,assigned_class_id').neq('status','Pending').limit(1);
   if(!error&&registrations?.length) {
    const reg=registrations[0];
    const response=await fetch(`${base}/rest/v1/rpc/begin_registration_approval`,{method:'POST',headers,body:JSON.stringify({p_registration_id:reg.id,p_class_id:reg.assigned_class_id??missing})});
    const data=await response.json();
    report('Admin non-Pending registration cannot begin',data.code==='23514'?'PASS':'FAIL',{status:response.status,code:data.code??null,storedStatus:reg.status,mutation:false});
    const edge=await fetch(`${base}/functions/v1/approve-registration`,{method:'POST',headers,body:JSON.stringify({registration_id:reg.id,assigned_class_id:reg.assigned_class_id??missing})});
    report('deployed Edge non-Pending approval rejected',edge.status===409?'PASS':'FAIL',{status:edge.status,storedStatus:reg.status,invitation:false});
   } else report('Admin non-Pending registration','SKIPPED','No existing non-Pending record');
  } else {
   const edge=await fetch(`${base}/functions/v1/approve-registration`,{method:'POST',headers,body:JSON.stringify({registration_id:missing,assigned_class_id:missing})});
   report(`${role} deployed approval Edge denied`,edge.status===403?'PASS':'FAIL',{status:edge.status,invitation:false});
  }
  const catalog=await fetch('/tests/.phase16e2a-targets.json').then(r=>r.json());
  const exists=await supabase.from('materials').select('id').eq('id',missing).maybeSingle();
  if(!exists.error&&!exists.data) {
   const response=await authenticatedFetch(`/api/materials/${missing}`,{method:'DELETE'});
   report(`${role} missing material delete honest 404`,response.status===404?'PASS':'FAIL',{status:response.status,missingTarget:true,storageMutation:false});
  } else report('missing material delete','SKIPPED','Missing target unavailable');
  report('live recommendation/registration/capacity mutations','SKIPPED','No disposable fixture; no new approval journal, invitation, enrollment or CEFR update');
 } catch { report('16E.2B probe completion','FAIL','Probe unavailable; provider contents and credentials suppressed'); }
 audit.totals={pass:audit.results.filter((r:any)=>r.result==='PASS').length,fail:audit.results.filter((r:any)=>r.result==='FAIL').length,skipped:audit.results.filter((r:any)=>r.result==='SKIPPED').length};
 output.textContent=JSON.stringify(audit,null,2);button.disabled=false;
};
