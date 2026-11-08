import { afterEach, beforeEach, expect, it, vi } from "vitest";
const auth=vi.hoisted(()=>({getSession:vi.fn()}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth}}));
import { prepareFreshSpeaking, startNewSpeaking } from "../src/lib/speaking-pending";
const material="77777777-7777-4777-8777-777777777777";
const session="33333333-3333-4333-8333-333333333333";
const action="11111111-1111-4111-8111-111111111111";
beforeEach(()=>auth.getSession.mockResolvedValue({data:{session:{access_token:"offline-placeholder"}},error:null}));
afterEach(()=>vi.unstubAllGlobals());
it("native string fetch body defaults to text/plain without explicit JSON header",()=>{
 const request=new Request("http://offline.invalid/",{method:"POST",body:JSON.stringify({expected_session_id:session,action_id:action})});
 expect(request.headers.get("Content-Type")).toMatch(/^text\/plain/);
});
it("actual authenticatedFetch path sends the exact selected IDs as application/json",async()=>{
 const observed:Request[]=[];
 vi.stubGlobal("fetch",vi.fn(async(input:string,init:RequestInit)=>{
   observed.push(new Request(input,init));
   return new Response(JSON.stringify({success:true,action_id:action}),{status:200,headers:{"Content-Type":"application/json"}});
 }));
 expect(await startNewSpeaking(material,session,action)).toBe(action);
 expect(observed).toHaveLength(1);expect(observed[0].headers.get("Content-Type")).toBe("application/json");
 expect(await observed[0].json()).toEqual({expected_session_id:session,action_id:action});
 expect(observed[0].url).toContain(`/api/ai/speaking/start-new/${material}`);
});
it.each([
  () => startNewSpeaking(material, session, action),
  () => prepareFreshSpeaking(material, action),
])("surfaces uncertain generation without suggesting another paid action", async start => {
 const fetchMock = vi.fn(async () => new Response(JSON.stringify({
   detail: { code: "speaking_generation_recovery_required", message: "PRIVATE_UPSTREAM" },
 }), { status: 409, headers: { "Content-Type": "application/json" } }));
 vi.stubGlobal("fetch", fetchMock);
 await expect(start()).rejects.toThrow("contact support before starting another attempt");
 expect(fetchMock).toHaveBeenCalledTimes(1);
});
