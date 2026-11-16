// @vitest-environment node
import { File } from 'node:buffer';
import { describe, expect, it, vi } from 'vitest';
import { accountErrors, nameError, emailError, phoneError, nimError, normalizePhone, paymentFileError, paymentContentError, PAYMENT_MAX_BYTES } from '../../supabase/functions/_shared/account-validation';
import { submitRegistration as submitWithIntake } from '../../supabase/functions/_shared/registration-submit';
import { approveRegistration } from '../../supabase/functions/_shared/registration-approval';
const valid={name:'  Fixture  ',email:' Fixture@Example.invalid ',nim:'4413',phone:'0812-3456-7890'};
const png=()=>new File([new Uint8Array([137,80,78,71,13,10,26,10,1,2,3,4])],'fixture.png',{type:'image/png'});
describe('shared input validation',()=>{
 it.each(['Fixture','Élodie','Niña','O’Neil','李明','  Dewi  '])('valid name %s',v=>expect(nameError(v)).toBeUndefined());
 it.each(['','   ','1234','!!!','A\nB','a'.repeat(121)])('invalid name %s',v=>expect(nameError(v)).toBeTruthy());
 it.each(['a@gmail.com','a@student.unklab.ac.id','x+tag@other.example',' FIRST.Last@fixture.invalid '])('valid email %s',v=>expect(emailError(v)).toBeUndefined());
 it.each(['daniel','abc@','@gmail.com','a..b@host.test','.a@host.test','a@-bad.test','a@host..test','a@host','a b@host.test','a@host.test\nx'])('invalid email %s',v=>expect(emailError(v)).toBeTruthy());
 it.each(['081234567890','+6281234567890','0812-3456-7890','+62 (812) 3456 7890','02112345678'])('valid phone %s',v=>expect(phoneError(v,true)).toBeUndefined());
 it.each(['0987654','abc','+62812','081234567890123','0812abc567890','+1234567890','08123456789\nx'])('invalid phone %s',v=>expect(phoneError(v,true)).toBeTruthy());
 it('requiredness and normalization',()=>{expect(phoneError(null)).toBeUndefined();expect(phoneError('',true)).toBeTruthy();expect(normalizePhone('+62 (812) 3456-7890')).toBe('+6281234567890');expect(normalizePhone('0812 3456 7890')).toBe('081234567890');});
 it.each(['4413','2024001','S-22/ABC','a'.repeat(50)])('flexible NIM %s',v=>expect(nimError(v)).toBeUndefined());
 it.each(['','   ','!!!','a'.repeat(51),'x\ny'])('invalid NIM %s',v=>expect(nimError(v)).toBeTruthy());
 it('valid account',()=>expect(accountErrors(valid,true,true)).toEqual({}));
 it('file boundaries and magic',async()=>{expect(paymentFileError({size:PAYMENT_MAX_BYTES,type:'image/png'})).toBeUndefined();expect(paymentFileError({size:PAYMENT_MAX_BYTES+1,type:'image/png'})).toBeTruthy();expect(paymentFileError({size:0,type:'image/png'})).toBeTruthy();expect(paymentFileError({size:4,type:'image/svg+xml'})).toBeTruthy();expect(await paymentContentError(png())).toBeUndefined();expect(await paymentContentError(new File(['not image'],'x.png',{type:'image/png'}))).toBeTruthy();});
});
function request(fields:Record<string,unknown>=valid,proof:File|null=png()){
 const form=new FormData();for(const [k,v]of Object.entries(fields))form.append(k,String(v));if(proof)form.append('payment_proof',proof as any);
 return new Request('https://offline.invalid',{method:'POST',body:form});
}
function service(){const upload=vi.fn().mockResolvedValue({error:null}),remove=vi.fn().mockResolvedValue({error:null}),insert=vi.fn().mockResolvedValue({error:null});const factory=vi.fn(()=>({storage:{from:vi.fn(()=>({upload,remove}))},from:vi.fn(()=>({insert}))}));return{upload,remove,insert,factory};}
function submitRegistration(req: Request, factory: () => unknown) {
 const signal = new AbortController().signal;
 return submitWithIntake(req, factory, { signal, bodySignal: signal, claim: async () => "allowed" });
}
describe('Pending-only intake with mocked services',()=>{
 it.each([{...valid,name:'!!!'},{...valid,email:'daniel'},{...valid,phone:'0987654'},{...valid,nim:'!!!'}])('invalid bypass %j',async(fields)=>{const f=service();expect((await submitRegistration(request(fields),f.factory)).status).toBe(400);expect(f.factory).not.toHaveBeenCalled();});
 it('normalizes input and saves only Pending with own path',async()=>{const f=service();const r=await submitRegistration(request(),f.factory);expect(r.status).toBe(200);expect(f.insert).toHaveBeenCalledWith({...valid,name:'Fixture',email:'fixture@example.invalid',phone:'081234567890',payment_status:'Pending',status:'Pending',payment_proof_url:expect.stringMatching(/^[0-9a-f-]{36}\.png$/)});expect(f.upload).toHaveBeenCalledOnce();});
 it('missing/forged proof rejected before client',async()=>{for(const proof of [null,new File(['x'],'x.png',{type:'image/png'}),new File(['x'],'x.svg',{type:'image/svg+xml'})]){const f=service();expect((await submitRegistration(request(valid,proof),f.factory)).status).toBe(400);expect(f.factory).not.toHaveBeenCalled();}});
 it('cannot smuggle approval status',async()=>{const f=service();expect((await submitRegistration(request({...valid,status:'Approved'}),f.factory)).status).toBe(400);expect(f.factory).not.toHaveBeenCalled();});
 it('bounds body independently of Content-Length',async()=>{const f=service();const req=new Request('https://offline.invalid',{method:'POST',headers:{'content-type':'multipart/form-data; boundary=x'},body:new Uint8Array(PAYMENT_MAX_BYTES+65537)});expect((await submitRegistration(req,f.factory)).status).toBe(413);expect(f.factory).not.toHaveBeenCalled();});
 it('duplicate returns field errors and removes own proof',async()=>{const f=service();f.insert.mockResolvedValue({status:409,error:{code:'23505'}});const res=await submitRegistration(request(),f.factory);expect(res.status).toBe(409);expect((await res.json()).field_errors.nim).toBeTruthy();expect(f.remove).toHaveBeenCalledWith([f.upload.mock.calls[0][0]]);});
 it('upload failure stops before insert',async()=>{const f=service();f.upload.mockResolvedValue({error:{message:'offline'}});expect((await submitRegistration(request(),f.factory)).status).toBe(502);expect(f.insert).not.toHaveBeenCalled();});
 it('ambiguous insert does not delete possibly committed proof',async()=>{const f=service();f.insert.mockRejectedValue(new Error('offline'));const res=await submitRegistration(request(),f.factory);expect(res.status).toBe(502);expect((await res.json()).error).toContain('unconfirmed');expect(f.remove).not.toHaveBeenCalled();});
 it('resolved PostgREST transport error does not delete proof',async()=>{const f=service();f.insert.mockResolvedValue({status:0,error:{code:''}});const res=await submitRegistration(request(),f.factory);expect(res.status).toBe(502);expect((await res.json()).error).toContain('unconfirmed');expect(f.remove).not.toHaveBeenCalled();});
});
describe('optional Class orchestration',()=>{
 it('manual review required before RPC/invite',async()=>{const rpc=vi.fn(),inviteUserByEmail=vi.fn();await expect(approveRegistration({rpc},{inviteUserByEmail} as any,'reg',null,'https://offline.invalid')).rejects.toMatchObject({status:400});expect(rpc).not.toHaveBeenCalled();expect(inviteUserByEmail).not.toHaveBeenCalled();});
 it('NULL Class passed to both RPCs',async()=>{const rpc=vi.fn().mockResolvedValueOnce({data:{...valid,name:'Fixture',email:'fixture@example.invalid',phone:'081234567890',attempt_id:'nonce',success:true,assigned_class_id:null,class_name:null},error:null}).mockResolvedValueOnce({data:{success:true,status:'Approved'},error:null});const auth={listUsers:vi.fn().mockResolvedValue({data:{users:[]},error:null}),inviteUserByEmail:vi.fn().mockResolvedValue({data:{user:{id:'student'}},error:null})};await approveRegistration({rpc},auth,'reg',null,'https://offline.invalid',true);expect(rpc.mock.calls.map(c=>c[1].p_class_id)).toEqual([null,null]);expect(auth.inviteUserByEmail).toHaveBeenCalledOnce();});
 it('invalid stored contact rejected before invite',async()=>{const rpc=vi.fn().mockResolvedValue({data:{...valid,name:'!!!',attempt_id:'nonce',success:true},error:null}),inviteUserByEmail=vi.fn();await expect(approveRegistration({rpc},{inviteUserByEmail} as any,'reg',null,'https://offline.invalid',true)).rejects.toMatchObject({status:409});expect(inviteUserByEmail).not.toHaveBeenCalled();});
});

