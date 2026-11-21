import { beforeEach, afterEach, it, expect, vi } from "vitest";
import fixture from "./reading-native-fixtures.json";
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{access_token:"synthetic-token"}},error:null})}}}));
import { generateExercise, evaluateExercise, getPracticeReview } from "../src/lib/backend";
let calls:Array<{url:string;init:RequestInit}>;
beforeEach(()=>{calls=[];vi.stubGlobal("fetch",vi.fn(async(url:string,init:RequestInit)=>{
  calls.push({url,init});return new Response(JSON.stringify(url.includes('/exercise')?fixture.exercise:url.includes('/evaluate')?fixture.result:fixture.history),{status:200,headers:{'Content-Type':'application/json'}});
}));});
afterEach(()=>vi.unstubAllGlobals());
it("accepts actual ASGI native Reading contracts through authenticated frontend helpers",async()=>{
  expect((await generateExercise({action_id:"44444444-4444-4444-8444-444444444444",material_id:fixture.exercise.material_id,skill:"reading",level:"B1"})).reading_task?.kind).toBe("MODEL_PARAPHRASE");
  const result=await evaluateExercise({session_id:fixture.result.session_id,answers:{"0":0,"1":0,"2":0,"3":0,"4":0}});
  expect(result).toEqual(fixture.result);expect(await getPracticeReview(fixture.result.session_id)).toEqual(result);
  expect(calls).toHaveLength(3);for(const c of calls)expect(new Headers(c.init.headers).get('Authorization')).toBe('Bearer synthetic-token');
});
it("rejects malformed native public task fields",async()=>{
  vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({...fixture.exercise,reading_task:{version:1,kind:"DIRECT_QUOTE",objective:"Unsupported quote claim."}}),{status:200,headers:{'Content-Type':'application/json'}}));
  await expect(generateExercise({action_id:"44444444-4444-4444-8444-444444444444",material_id:fixture.exercise.material_id,skill:"reading",level:"B1"})).rejects.toThrow();
});
