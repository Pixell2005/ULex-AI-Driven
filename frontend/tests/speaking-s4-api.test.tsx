import { afterEach,beforeEach,it,expect,vi } from "vitest";
const auth=vi.hoisted(()=>({getSession:vi.fn()}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth}}));
import { getPracticeReview } from "../src/lib/backend";
const fetchMock=vi.fn();
const fixture=()=>({success:true,session_id:"owned",skill:"speaking",score:0,feedback:"Saved feedback",strengths:null,improvements:null,score_breakdown:null,review:null,
  speaking_context:{version:1,prompt:"Exact saved task",transcript:"Exact saved transcript",transcript_origin:"legacy",level:"A2",material_title:"Material",created_at:"2026-10-13",practice_seconds:null}});
const response=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{"content-type":"application/json"}});
beforeEach(()=>{auth.getSession.mockReset().mockResolvedValue({data:{session:{access_token:"synthetic-token"}},error:null});fetchMock.mockReset().mockResolvedValue(response(fixture()));vi.stubGlobal("fetch",fetchMock);});
afterEach(()=>vi.unstubAllGlobals());
it("Speaking saved read is one authenticated GET with no provider/write request body",async()=>{
  const data=await getPracticeReview("owned");expect(data.score).toBe(0);expect(data.speaking_context?.transcript).toBe("Exact saved transcript");
  expect(fetchMock).toHaveBeenCalledTimes(1);const [url,init]=fetchMock.mock.calls[0];expect(url).toMatch(/\/api\/ai\/review\/owned$/);
  expect(init.body).toBeUndefined();expect(init.method).toBeUndefined();expect(init.headers.get("Authorization")).toBe("Bearer synthetic-token");
});
it("unknown private server JSON is excluded from the public Speaking model",async()=>{
  const data={...fixture(),answers:{receipt:"PRIVATE"},safe_response:"PRIVATE",speaking_context:{...fixture().speaking_context,source_quote:"PRIVATE",expected_response_context:"PRIVATE"}};
  fetchMock.mockResolvedValue(response(data));expect(JSON.stringify(await getPracticeReview("owned"))).not.toContain("PRIVATE");
});
it("malformed detailed review and context retain basic saved zero feedback",async()=>{
  fetchMock.mockResolvedValue(response({...fixture(),review:{version:1,criteria_reviews:[]},speaking_context:{version:1,transcript:900}}));
  const data=await getPracticeReview("owned");expect(data.review).toBeNull();expect(data.speaking_context).toBeNull();expect(data.score).toBe(0);expect(data.feedback).toBe("Saved feedback");
});
it("legacy absent context is safe",async()=>{
  const data:any=fixture();delete data.speaking_context;fetchMock.mockResolvedValue(response(data));expect((await getPracticeReview("owned")).speaking_context).toBeNull();
});
it.each([401,403,404,409,502])("HTTP %i remains an error without exposing private bodies",async status=>{
  fetchMock.mockResolvedValue(response({detail:"PRIVATE TOKEN / SOURCE ENVELOPE"},status));
  try {await getPracticeReview("owned");throw new Error("Expected rejection");}catch(error:any){expect(error.message).not.toContain("PRIVATE");expect(error.status).toBe(status);}
});
it("anonymous review makes no request",async()=>{
  auth.getSession.mockResolvedValue({data:{session:null},error:null});await expect(getPracticeReview("owned")).rejects.toThrow("permission");expect(fetchMock).not.toHaveBeenCalled();
});
