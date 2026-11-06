// @vitest-environment node
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import ts from 'typescript';
import { expect,it,vi } from 'vitest';
it.each([undefined,'false','TRUE','true'])('public intake gate is fail closed: %s',async(flag)=>{
 let handler!:(req:Request)=>Promise<Response>;
 const createClient=vi.fn(),submitRegistration=vi.fn(async()=>new Response('{"success":true}',{status:200}));
 const source=readFileSync(new URL('../../supabase/functions/submit-registration/index.ts',import.meta.url),'utf8');
 const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 runInNewContext(code,{exports:{},Request,Response,require:(name:string)=>name.startsWith('jsr:')?{createClient}:{submitRegistration},Deno:{env:{get:(name:string)=>name==='REGISTRATION_INTAKE_ENABLED'?flag:undefined},serve:(fn:any)=>handler=fn}});
 const response=await handler(new Request('https://fixture.invalid',{method:'POST'}));
 expect(response.status).toBe(flag==='true'?200:503);expect(submitRegistration).toHaveBeenCalledTimes(flag==='true'?1:0);expect(createClient).not.toHaveBeenCalled();
});
