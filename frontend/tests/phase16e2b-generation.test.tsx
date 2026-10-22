vi.mock("../src/lib/speaking-pending",()=>({getPendingSpeaking:vi.fn(async()=>null),evaluateResumedSpeaking:vi.fn(),startNewSpeaking:vi.fn(async(_m,_s,action)=>action),freshSpeakingAction:()=>{const action=crypto.randomUUID();return async()=>action;},abandonSpeaking:vi.fn(async()=>{})}));
import { act, StrictMode } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach,beforeEach,expect,it,vi } from 'vitest';
const api=vi.hoisted(()=>({generate:vi.fn(),tts:vi.fn()}));
vi.mock('../src/lib/backend',()=>({generateExercise:api.generate,generateTTS:api.tts,evaluateExercise:vi.fn(),transcribeAudio:vi.fn()}));
vi.mock('../src/lib/supabase',()=>({supabase:{}}));
vi.mock('../src/context/AppContext',()=>({useApp:()=>({user:{id:'fixture-student',level:'B1'}})}));
import Exercise from '../src/pages/student/Exercise';
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>;
let sequence=0,action:string;
const response=(question='Current question')=>({success:true,session_id:'persisted-session',material_id:'material',level:'B1',skill:'reading',instruction:'Read',question,options:['A','B'],passage:'Fixture passage',script:null});
const entry=(material='material',id=action)=>({pathname:`/student/practice/chapter/${material}/exercise`,state:{skill:'reading',practiceActionId:id}});
beforeEach(()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true}); action=`action-${++sequence}`;
 api.generate.mockReset(); api.tts.mockReset(); host=document.createElement('div'); document.body.append(host); root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount()); router.dispose();host.remove();});
async function mount() {
 router=createMemoryRouter([{path:'/student/practice/:chapterId/:materialId/exercise',element:<Exercise/>},{path:'/other',element:<p>Other page</p>}],{initialEntries:[entry()]});
 await act(async()=>root.render(<StrictMode><RouterProvider router={router}/></StrictMode>));
}
it('StrictMode one logical mount => one request and one returned session',async()=>{
 api.generate.mockResolvedValue(response()); await mount(); expect(api.generate).toHaveBeenCalledTimes(1); expect(host.textContent).toContain('Current question');
});
it('concurrent re-render and same action remount share pending promise',async()=>{
 let resolve!:(value:any)=>void;api.generate.mockImplementation(()=>new Promise(r=>{resolve=r;})); await mount();
 await act(async()=>router.navigate('/other')); await act(async()=>router.navigate(entry().pathname, {state:entry().state}));
 expect(api.generate).toHaveBeenCalledTimes(1); await act(async()=>resolve(response())); expect(host.textContent).toContain('Current question');
});
it('successful same-action remount reuses exercise; genuine new action generates',async()=>{
 api.generate.mockResolvedValue(response()); await mount(); await act(async()=>router.navigate('/other'));
 await act(async()=>[...host.querySelectorAll('button')].find(b=>b.textContent==='Leave Practice')!.click()); await act(async()=>router.navigate(entry().pathname, {state:entry().state}));
 expect(api.generate).toHaveBeenCalledTimes(1); await act(async()=>router.navigate(entry('material',`${action}-new`).pathname, {state:entry('material',`${action}-new`).state}));
 await act(async()=>[...host.querySelectorAll('button')].find(b=>b.textContent==='Leave Practice')!.click()); expect(api.generate).toHaveBeenCalledTimes(2);
});
it('stale response cannot replace changed-material exercise',async()=>{
 let resolve!:(value:any)=>void; api.generate.mockImplementationOnce(()=>new Promise(r=>{resolve=r;})).mockResolvedValueOnce(response('New material question')); await mount();
 await act(async()=>router.navigate(entry('new-material').pathname, {state:entry('new-material').state})); await act(async()=>resolve(response('STALE old question')));
 expect(host.textContent).toContain('New material question');expect(host.textContent).not.toContain('STALE old question');expect(api.generate).toHaveBeenCalledTimes(2);
});
it('failed request can retry once even when Retry is double-clicked',async()=>{
 api.generate.mockRejectedValueOnce(new Error('Offline failure')).mockResolvedValueOnce(response()); await mount();expect(host.textContent).toContain("try again");
 const button=[...host.querySelectorAll('button')].find(b=>b.textContent==='Retry')!;
 await act(async()=>{button.click();button.click();}); expect(api.generate).toHaveBeenCalledTimes(2);expect(host.textContent).toContain('Current question');
 expect(api.generate.mock.calls[0][0].action_id).toBe(action);expect(api.generate.mock.calls[1][0].action_id).toBe(action);
});

it('direct URL persists an opaque action in browser history and reuses it on restored navigation',async()=>{
 api.generate.mockRejectedValue(new Error('Offline'));
 router=createMemoryRouter([{path:'/student/practice/:chapterId/:materialId/exercise',element:<Exercise/>},{path:'/other',element:<p>Other</p>}],{initialEntries:[{pathname:entry().pathname,state:{skill:'reading'}}]});
 await act(async()=>root.render(<StrictMode><RouterProvider router={router}/> </StrictMode>));
 const durable=router.state.location.state.practiceActionId;
 expect(durable).toMatch(/^[0-9a-f-]{36}$/);expect(api.generate.mock.calls[0][0].action_id).toBe(durable);
 await act(async()=>router.navigate('/other'));await act(async()=>router.navigate(-1));
 expect(router.state.location.state.practiceActionId).toBe(durable);expect(api.generate.mock.calls.at(-1)![0].action_id).toBe(durable);
});
it('unmounted late listening response starts no TTS or further generation',async()=>{
 let resolve!:(value:any)=>void;api.generate.mockImplementation(()=>new Promise(r=>{resolve=r;}));await mount();await act(async()=>router.navigate('/other'));
 await act(async()=>resolve({...response(),skill:'listening',script:'Fixture audio'}));expect(api.generate).toHaveBeenCalledTimes(1);expect(api.tts).not.toHaveBeenCalled();expect(host.textContent).toBe('Other page');
});