describe('safe approval rejection details',()=>{
 it('SQL issue details stop before Auth and exclude unknown private values',async()=>{
 const rpc=vi.fn().mockResolvedValue({data:null,error:{code:'23514',details:JSON.stringify({code:'REGISTRATION_CORRECTION_REQUIRED',issues:['PHONE_INVALID','PROOF_REQUIRED','private-value']})}}),inviteUserByEmail=vi.fn();
 await expect(approveRegistration({rpc},{inviteUserByEmail} as any,'reg',null,'https://offline.invalid',true)).rejects.toMatchObject({status:409,issues:['PHONE_INVALID','PROOF_REQUIRED']});expect(inviteUserByEmail).not.toHaveBeenCalled();expect(rpc).toHaveBeenCalledOnce();
 });
 it('unrecognized SQL details are not exposed',async()=>{
 const rpc=vi.fn().mockResolvedValue({data:null,error:{code:'23514',details:'private database contents'}});
 try {await approveRegistration({rpc},{} as any,'reg',null,'https://offline.invalid',true);throw new Error('expected rejection');}catch(e:any){expect(e.status).toBe(409);expect(e.message).not.toContain('private database');expect(e.issues).toEqual([]);}
 });
});

it('existing invalid journal reports reconciliation before any Auth lookup/invite',async()=>{
 const rpc=vi.fn().mockResolvedValue({data:null,error:{code:'23514',details:JSON.stringify({code:'REGISTRATION_RECONCILIATION_REQUIRED',issues:['PHONE_INVALID','private-value']})}});
 const auth={listUsers:vi.fn(),inviteUserByEmail:vi.fn()};
 await expect(approveRegistration({rpc},auth as any,'reg',null,'https://offline.invalid',true)).rejects.toMatchObject({status:409,issues:['PROVISIONING_RECONCILIATION_REQUIRED','PHONE_INVALID']});
 expect(auth.listUsers).not.toHaveBeenCalled();expect(auth.inviteUserByEmail).not.toHaveBeenCalled();expect(rpc).toHaveBeenCalledOnce();
});
