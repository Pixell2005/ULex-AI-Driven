import { afterEach,beforeEach,expect,it,vi } from "vitest";
import {SpeakingRecorder,recordingFilename,RECORDING_MAX_BYTES} from "../src/lib/speaking-recorder";

let getUserMedia:ReturnType<typeof vi.fn>, stopTrack:ReturnType<typeof vi.fn>, recorder:SpeakingRecorder;
let track:MediaStreamTrack, stream:MediaStream;
const instances:FakeRecorder[]=[];
let supported="audio/webm;codecs=opus",actual="audio/webm;codecs=opus",constructorFailure=false,emptyBlob=false;
class FakeRecorder {
  static isTypeSupported(mime:string){return mime===supported;}
  state="inactive";mimeType=actual;
  ondataavailable:((event:{data:Blob})=>void)|null=null;
  onstop:(()=>void)|null=null;onerror:(()=>void)|null=null;
  stop=vi.fn(()=>{this.state="inactive";this.ondataavailable?.({data:new Blob(emptyBlob?[]:["invented-local-recording"],{type:this.mimeType})});this.onstop?.();});
  start=vi.fn(()=>{this.state="recording";});
  constructor(_stream:MediaStream,_options:unknown){if(constructorFailure)throw new Error("private browser details");instances.push(this);}
}
beforeEach(()=>{
  vi.useFakeTimers({toFake:["setTimeout","clearTimeout","setInterval","clearInterval","performance"]});
  supported="audio/webm;codecs=opus";actual=supported;constructorFailure=false;emptyBlob=false;instances.length=0;
  stopTrack=vi.fn();track={stop:stopTrack,onended:null} as unknown as MediaStreamTrack;
  stream={getTracks:()=>[track]} as unknown as MediaStream;
  getUserMedia=vi.fn().mockResolvedValue(stream);
  Object.defineProperty(navigator,"mediaDevices",{value:{getUserMedia},configurable:true});
  vi.stubGlobal("MediaRecorder",FakeRecorder);
  URL.createObjectURL=vi.fn(()=>"blob:local-recording");URL.revokeObjectURL=vi.fn();
  recorder=new SpeakingRecorder(vi.fn());
});
afterEach(()=>{recorder.dispose();vi.useRealTimers();vi.unstubAllGlobals();});
async function start(){expect(recorder.start()).toBe(true);await Promise.resolve();await Promise.resolve();}
async function finish(seconds=2.1){await start();await vi.advanceTimersByTimeAsync(seconds*1000);recorder.stop();}

