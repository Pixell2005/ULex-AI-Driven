// @vitest-environment node
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import ts from 'typescript';
import { expect,it,vi } from 'vitest';
import { findAuthUser } from '../../supabase/functions/_shared/auth-users';
import { approveRegistration,ApprovalError } from '../../supabase/functions/_shared/registration-approval';
import * as accountValidation from '../../supabase/functions/_shared/account-validation';
// Execute the real Deno entrypoint with injected SDK/env. No provider or Deno runtime.
function teacherFixture() {
 const admin={listUsers:vi.fn().mockResolvedValue({data:{users:[]},error:null}),inviteUserByEmail:vi.fn().mockResolvedValue({data:{user:{id:'invited'}},error:null}),deleteUser:vi.fn().mockResolvedValue({error:null})};
 const values={role:'admin',status:'Active',existing:null as any,lookupError:null as any,profileError:null as any};
 const from=vi.fn(()=>{
  let caller=false;
  const query={select(){return query;},ilike(){return query;},eq(key:string,value:string){caller=key==='id'&&value==='caller';return query;},async maybeSingle(){return caller?{data:{id:'caller',role:values.role,status:values.status},error:null}:{data:values.existing,error:values.lookupError};},async insert(){return {error:values.profileError};}};
  return query;
 });
 const service={from,auth:{admin}},user={auth:{getUser:vi.fn().mockResolvedValue({data:{user:{id:'caller'}},error:null})}};
 return {admin,values,from,service,user};
}
function entrypoint(name:string,clients:any[],options: { approvalOpen?: boolean } = {}) {
 let handler!:(request:Request)=>Promise<Response>;
 const source=readFileSync(new URL(`../../supabase/functions/${name}/index.ts`,import.meta.url),'utf8');
 const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const env: Record<string, string | undefined> = {SITE_URL: 'https://fixture.invalid'};
 if (name === 'approve-registration') {
  const pin = source.match(/const approvalBuild = "([0-9a-f]{64})";/)?.[1];
  expect(pin).toBeDefined();
  Object.assign(env, {
   DENO_DEPLOYMENT_ID: 'ykliudmkzuisbuesopel_fixture_1',
   SUPABASE_URL: 'https://ykliudmkzuisbuesopel.supabase.co',
   SUPABASE_ANON_KEY: 'fixture.anon.signature',
   SUPABASE_SERVICE_ROLE_KEY: 'fixture.service.signature',
   ULEX_APPROVAL_MODE: options.approvalOpen ? 'open' : 'closed',
   ULEX_APPROVAL_OPEN_BUILD: pin,
  });
 }
 runInNewContext(code, {
  exports: {},
  require: (module: string) => module.startsWith('jsr:') ? {createClient: () => clients.shift()}
   : module.includes('account-validation') ? accountValidation
   : module.includes('auth-users') ? {findAuthUser} : {approveRegistration, ApprovalError},
  Deno: {
   env: {get: (key: string) => name === 'approve-registration' ? env[key] : env[key] ?? 'offline-fixture'},
   serve: (fn: typeof handler) => {handler = fn;},
  },
  Request, Response, Headers, URL,
  fetch: () => {throw new Error('Unexpected outbound call in mocked entrypoint');},
  console: {error: vi.fn(), warn: vi.fn()},
 });
 return handler;
}
function request(body = {name:"Teacher",email:"teacher@fixture.invalid"} as Record<string, unknown>) { return new Request('https://fixture.invalid',{method:'POST',headers:{Authorization:'Bearer offline-fixture','Content-Type':'application/json'},body:JSON.stringify(body)}); }
it('create-teacher finds later-page duplicate and sends no invitation',async()=>{
 const f=teacherFixture();f.admin.listUsers.mockResolvedValueOnce({data:{users:Array.from({length:100},(_,i)=>({id:`other${i}`,email:`other${i}@fixture.invalid`}))},error:null}).mockResolvedValueOnce({data:{users:[{id:'existing',email:'teacher@fixture.invalid'}]},error:null});
 const response=await entrypoint('create-teacher',[f.user,f.service])(request());expect(response.status).toBe(409);expect(f.admin.listUsers).toHaveBeenCalledTimes(2);expect(f.admin.inviteUserByEmail).not.toHaveBeenCalled();
});
it('create-teacher profile lookup failure stops before Auth provisioning',async()=>{
 const f=teacherFixture();f.values.lookupError={message:'offline'};
 expect((await entrypoint('create-teacher',[f.user,f.service])(request())).status).toBe(502);expect(f.admin.listUsers).not.toHaveBeenCalled();
});
it('create-teacher failed rollback reports reconciliation, never rolled back',async()=>{
 const f=teacherFixture();f.values.profileError={message:'offline'};f.admin.deleteUser.mockResolvedValue({error:{message:'cleanup failed'}} as any);
 const response=await entrypoint('create-teacher',[f.user,f.service])(request());const data=await response.json();expect(response.status).toBe(502);expect(data.error).toContain('reconciliation');expect(data.error).not.toContain('rolled back');
});
it('create-teacher confirmed cleanup does not claim email recall',async()=>{
 const f=teacherFixture();f.values.profileError={message:'offline'};
 const response=await entrypoint('create-teacher',[f.user,f.service])(request());expect(response.status).toBe(500);expect((await response.json()).error).toContain('email cannot be recalled');
});
it('create-teacher cleanup transport failure also reports reconciliation',async()=>{
 const f=teacherFixture();f.values.profileError={message:'offline'};f.admin.deleteUser.mockRejectedValue(new Error('timeout'));
 const response=await entrypoint('create-teacher',[f.user,f.service])(request());expect(response.status).toBe(502);expect((await response.json()).error).toContain('reconciliation');
});
it('create-teacher normal invitation persists Teacher profile',async()=>{
 const f=teacherFixture();const response=await entrypoint('create-teacher',[f.user,f.service])(request());expect(response.status).toBe(200);expect((await response.json()).success).toBe(true);expect(f.admin.inviteUserByEmail).toHaveBeenCalledTimes(1);
});
it('privileged entrypoint denies Teacher and inactive Admin before provisioning',async()=>{
 for(const name of ['create-teacher','approve-registration']) for(const [role,status] of [['teacher','Active'],['admin','Needs Attention']]) {
  const f=teacherFixture();f.values.role=role;f.values.status=status;
  const token = 'fixture.caller.signature';
  const req=new Request('https://fixture.invalid',{method:'POST',headers:{Authorization:`Bearer ${token}`,'Content-Type':'application/json'},body:JSON.stringify({name:'Teacher',email:'teacher@fixture.invalid',registration_id:'reg',assigned_class_id:'class'})});
  expect((await entrypoint(name,[f.user,f.service],{approvalOpen: true})(req)).status).toBe(403);expect(f.admin.listUsers).not.toHaveBeenCalled();expect(f.admin.inviteUserByEmail).not.toHaveBeenCalled();
  if (name === 'approve-registration') expect(f.user.auth.getUser).toHaveBeenCalledWith(token);
  else expect(f.user.auth.getUser).toHaveBeenCalledTimes(1);
 }
});

