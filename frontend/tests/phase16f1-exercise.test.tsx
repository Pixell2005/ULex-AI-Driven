vi.mock("../src/lib/speaking-pending",()=>({getPendingSpeaking:vi.fn(async()=>null),evaluateResumedSpeaking:vi.fn(),startNewSpeaking:vi.fn(async(_m,_s,action)=>action),freshSpeakingAction:()=>{const action=crypto.randomUUID();return async()=>action;},abandonSpeaking:vi.fn(async()=>{})}));
import { act, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, useLocation } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
const api=vi.hoisted(()=>({generate:vi.fn(),evaluate:vi.fn(),audio:vi.fn()}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,evaluateExercise:api.evaluate,generateSessionAudio:api.audio,transcribeAudio:vi.fn()}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{user:{id:"student"}}},error:null})}}}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",level:"B1"}})}));
import Exercise from "../src/pages/student/Exercise";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>,sequence=0;
function Result(){const {state}=useLocation();return <p>Saved score {state.score}</p>;}
const questions=Array.from({length:5},(_,i)=>({question_index:i,question:`Safe question ${i+1}`,options:[`First ${i}`,`Second ${i}`,`Third ${i}`,`Fourth ${i}`]}));
beforeEach(()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});api.generate.mockReset();api.evaluate.mockReset().mockResolvedValue({score:80});api.audio.mockReset().mockResolvedValue(new Blob(['audio'],{type:'audio/mpeg'}));
 URL.createObjectURL=vi.fn(()=>"blob:fixture-audio");URL.revokeObjectURL=vi.fn();host=document.createElement('div');document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());router.dispose();host.remove();});
