// @vitest-environment node
import { describe, expect, it, vi } from 'vitest';
import { findAuthUser } from '../../supabase/functions/_shared/auth-users';
import { approveRegistration } from '../../supabase/functions/_shared/registration-approval';
const users = (n: number) => Array.from({length:n},(_,i)=>({id:`fixture-${i}`,email:`fixture${i}@invalid.test`}));
describe('F11 privileged Auth lookup',()=>{
 it('normalizes email and finds later pages',async()=>{
  const listUsers=vi.fn().mockResolvedValueOnce({data:{users:users(100)},error:null}).mockResolvedValueOnce({data:{users:[{id:'target',email:' Target@invalid.test '}]},error:null});
  expect((await findAuthUser({listUsers},'target@invalid.test'))?.id).toBe('target');
  expect(listUsers.mock.calls.map(c=>c[0].page)).toEqual([1,2]);
 });
 it('handles more than nine pages without relying on SDK Link metadata',async()=>{
  const listUsers=vi.fn(async({page}:any)=>({data:{users:page===12?[{id:'target',email:'target@invalid.test'}]:users(100), nextPage:1,lastPage:1},error:null}));
  expect((await findAuthUser({listUsers},'target@invalid.test'))?.id).toBe('target'); expect(listUsers).toHaveBeenCalledTimes(12);
 });
 it('distinguishes empty terminal page from lookup failure',async()=>{
  expect(await findAuthUser({listUsers:vi.fn().mockResolvedValue({data:{users:[]},error:null})},'missing@invalid.test')).toBeNull();
  await expect(findAuthUser({listUsers:vi.fn().mockResolvedValue({data:{users:[]},error:new Error('failure')})},'missing@invalid.test')).rejects.toThrow('lookup failed');
 });
 it('checks an empty page after an exact full last page',async()=>{
  const listUsers=vi.fn().mockResolvedValueOnce({data:{users:users(100)},error:null}).mockResolvedValueOnce({data:{users:[]},error:null});
  expect(await findAuthUser({listUsers},'missing@invalid.test')).toBeNull(); expect(listUsers).toHaveBeenCalledTimes(2);
 });
});
const start={success:true,attempt_id:'private-fixture',name:'Fixture',email:' New@invalid.test ',nim:'fixture',phone:'081234567890',class_name:'Fixture class'};
function setup() {
 const rpc=vi.fn().mockResolvedValueOnce({data:start,error:null}).mockResolvedValue({data:{success:true,status:'Approved',auth_user_id:'user'},error:null});
 const admin={listUsers:vi.fn().mockResolvedValue({data:{users:[]},error:null}),inviteUserByEmail:vi.fn().mockResolvedValue({data:{user:{id:'user'}},error:null})};
 const run=()=>approveRegistration({rpc},admin,'registration','class','https://fixture.invalid/accept-invite',true);
 return {rpc,admin,run};
}
describe('F6 retryable invitation orchestration (real helper, mocked services)',()=>{
 it('normal approval invites then invokes atomic completion',async()=>{
  const {rpc,admin,run}=setup(); expect((await run()).success).toBe(true);
  expect(admin.inviteUserByEmail).toHaveBeenCalledWith('new@invalid.test',expect.objectContaining({data:expect.objectContaining({ulex_registration_attempt:'private-fixture',role:'student'})}));
  expect(rpc.mock.calls.map(c=>c[0])).toEqual(['begin_registration_approval','complete_registration_approval']);
 });
 it('existing matching user is reconciled by SQL without duplicate invite',async()=>{
  const {rpc,admin,run}=setup(); admin.listUsers.mockResolvedValue({data:{users:[{id:'user',email:'new@invalid.test'}] as any},error:null});
  expect((await run()).success).toBe(true); expect(admin.inviteUserByEmail).not.toHaveBeenCalled();
  expect(rpc.mock.calls[1][1].p_auth_user_id).toBe('user');
 });
 it('partial finalization failure retries same existing user',async()=>{
  const {rpc,admin,run}=setup(); rpc.mockReset().mockResolvedValueOnce({data:start,error:null}).mockResolvedValueOnce({data:null,error:{code:'XX000'}}).mockResolvedValueOnce({data:start,error:null}).mockResolvedValueOnce({data:{success:true,status:'Approved'},error:null});
  await expect(run()).rejects.toMatchObject({status:502});
  admin.listUsers.mockResolvedValue({data:{users:[{id:'user',email:'new@invalid.test'}] as any},error:null});
  expect((await run()).success).toBe(true); expect(admin.inviteUserByEmail).toHaveBeenCalledTimes(1);
 });
 it('conflicting existing account fails with no new invite or false rollback',async()=>{
  const {rpc,admin,run}=setup(); admin.listUsers.mockResolvedValue({data:{users:[{id:'conflict',email:'new@invalid.test'}] as any},error:null});
  rpc.mockReset().mockResolvedValueOnce({data:start,error:null}).mockResolvedValueOnce({data:null,error:{code:'23514'}});
  await expect(run()).rejects.toMatchObject({status:409}); expect(admin.inviteUserByEmail).not.toHaveBeenCalled();
 });
 it('non-Pending or full class rejects before Auth API',async()=>{
  const {rpc,admin,run}=setup(); rpc.mockReset().mockResolvedValue({data:null,error:{code:'23514'}});
  await expect(run()).rejects.toMatchObject({status:409}); expect(admin.listUsers).not.toHaveBeenCalled(); expect(admin.inviteUserByEmail).not.toHaveBeenCalled();
 });
 it('lookup failure never starts invitation',async()=>{
  const {admin,run}=setup(); admin.listUsers.mockRejectedValue(new Error('private failure'));
  await expect(run()).rejects.toMatchObject({status:502}); expect(admin.inviteUserByEmail).not.toHaveBeenCalled();
 });
 it('ambiguous/racing invite reconciles the now-existing account',async()=>{
  const {admin,run}=setup(); admin.inviteUserByEmail.mockResolvedValue({data:null,error:new Error('timeout')} as any);
  admin.listUsers.mockResolvedValueOnce({data:{users:[]},error:null}).mockResolvedValueOnce({data:{users:[{id:'user',email:'new@invalid.test'}] as any},error:null});
  expect((await run()).success).toBe(true); expect(admin.inviteUserByEmail).toHaveBeenCalledTimes(1);
 });
 it('reconciliation lookup failure reports incomplete outcome without claiming rollback',async()=>{
  const {admin,run}=setup(); admin.inviteUserByEmail.mockResolvedValue({data:null,error:new Error('timeout')} as any);
  admin.listUsers.mockResolvedValueOnce({data:{users:[]},error:null}).mockRejectedValueOnce(new Error('failure'));
  await expect(run()).rejects.toThrow('No rollback is claimed');
 });
 it('missing final representation cannot become success',async()=>{
  const {rpc,run}=setup(); rpc.mockReset().mockResolvedValueOnce({data:start,error:null}).mockResolvedValueOnce({data:{},error:null});
  await expect(run()).rejects.toMatchObject({status:502});
 });
});