it("missing mediaDevices gives safe preflight error without permission",()=>{
  Object.defineProperty(navigator,"mediaDevices",{value:undefined,configurable:true});
  expect(recorder.start()).toBe(false);expect(recorder.state.error).toContain("Microphone recording is not supported");expect(getUserMedia).not.toHaveBeenCalled();
});
it("missing MediaRecorder gives a distinct unsupported error",()=>{
  vi.stubGlobal("MediaRecorder",undefined);expect(recorder.start()).toBe(false);expect(recorder.state.error).toContain("Audio recording is not supported");expect(getUserMedia).not.toHaveBeenCalled();
});
it("no supported MIME does not request microphone",()=>{
  supported="unsupported";expect(recorder.start()).toBe(false);expect(recorder.state.error).toContain("No supported recording format");expect(getUserMedia).not.toHaveBeenCalled();
});
it("permission denial is distinct and never exposes browser exception text",async()=>{
  getUserMedia.mockRejectedValue(Object.assign(new Error("private-device-detail"),{name:"NotAllowedError"}));
  await start();expect(recorder.state.error).toContain("permission was denied");expect(recorder.state.error).not.toContain("private");
});
it("rapid starts acquire only one stream and recorder",async()=>{
  expect(recorder.start()).toBe(true);expect(recorder.start()).toBe(false);expect(recorder.state.status).toBe("starting");
  await Promise.resolve();expect(getUserMedia).toHaveBeenCalledTimes(1);expect(instances).toHaveLength(1);
});
it("late permission after disposal stops tracks without creating recorder",async()=>{
  let resolve!:(stream:MediaStream)=>void;getUserMedia.mockImplementation(()=>new Promise(r=>resolve=r));
  recorder.start();recorder.dispose();resolve(stream);await Promise.resolve();
  expect(stopTrack).toHaveBeenCalledTimes(1);expect(instances).toHaveLength(0);
});
it("active unmount cancels recorder and stops tracks once",async()=>{
  await start();recorder.dispose();recorder.dispose();expect(stopTrack).toHaveBeenCalledTimes(1);expect(instances[0].stop).toHaveBeenCalledTimes(1);expect(recorder.state.blob).toBeNull();
});
it("all tracks stop once even if cleanup repeats",async()=>{
  const secondStop=vi.fn();const second={stop:secondStop,onended:null} as unknown as MediaStreamTrack;
  getUserMedia.mockResolvedValue({getTracks:()=>[track,second]});
  await start();await vi.advanceTimersByTimeAsync(2100);recorder.stop();recorder.dispose();
  expect(stopTrack).toHaveBeenCalledTimes(1);expect(secondStop).toHaveBeenCalledTimes(1);
});
it("constructor failure closes acquired microphone",async()=>{
  constructorFailure=true;await start();expect(stopTrack).toHaveBeenCalledTimes(1);expect(recorder.state.error).toContain("could not start");expect(recorder.state.error).not.toContain("private");
});
it("runtime error discards partial audio and closes microphone",async()=>{
  await start();instances[0].ondataavailable?.({data:new Blob(["partial"])});instances[0].onerror?.();
  expect(recorder.state.blob).toBeNull();expect(recorder.state.url).toBeNull();expect(stopTrack).toHaveBeenCalledTimes(1);expect(recorder.state.error).toContain("interrupted");
});
it("unexpected termination is not treated as successful recording",async()=>{
  await start();instances[0].onstop?.();expect(recorder.state.status).toBe("error");expect(recorder.state.blob).toBeNull();expect(stopTrack).toHaveBeenCalledTimes(1);
});
it("ended hardware track invalidates recording",async()=>{
  await start();track.onended?.(new Event("ended"));expect(recorder.state.error).toContain("interrupted");expect(recorder.state.blob).toBeNull();
});
it("Stop finalizes exactly once with actual WebM MIME and free local URL",async()=>{
  await finish();recorder.stop();expect(instances[0].stop).toHaveBeenCalledTimes(1);expect(stopTrack).toHaveBeenCalledTimes(1);
  expect(recorder.state.blob?.type).toBe("audio/webm;codecs=opus");expect(recordingFilename(recorder.state.blob!.type)).toBe("recording.webm");
  expect(URL.createObjectURL).toHaveBeenCalledTimes(1);expect(recorder.state.url).toBe("blob:local-recording");
});
it("Safari-style MP4 preserves MIME and m4a extension",async()=>{
  supported="audio/mp4";actual=supported;await finish();expect(recorder.state.blob?.type).toBe("audio/mp4");expect(recordingFilename(recorder.state.blob!.type)).toBe("recording.m4a");
});
it("actual recorder MIME overrides selected candidate when browser changes it",async()=>{
  actual="audio/mp4";await finish();expect(recorder.state.blob?.type).toBe("audio/mp4");expect(recordingFilename(recorder.state.blob!.type)).toBe("recording.m4a");
});
it("empty recorder MIME uses verified selected candidate",async()=>{
  actual="";await finish();expect(recorder.state.blob?.type).toBe("audio/webm;codecs=opus");
});
it("unknown actual MIME closes microphone and never saves Blob",async()=>{
  actual="audio/unverified";await start();expect(stopTrack).toHaveBeenCalledTimes(1);expect(recorder.state.blob).toBeNull();expect(recorder.state.error).toContain("format is not supported");
});
it("zero-byte recording cannot be transcribed",async()=>{
  emptyBlob=true;await finish();expect(recorder.state.blob).toBeNull();expect(recorder.state.error).toContain("empty");
});
it("short recording is rejected before a replay URL is created",async()=>{
  await finish(.5);expect(recorder.state.blob).toBeNull();expect(recorder.state.error).toContain("at least 2 seconds");expect(URL.createObjectURL).not.toHaveBeenCalled();
});
it("maximum automatically stops and records a non-acoustic UX notice",async()=>{
  await start();await vi.advanceTimersByTimeAsync(120000);expect(instances[0].stop).toHaveBeenCalledTimes(1);expect(stopTrack).toHaveBeenCalledTimes(1);expect(recorder.state.status).toBe("ready");expect(recorder.state.notice).toContain("120 seconds");
});
it("oversize chunk is discarded and stream stopped",async()=>{
  await start();instances[0].ondataavailable?.({data:{size:RECORDING_MAX_BYTES+1} as Blob});
  expect(recorder.state.error).toContain("too large");expect(recorder.state.blob).toBeNull();expect(stopTrack).toHaveBeenCalledTimes(1);
});
it("record again revokes old URL and disposal does not double revoke",async()=>{
  await finish();expect(URL.revokeObjectURL).not.toHaveBeenCalled();recorder.reset();recorder.dispose();expect(URL.revokeObjectURL).toHaveBeenCalledExactlyOnceWith("blob:local-recording");
});
it("new recording replacement revokes old URL and creates a new one only on Stop",async()=>{
  await finish();await start();expect(URL.revokeObjectURL).toHaveBeenCalledTimes(1);expect(URL.createObjectURL).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(2100);recorder.stop();expect(URL.createObjectURL).toHaveBeenCalledTimes(2);
});
it("ready unmount revokes its current replay URL",async()=>{
  await finish();recorder.dispose();expect(URL.revokeObjectURL).toHaveBeenCalledExactlyOnceWith("blob:local-recording");
});
it("local playback failure invalidates and revokes recording",async()=>{
  await finish();recorder.invalidate();expect(recorder.state.blob).toBeNull();expect(recorder.state.error).toContain("could not be played");expect(URL.revokeObjectURL).toHaveBeenCalledTimes(1);
});
it("known filename mapping never guesses unknown formats",()=>{
  expect(recordingFilename("audio/mpeg")).toBe("recording.mp3");expect(recordingFilename("audio/x-wav")).toBe("recording.wav");expect(()=>recordingFilename("audio/unverified")).toThrow("not supported");
});