async function mount(skill='reading'){
 api.generate.mockResolvedValue({success:true,session_id:'owned-session',level:'B1',skill,instruction:'Answer all questions.',passage:skill==='reading'?'Reading passage':null,script:'SENSITIVE LISTENING TRANSCRIPT SENTINEL',question:'',options:null,questions});
 router=createMemoryRouter([{path:'/student/practice/:chapterId/:materialId/exercise',element:<Exercise/>},{path:'/student/result',element:<Result/>}],{initialEntries:[{pathname:'/student/practice/chapter/material/exercise',state:{skill,practiceActionId:`multi-${++sequence}`}}]});
 await act(async()=>root.render(<StrictMode><RouterProvider router={router}/></StrictMode>));
}
function button(text:string){return [...host.querySelectorAll<HTMLButtonElement>('button')].find(b=>b.textContent===text)!;}
async function choose(index=0){await act(async()=>button(`${String.fromCharCode(65+index)}.${questions[Number(host.textContent?.match(/Question (\d) of/)?.[1]??1)-1].options[index]}`).click());}
async function next(){await act(async()=>button('Next').click());}
for(const skill of ['reading','listening']){
 it(`${skill}: five questions, answer collection, one evaluation and same session`,async()=>{
  await mount(skill);expect(host.textContent).toContain('Question 1 of 5');expect(button('Next').disabled).toBe(true);
  for(let i=0;i<5;i++){await choose(i===4?1:0);if(i<4)await next();}
  expect(host.textContent).toContain('Question 5 of 5');expect(button('Submit Practice').disabled).toBe(false);
  await act(async()=>{button('Submit Practice').click();button('Submit Practice').click();});
  expect(api.generate).toHaveBeenCalledTimes(1);expect(api.evaluate).toHaveBeenCalledTimes(1);
  expect(api.evaluate.mock.calls[0][0]).toMatchObject({session_id:'owned-session',answers:{'0':0,'1':0,'2':0,'3':0,'4':1}});
  expect(api.evaluate.mock.calls[0][0].answer).toBeUndefined();expect(host.textContent).toContain('Saved score 80');
 });
 it(`${skill}: Previous retains selected answers`,async()=>{
  await mount(skill);await choose(2);await next();await choose(1);await act(async()=>button('Previous').click());
  expect(host.textContent).toContain('Question 1 of 5');expect(button('C.Third 0').getAttribute('aria-pressed')).toBe('true');
  await next();expect(button('B.Second 1').getAttribute('aria-pressed')).toBe('true');expect(api.evaluate).not.toHaveBeenCalled();
 });
}
it('Listening audio exists; transcript absent from DOM, attributes and text',async()=>{
 await mount('listening');expect(host.querySelector('audio')?.getAttribute('src')).toBe('blob:fixture-audio');expect(api.audio).toHaveBeenCalledTimes(1);expect(api.audio).toHaveBeenCalledWith('owned-session');
 expect(host.innerHTML).not.toContain('SENSITIVE LISTENING TRANSCRIPT');expect(host.textContent).not.toContain('Reading passage');
});
it('Listening cannot submit without available audio',async()=>{
 api.audio.mockRejectedValue(new Error('Audio offline'));await mount('listening');for(let i=0;i<5;i++){await choose();if(i<4)await next();}
 expect(button('Audio unavailable').disabled).toBe(true);expect(api.evaluate).not.toHaveBeenCalled();
});
it('Listening releases the current Blob URL when leaving the exercise',async()=>{
 await mount('listening');expect(URL.revokeObjectURL).not.toHaveBeenCalled();
 await act(async()=>{void router.navigate('/student/result',{state:{score:80}});});
 expect(URL.revokeObjectURL).not.toHaveBeenCalled();
 await act(async()=>button('Leave Practice').click());
 expect(URL.revokeObjectURL).toHaveBeenCalledExactlyOnceWith('blob:fixture-audio');
});
it('Listening single player preserves duration, progress, pause and replay without another TTS request',async()=>{
 let isPaused=true;
 const play=vi.spyOn(HTMLMediaElement.prototype,'play').mockImplementation(function(this:HTMLMediaElement){
  isPaused=false;if(this.currentTime>=this.duration)this.currentTime=0;return Promise.resolve();
 });
 const pause=vi.spyOn(HTMLMediaElement.prototype,'pause').mockImplementation(()=>{isPaused=true;});
 try {
  await mount('listening');const audio=host.querySelector('audio')!;
  expect(host.querySelectorAll('audio')).toHaveLength(1);
  Object.defineProperty(audio,'duration',{value:90,configurable:true});
  Object.defineProperty(audio,'paused',{get:()=>isPaused,configurable:true});
  audio.currentTime=30;
  await act(async()=>{audio.dispatchEvent(new Event('loadedmetadata'));audio.dispatchEvent(new Event('timeupdate'));});
  expect(host.textContent).toContain('1:30');expect(host.textContent).toContain('0:30');
  const control=host.querySelector<HTMLButtonElement>('.bg-listen-bg button')!;
  await act(async()=>control.click());expect(play).toHaveBeenCalledTimes(1);
  await act(async()=>audio.dispatchEvent(new Event('play')));
  await act(async()=>control.click());expect(pause).toHaveBeenCalledTimes(1);
  audio.currentTime=90;
  await act(async()=>audio.dispatchEvent(new Event('ended')));
  await act(async()=>control.click());expect(play).toHaveBeenCalledTimes(2);expect(audio.currentTime).toBe(0);
  expect(api.audio).toHaveBeenCalledTimes(1);expect(api.generate).toHaveBeenCalledTimes(1);
 } finally {play.mockRestore();pause.mockRestore();}
});
it('failed evaluation permits retry without generating a new session',async()=>{
 api.evaluate.mockRejectedValueOnce(new Error('Save failed')).mockResolvedValueOnce({score:80});await mount();for(let i=0;i<5;i++){await choose();if(i<4)await next();}
 await act(async()=>button('Submit Practice').click());expect(host.textContent).toContain('evaluation failed');await act(async()=>button('Submit Practice').click());expect(api.generate).toHaveBeenCalledTimes(1);expect(api.evaluate).toHaveBeenCalledTimes(2);
});



