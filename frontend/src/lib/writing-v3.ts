import { writingPolicy, writingWordCount } from "./writing-policy";
import { canonicalWritingUuid, uniqueWritingRequirements, writingTaskContextValid } from "./writing-task-validation";
import presentation from "../../../backend/app/services/writing_v3_presentation.json";
export interface WritingTask {
  version: 1 | 2; category?: "SELF_CONTAINED" | "SOURCE_DEPENDENT"; context?: string | null;
  action_id: string; material_id: string; level: string; task_type: "OPEN_RESPONSE"; objective: string;
  requirements: { id: string; text: string; kind: "SEMANTIC" }[];
  word_policy: { minimum_submit: number; recommended: number[] };
}
export interface WritingAssessment {
  version: 3; task_id: string; score: number; score_breakdown: Record<string, number>;
  relevance: { status: string; evidence: string | null };
  coverage: { id: string; status: string; evidence: string | null }[];
  criteria: { criterion: string; score: number; mode: string; confidence: string; observation: string | null;
    operation: { original: string; occurrence: number; start: number; end: number; replacement: string; kind: string } | null;
    development_kind: string | null; example_kind: string | null }[];
}
const names=["content","grammar","vocabulary","organization"];
const focuses: Record<string,string>={MISSING_DETAIL:"content",TASK_COVERAGE:"content",IDEA_DEVELOPMENT:"content",ORGANIZATION:"organization",VOCABULARY_REPETITION:"vocabulary"};
const modes=["NO_ISSUE","LOCAL_CORRECTION","DEVELOPMENTAL_FEEDBACK"];
const text=(v:any,max=1500)=>typeof v==="string"&&!!v.trim()&&Array.from(v).length<=max;
const integer=(v:any)=>Number.isInteger(v)&&v>=0&&v<=100;
const object=(v:any)=>v&&typeof v==="object"&&!Array.isArray(v);
const keys=(v:any,expected:string[])=>object(v)&&Object.keys(v).sort().join("|")===expected.slice().sort().join("|");
export function validWritingV3(v:Record<string,any>):boolean {
 try {
  const t=v.task,a=v.assessment,answer=v.answer_text;
  if(v.version!==3||v.skill!=="writing"||v.basis!=="Submitted writing: textual facts and attributed AI assessments."||v.improved_version!==null||"question_reviews" in v||!text(answer,10000))return false;
  if(!writingTaskContextValid(t)||t.task_type!=="OPEN_RESPONSE"||!canonicalWritingUuid(t.action_id)||!canonicalWritingUuid(t.material_id)||!text(t.objective,400))return false;
  const policy=writingPolicy(t.level);
  if(!policy.recommended||!keys(t.word_policy,["minimum_submit","recommended"])||t.word_policy.minimum_submit!==policy.minimum||JSON.stringify(t.word_policy.recommended)!==JSON.stringify(policy.recommended))return false;
  if(!Array.isArray(t.requirements)||t.requirements.length<1||t.requirements.length>4||!t.requirements.every((r:any,i:number)=>keys(r,["id","text","kind"])&&r.id===`R${i+1}`&&r.kind==="SEMANTIC"&&text(r.text,200))||!uniqueWritingRequirements(t.requirements))return false;
  if(v.task_reference!==t.objective+"\n\nRequirements:\n"+t.requirements.map((r:any,i:number)=>`${i+1}. ${r.text}`).join("\n")||v.answer_word_count!==writingWordCount(answer))return false;
  if(!keys(a,["version","task_id","score","score_breakdown","relevance","coverage","criteria"])||a.version!==3||a.task_id!==t.action_id||!integer(a.score)||!keys(a.score_breakdown,names)||!Object.values(a.score_breakdown).every(integer))return false;
  const quote=(q:any)=>q===null||(text(q,250)&&answer.includes(q));
  if(!keys(a.relevance,["status","evidence"])||!["ON_TOPIC","PARTIALLY_ON_TOPIC","OFF_TOPIC"].includes(a.relevance.status)||!quote(a.relevance.evidence))return false;
  if(!Array.isArray(a.coverage)||a.coverage.length!==t.requirements.length||!a.coverage.every((r:any,i:number)=>keys(r,["id","status","evidence"])&&r.id===t.requirements[i].id&&["FULFILLED","PARTIALLY_FULFILLED","NOT_FULFILLED"].includes(r.status)&&quote(r.evidence)&&(r.status==="NOT_FULFILLED"||r.evidence!==null)))return false;
  if(a.relevance.status==="OFF_TOPIC"&&a.coverage.every((r:any)=>r.status==="FULFILLED"))return false;
  if(!Array.isArray(a.criteria)||a.criteria.length!==4||!Array.isArray(v.criteria_reviews)||v.criteria_reviews.length!==4)return false;
  return a.criteria.every((r:any,i:number)=>{
   const c=v.criteria_reviews[i];
   if(!keys(r,["criterion","score","mode","confidence","observation","operation","development_kind","example_kind"])||r.criterion!==names[i]||r.score!==a.score_breakdown[r.criterion]||!modes.includes(r.mode)||!["SUFFICIENT","MINOR_UNCERTAINTY"].includes(r.confidence)||!quote(r.observation))return false;
   if(!object(c)||c.criterion!==r.criterion||c.score!==r.score||c.feedback_mode!==r.mode||c.evidence_from_student_answer!==r.observation||!["what_was_good","explanation","practice_tip"].every(k=>text(c[k])))return false;
   const coverageIssue=a.relevance.status!=="ON_TOPIC"||a.coverage.some((x:any)=>x.status!=="FULFILLED");
   if(i===0&&coverageIssue&&(r.mode!=="DEVELOPMENTAL_FEEDBACK"||r.development_kind!=="TASK_COVERAGE"))return false;
   if(r.mode==="DEVELOPMENTAL_FEEDBACK") {
    const d=(presentation.development as Record<string,any>)[r.development_kind];
    return r.operation===null&&!!d&&focuses[r.development_kind]===r.criterion&&c.development_kind===r.development_kind&&c.issue===d.issue&&c.guidance===d.guidance[t.level]&&c.explanation===c.guidance&&c.practice_tip===d.practice_tip&&c.what_was_good==="Your submitted response is available for revision."&&c.correction===null&&c.improved_example===null&&(r.example_kind===null||r.example_kind==="PLACEHOLDER")&&c.hypothetical_example===(r.example_kind===null?null:d.hypothetical_example)&&!(r.example_kind==="PLACEHOLDER"&&d.hypothetical_example===null);
   }
   if(r.development_kind!==null||r.example_kind!==null||c.guidance!==null||c.hypothetical_example!==null)return false;
   if(r.mode==="NO_ISSUE")return r.operation===null&&c.issue===null&&c.correction===null&&c.improved_example===null&&c.what_was_good===presentation.no_issue.what_was_good&&c.explanation===presentation.no_issue.explanation&&c.practice_tip===presentation.no_issue.practice_tip;
   const op=r.operation;
   if(r.criterion!=="grammar"||!keys(op,["original","occurrence","start","end","replacement","kind"])||op.original!==r.observation||!["PRESENT_AGREEMENT","AUXILIARY_BASE","DESTINATION_TO","SINGULAR_ARTICLE"].includes(op.kind)||!Number.isInteger(op.start)||!Number.isInteger(op.end)||!text(c.issue)||typeof op.replacement!=="string")return false;
   const chars=Array.from(op.original as string);
   return Number.isInteger(op.occurrence)&&op.occurrence>=0&&op.start>=0&&op.start<=op.end&&op.end<=chars.length&&c.correction===chars.slice(0,op.start).join("")+op.replacement+chars.slice(op.end).join("")&&c.improved_example===c.correction&&c.what_was_good===presentation.local.what_was_good&&c.issue===presentation.local.issue&&c.practice_tip===presentation.local.practice_tip&&c.explanation===(presentation.operations as Record<string,string>)[op.kind]+" Validated replacement: "+op.replacement.trim()+".";
  });
 }catch{return false;}
}