it('Approval closed gate short-circuits authentication and provisioning', async () => {
 const f = teacherFixture();
 const clients = [f.user, f.service];
 const response = await entrypoint('approve-registration', clients)(request());
 expect(response.status).toBe(503);
 expect(await response.json()).toEqual({error: 'Approval is unavailable.'});
 expect(clients).toHaveLength(2);
 expect(f.user.auth.getUser).not.toHaveBeenCalled();
 expect(f.from).not.toHaveBeenCalled();
 expect(f.admin.inviteUserByEmail).not.toHaveBeenCalled();
});

it.each([{name:'  ',email:'teacher@fixture.invalid'},{name:'1234',email:'teacher@fixture.invalid'},{name:'Teacher',email:'abc@'},{name:'Teacher',email:'teacher@fixture.invalid',phone:'0987654'}])('invalid Teacher input never provisions %j',async(body)=>{
 const f=teacherFixture();const response=await entrypoint('create-teacher',[f.user,f.service])(request(body));
 expect(response.status).toBe(400);expect((await response.json()).field_errors).toBeTruthy();expect(f.admin.inviteUserByEmail).not.toHaveBeenCalled();expect(f.from).not.toHaveBeenCalled();
});

it('Teacher existing profile duplicate returns inline email error without invite',async()=>{
 const f=teacherFixture();f.values.existing={id:'duplicate'};const res=await entrypoint('create-teacher',[f.user,f.service])(request());expect(res.status).toBe(409);expect((await res.json()).field_errors.email).toBeTruthy();expect(f.admin.inviteUserByEmail).not.toHaveBeenCalled();
});