it('Listening shows saved questions while audio is pending, without allowing submission',async()=>{
 let resolveAudio!:(blob:Blob)=>void;
 const pendingAudio=new Promise<Blob>(resolve=>{resolveAudio=resolve;});
 api.audio.mockReturnValueOnce(pendingAudio);
 try {
  await mount('listening');
  expect(host.textContent).toContain('Question 1 of 5');
  expect(host.textContent).toContain('Generating audio');
  expect(host.textContent).not.toContain('Preparing your exercise');
  expect(host.querySelector('audio')).toBeNull();
  expect(host.innerHTML).not.toContain('SENSITIVE LISTENING TRANSCRIPT');
  for(let i=0;i<5;i++){await choose();if(i<4)await next();}
  expect(button('Audio unavailable').disabled).toBe(true);
  await act(async()=>button('Audio unavailable').click());
  expect(api.evaluate).not.toHaveBeenCalled();
  expect(api.generate).toHaveBeenCalledTimes(1);expect(api.audio).toHaveBeenCalledTimes(1);
  await act(async()=>resolveAudio(new Blob(['offline-audio'],{type:'audio/mpeg'})));
  expect(host.textContent).not.toContain('Generating audio');
  expect(host.querySelector('audio')?.getAttribute('src')).toBe('blob:fixture-audio');
  expect(host.textContent).toContain('Question 5 of 5');
  expect(button('Submit Practice').disabled).toBe(false);
  expect(api.generate).toHaveBeenCalledTimes(1);expect(api.audio).toHaveBeenCalledTimes(1);
  expect(api.evaluate).not.toHaveBeenCalled();
 } finally { await act(async()=>resolveAudio(new Blob(['cleanup'],{type:'audio/mpeg'}))); }
});

it('Listening audio failure after questions arrive preserves the questions and blocks evaluation',async()=>{
 let rejectAudio!:(reason:Error)=>void;
 api.audio.mockReturnValueOnce(new Promise<Blob>((_resolve,reject)=>{rejectAudio=reject;}));
 try {
  await mount('listening');expect(host.textContent).toContain('Question 1 of 5');
  for(let i=0;i<5;i++){await choose();if(i<4)await next();}
  await act(async()=>rejectAudio(new Error('Offline audio failure')));
  expect(host.textContent).toContain('Question 5 of 5');
  expect(host.textContent).toContain('Audio generation failed');
  expect(host.textContent).not.toContain('Could not generate exercise');
  expect(button('Audio unavailable').disabled).toBe(true);
  expect(api.evaluate).not.toHaveBeenCalled();
  expect(api.generate).toHaveBeenCalledTimes(1);expect(api.audio).toHaveBeenCalledTimes(1);
 } finally { await act(async()=>rejectAudio(new Error('Offline cleanup'))); }
});

it('Listening ignores late audio after leaving without creating a Blob URL or another request',async()=>{
 let resolveAudio!:(blob:Blob)=>void;
 api.audio.mockReturnValueOnce(new Promise<Blob>(resolve=>{resolveAudio=resolve;}));
 try {
  await mount('listening');expect(host.textContent).toContain('Question 1 of 5');
  await act(async()=>{void router.navigate('/student/result',{state:{score:80}});});
  await act(async()=>button('Leave Practice').click());
  await act(async()=>resolveAudio(new Blob(['late-offline-audio'],{type:'audio/mpeg'})));
  expect(host.textContent).toContain('Saved score 80');
  expect(URL.createObjectURL).not.toHaveBeenCalled();
  expect(api.generate).toHaveBeenCalledTimes(1);expect(api.audio).toHaveBeenCalledTimes(1);
  expect(api.evaluate).not.toHaveBeenCalled();
 } finally { await act(async()=>resolveAudio(new Blob(['cleanup'],{type:'audio/mpeg'}))); }
});
