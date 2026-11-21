import { afterEach, beforeEach, expect, it, vi } from "vitest";
const api=vi.hoisted(()=>({fetch:vi.fn()}));
vi.mock("../src/lib/backend",()=>({authenticatedFetch:api.fetch}));
import { getPendingSpeaking, evaluateResumedSpeaking, startNewSpeaking } from "../src/lib/speaking-pending";
const id="33333333-3333-4333-8333-333333333333", material="77777777-7777-4777-8777-777777777777";
const saved={session_id:id,material_id:material,skill:"speaking",level:"B1",question:"Describe your routine.",instruction:"Give two examples.",transcript:"I study at home.",speaking_context:null,evaluation_state:"pending"};
const reply=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{"Content-Type":"application/json"}});
beforeEach(()=>api.fetch.mockReset());afterEach(()=>vi.restoreAllMocks());
it("whitelists recovery state and strips injected private metadata",async()=>{
  api.fetch.mockResolvedValue(reply({success:true,pending:{...saved,receipt:"PRIVATE",answers:{},expected_response_context:"PRIVATE"}}));
  const value=await getPendingSpeaking(material);expect(value?.transcript).toBe(saved.transcript);
  expect(JSON.stringify(value)).not.toContain("PRIVATE");expect(value).not.toHaveProperty("answers");
});
it("accepts none for completed/no pending session",async()=>{
  api.fetch.mockResolvedValue(reply({success:true,pending:null}));expect(await getPendingSpeaking(material)).toBeNull();
});
it("accepts generated authoritative task without inventing a transcript",async()=>{
  api.fetch.mockResolvedValue(reply({success:true,pending:{...saved,transcript:null,evaluation_state:"generated"}}));
  const value=await getPendingSpeaking(material);expect(value?.evaluation_state).toBe("generated");expect(value?.transcript).toBeNull();
});
it("Start New sends only confirmation/action IDs and validates canonical authorization",async()=>{
  api.fetch.mockResolvedValue(reply({success:true,action_id:id}));
  expect(await startNewSpeaking(material,id,material)).toBe(id);
  expect(api.fetch).toHaveBeenCalledWith(`/api/ai/speaking/start-new/${material}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_session_id:id,action_id:material})});
  api.fetch.mockResolvedValue(reply({success:true,action_id:"invalid"}));
  await expect(startNewSpeaking(material,id,material)).rejects.toThrow();
});
it("invalid identity/context and HTTP failures never become none",async()=>{
  for(const value of [{...saved,material_id:id},{...saved,transcript:null},{...saved,speaking_context:{text:"x".repeat(1201)}}]){
    api.fetch.mockResolvedValue(reply({success:true,pending:value}));await expect(getPendingSpeaking(material)).rejects.toThrow();
  }
  api.fetch.mockResolvedValue(reply({detail:"PRIVATE"},403));await expect(getPendingSpeaking(material)).rejects.toThrow("permission");
});
it("explicit resumed evaluation posts the confirmed receipt without transcript and validates session identity",async()=>{
  api.fetch.mockResolvedValue(reply({success:true,session_id:id,skill:"speaking",score:70,feedback:"Saved feedback",strengths:null,improvements:null,score_breakdown:null,review:null}));
  expect((await evaluateResumedSpeaking(id, material)).score).toBe(70);
  const [path,init]=api.fetch.mock.calls[0];
  expect(path).toBe(`/api/ai/evaluate/speaking-resume/${id}`);
  expect(init.method).toBe("POST");
  expect(init.headers.get("Content-Type")).toBe("application/json");
  expect(JSON.parse(init.body)).toEqual({transcription_receipt:material});
  api.fetch.mockResolvedValue(reply({success:true,session_id:material,skill:"speaking",score:70}));
  await expect(evaluateResumedSpeaking(id, material)).rejects.toThrow();
});
