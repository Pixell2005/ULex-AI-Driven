import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MemoryRouter } from 'react-router';
import { beforeEach, afterEach, expect, it, vi } from 'vitest';
import Register from '../src/pages/auth/Register';
import Teachers from '../src/pages/admin/Teachers';
const mocks=vi.hoisted(()=>({fetch:vi.fn(),session:vi.fn()}));
vi.mock('../src/lib/admin-data',()=>({readAdminRows:vi.fn().mockResolvedValue([])}));
vi.mock('../src/lib/supabase',()=>({supabase:{auth:{getSession:mocks.session},from:()=>{const q:any={};for(const k of['select','eq'])q[k]=()=>q;q.order=async()=>({data:[],error:null});return q;}}}));
let root:Root,host:HTMLDivElement;
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});mocks.fetch.mockReset();mocks.session.mockReset().mockResolvedValue({data:{session:{access_token:'offline-fixture'}}});vi.stubGlobal('fetch',mocks.fetch);host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.unstubAllGlobals();});
async function mount(page:React.ReactNode){await act(async()=>root.render(<MemoryRouter>{page}</MemoryRouter>));}
async function fill(label:string,v:string){const input=host.querySelector<HTMLInputElement>(`[aria-label="${label}"]`)!;expect(input).toBeTruthy();await act(async()=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value')!.set!.call(input,v);input.dispatchEvent(new Event('input',{bubbles:true}));});}
function btn(text:string){const el=[...host.querySelectorAll('button')].find(b=>b.textContent?.trim()===text)!;expect(el).toBeTruthy();return el;}
async function click(text:string){await act(async()=>btn(text).click());}
it('registration gates steps, shows errors and retains flexible NIM/name/phone',async()=>{
 await mount(<Register/>);expect(btn('Continue').disabled).toBe(true);await fill('Full name','!!!');await fill('Student ID (NIM)','4413');await fill('Phone number','0987654');expect(btn('Continue').disabled).toBe(true);expect(host.querySelectorAll('[role="alert"]').length).toBeGreaterThan(0);
 await fill('Full name','Dewi');await fill('Phone number','081234567890');expect(btn('Continue').disabled).toBe(false);await click('Continue');expect(host.textContent).toContain('Email address');expect(btn('Continue').disabled).toBe(true);
 await fill('Email address','abc@');expect(btn('Continue').disabled).toBe(true);await fill('Email address','fixture@gmail.com');expect(btn('Continue').disabled).toBe(false);await click('Back');expect(host.querySelector<HTMLInputElement>('[aria-label="Full name"]')!.value).toBe('Dewi');expect(host.querySelector<HTMLInputElement>('[aria-label="Student ID (NIM)"]')!.value).toBe('4413');await click('Continue');expect(host.querySelector<HTMLInputElement>('[aria-label="Email address"]')!.value).toBe('fixture@gmail.com');expect(mocks.fetch).not.toHaveBeenCalled();
});
it('registration form submit cannot bypass prior-step validation',async()=>{await mount(<Register/>);await act(async()=>host.querySelector('form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));expect(mocks.fetch).not.toHaveBeenCalled();});
it('Teacher create rejects invalid input and keeps phone optional',async()=>{
 await mount(<Teachers/>);await click('Add Teacher');expect(btn('Create & Invite').disabled).toBe(true);await fill('Full Name','Dewi');await fill('Email','daniel');expect(btn('Create & Invite').disabled).toBe(true);await fill('Email','teacher@fixture.invalid');expect(btn('Create & Invite').disabled).toBe(false);await fill('Phone','0987654');expect(btn('Create & Invite').disabled).toBe(true);await fill('Phone','');expect(btn('Create & Invite').disabled).toBe(false);expect(mocks.fetch).not.toHaveBeenCalled();
});
it('Teacher duplicate reported inline, input retained',async()=>{mocks.fetch.mockResolvedValue({ok:false,json:async()=>({error:'Already registered',field_errors:{email:'Email already registered.'}})});await mount(<Teachers/>);await click('Add Teacher');await fill('Full Name','Dewi');await fill('Email','teacher@fixture.invalid');await click('Create & Invite');expect(host.querySelector('[role="alert"]')?.textContent).toContain('already registered');expect(host.querySelector<HTMLInputElement>('[aria-label="Full Name"]')!.value).toBe('Dewi');expect(btn('Create & Invite').disabled).toBe(true);});
it('Teacher expired session or session transport failure never invites',async()=>{mocks.session.mockRejectedValue(new Error('Offline session'));await mount(<Teachers/>);await click('Add Teacher');await fill('Full Name','Dewi');await fill('Email','teacher@fixture.invalid');await click('Create & Invite');expect(mocks.fetch).not.toHaveBeenCalled();expect(btn('Create & Invite').disabled).toBe(false);expect(host.textContent).toContain("We couldn't complete this right now");});
it('registration valid submit uses Pending intake and duplicate keeps inputs',async()=>{
 mocks.fetch.mockResolvedValue({ok:false,json:async()=>({error:'Already registered',field_errors:{email:'Email already registered.'}})});
 vi.stubGlobal('URL',class extends URL {static createObjectURL=vi.fn(()=> 'blob:offline-proof');static revokeObjectURL=vi.fn();});
 await mount(<Register/>);await fill('Full name','Dewi');await fill('Student ID (NIM)','4413');await fill('Phone number','081234567890');await click('Continue');await fill('Email address','fixture@gmail.com');await click('Continue');
 const file=new File([new Uint8Array([137,80,78,71,13,10,26,10,1,2,3,4])],'proof.png',{type:'image/png'});
 Object.defineProperty(file,'slice',{value:()=>({arrayBuffer:async()=>new Uint8Array([137,80,78,71,13,10,26,10]).buffer})});
 const input=host.querySelector<HTMLInputElement>('input[type="file"]')!;Object.defineProperty(input,'files',{value:[file]});await act(async()=>input.dispatchEvent(new Event('change',{bubbles:true})));
 await act(async()=>host.querySelector('form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
 expect(mocks.fetch).toHaveBeenCalledOnce();expect(mocks.fetch.mock.calls[0][0]).toContain('/functions/v1/submit-registration');expect(host.querySelector<HTMLInputElement>('[aria-label="Email address"]')!.value).toBe('fixture@gmail.com');expect(host.textContent).toContain('Email already registered.');
 vi.restoreAllMocks();
});
