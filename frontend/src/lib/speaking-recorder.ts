import { useEffect, useRef, useState } from "react";

// Mirror the server's public media policy; server decode remains authoritative.
export const RECORDING_MIN_SECONDS = 2;
export const RECORDING_MAX_SECONDS = 120;
export const RECORDING_MAX_BYTES = 20 * 1024 * 1024;
const CANDIDATES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4;codecs=mp4a.40.2", "audio/mp4", "audio/wav"];
const EXTENSIONS: Record<string,string> = {"audio/webm":"webm", "audio/mp4":"m4a", "audio/m4a":"m4a", "audio/mpeg":"mp3", "audio/mp3":"mp3", "audio/wav":"wav", "audio/x-wav":"wav"};
export function recordingFilename(mime: string) {
  const extension = EXTENSIONS[mime.split(";")[0].trim().toLowerCase()];
  if (!extension) throw new Error("This recording format is not supported.");
  return `recording.${extension}`;
}

export type RecordingState = {status:"idle"|"starting"|"recording"|"ready"|"error"; seconds:number; blob:Blob|null; url:string|null; error:string; notice:string};
const empty = ():RecordingState => ({status:"idle",seconds:0,blob:null,url:null,error:"",notice:""});

export class SpeakingRecorder {
  state=empty();
  private stream:MediaStream|null=null;
  private recorder:MediaRecorder|null=null;
  private chunks:Blob[]=[];
  private bytes=0;
  private stopped=new WeakSet<MediaStreamTrack>();
  private timer:ReturnType<typeof setInterval>|null=null;
  private maximum:ReturnType<typeof setTimeout>|null=null;
  private finalize:ReturnType<typeof setTimeout>|null=null;
  private epoch=0;
  private disposed=false;
  private started=0;
  private finishedAt:number|null=null;
  private stopRequested=false;
  constructor(private notify:(state:RecordingState)=>void) {}
  private emit(update:Partial<RecordingState>) {
    this.state={...this.state,...update};
    if (!this.disposed) this.notify(this.state);
  }
  private stopTracks(stream=this.stream) {
    stream?.getTracks().forEach(track=>{
      track.onended=null;
      if (!this.stopped.has(track)) {this.stopped.add(track);try {track.stop();} catch { /* best effort per track */ }}
    });
    if (stream===this.stream) this.stream=null;
  }
  private clearTimers() {
    if (this.timer) clearInterval(this.timer);
    if (this.maximum) clearTimeout(this.maximum);
    if (this.finalize) clearTimeout(this.finalize);
    this.timer=null;this.maximum=null;this.finalize=null;
  }
  private revoke() {if(this.state.url) URL.revokeObjectURL(this.state.url);}
  reset() {
    this.epoch++;this.clearTimers();
    if (this.recorder) {
      this.recorder.ondataavailable=null;this.recorder.onstop=null;this.recorder.onerror=null;
      try {if (this.recorder.state!=="inactive") this.recorder.stop();} catch { /* discard */ }
    }
    this.stopTracks();this.recorder=null;this.chunks=[];this.bytes=0;
    this.revoke();this.emit(empty());
  }
  dispose() {this.disposed=true;this.reset();}
  invalidate() {this.fail("Recording could not be played. Please record again.");}
  private fail(message:string) {this.reset();this.emit({status:"error",error:message});}
  start():boolean {
    if (this.disposed || ["starting","recording"].includes(this.state.status)) return false;
    if (!navigator.mediaDevices?.getUserMedia) {this.fail("Microphone recording is not supported on this browser or device.");return false;}
    if (typeof MediaRecorder==="undefined" || typeof MediaRecorder.isTypeSupported!=="function") {this.fail("Audio recording is not supported in this browser.");return false;}
    let selected:string|undefined;
    try {selected=CANDIDATES.find(mime=>MediaRecorder.isTypeSupported(mime));} catch { /* unsupported */ }
    if (!selected) {this.fail("No supported recording format is available in this browser.");return false;}
    this.reset();const epoch=this.epoch;
    this.emit({status:"starting"});
    void this.acquire(selected,epoch);
    return true;
  }
  private async acquire(selected:string,epoch:number) {
    let stream:MediaStream;
    try {stream=await navigator.mediaDevices.getUserMedia({audio:true});}
    catch (error:unknown) {
      if (epoch!==this.epoch || this.disposed) return;
      const denied=typeof error==="object" && error!==null && "name" in error && ["NotAllowedError","SecurityError"].includes(String(error.name));
      this.fail(denied ? "Microphone permission was denied. Allow microphone access and try again." : "The microphone could not be opened. Check your device and try again.");return;
    }
    if (epoch!==this.epoch || this.disposed) {this.stopTracks(stream);return;}
    this.stream=stream;
    try {
      const recorder=new MediaRecorder(stream,{mimeType:selected});
      const actual=recorder.mimeType || selected;
      try {recordingFilename(actual);} catch {this.fail("This recording format is not supported.");return;}
      this.recorder=recorder;this.stopRequested=false;this.finishedAt=null;
      recorder.ondataavailable=event=>{
        if (epoch!==this.epoch || this.disposed) return;
        this.bytes+=event.data.size;
        if (this.bytes>RECORDING_MAX_BYTES) {this.fail("Recording file is too large. Please record a shorter response.");return;}
        if (event.data.size) this.chunks.push(event.data);
      };
      recorder.onerror=()=>{if(epoch===this.epoch) this.fail("Recording was interrupted. Please record again.");};
      recorder.onstop=()=>{
        if (epoch!==this.epoch || this.disposed) return;
        this.stopTracks();this.clearTimers();
        if (!this.stopRequested) {this.fail("Recording was interrupted. Please record again.");return;}
        const seconds=((this.finishedAt ?? performance.now())-this.started)/1000;
        const blob=new Blob(this.chunks,{type:actual});
        if (!blob.size) {this.fail("Recording is empty. Please record again.");return;}
        if (seconds<RECORDING_MIN_SECONDS) {this.fail("Recording is too short. Record at least 2 seconds.");return;}
        this.chunks=[];this.recorder=null;
        try {this.emit({status:"ready",seconds:Math.floor(seconds),blob,url:URL.createObjectURL(blob)});}
        catch {this.fail("Recording could not be prepared for replay. Please record again.");}
      };
      stream.getTracks().forEach(track=>{track.onended=()=>{if(epoch===this.epoch && !this.stopRequested) this.fail("Recording was interrupted. Please record again.");};});
      recorder.start(1000);this.started=performance.now();
      this.emit({status:"recording",seconds:0});
      this.timer=setInterval(()=>this.emit({seconds:Math.floor((performance.now()-this.started)/1000)}),1000);
      this.maximum=setTimeout(()=>{this.emit({notice:"Maximum recording duration reached (120 seconds)."});this.stop();},RECORDING_MAX_SECONDS*1000);
    } catch {this.fail("The recorder could not start. Try another supported browser.");}
  }
  stop() {
    if (this.state.status!=="recording" || this.stopRequested || !this.recorder) return;
    this.stopRequested=true;this.finishedAt=performance.now();this.clearTimers();
    this.finalize=setTimeout(()=>{if(this.state.status==="recording") this.fail("Recording was interrupted. Please record again.");},3000);
    try {this.recorder.stop();this.stopTracks();}
    catch {this.fail("Recording was interrupted. Please record again.");}
  }
}

export function useSpeakingRecorder(key:string) {
  const [state,setState]=useState<RecordingState>(empty);
  const controller=useRef<SpeakingRecorder|null>(null);
  const audioRef=useRef<HTMLAudioElement|null>(null);
  function releaseAudio() {
    const audio=audioRef.current;
    if (audio) {audio.pause();audio.removeAttribute("src");audio.load();}
  }
  useEffect(()=>{
    const current=new SpeakingRecorder(setState);controller.current=current;setState(empty());
    return ()=>{releaseAudio();current.dispose();};
  },[key]);
  return {...state,audioRef,
    start:()=>{releaseAudio();return controller.current?.start() ?? false;},
    stop:()=>controller.current?.stop(),
    invalid:()=>{releaseAudio();controller.current?.invalidate();},
    reset:()=>{releaseAudio();controller.current?.reset();}};
}
