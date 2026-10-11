import {act} from "react";
import {createRoot,type Root} from "react-dom/client";
import {beforeEach,afterEach,it,expect} from "vitest";
import LearningReview from "../src/components/LearningReview";
import ResultExperience from "../src/components/ResultExperience";
import {validReview} from "../src/lib/review";
import {resultFixture} from "./dynamic-result-fixtures";
import {richFixture as fixture, why, wrong} from "./semantic-why-fixtures";
let host:HTMLDivElement,root:Root;
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
it.each([0,20,40,60,80,100])('score %i rich WHY replaces comparison templates without changing dynamic Result',async score=>{
 const data=fixture(score);expect(validReview(data.review)).toBe(true);
 await act(async()=>root.render(<ResultExperience data={data} onNavigate={()=>{}}/>));
 expect(host.textContent).toContain(`${score}%`);expect(host.textContent).toContain(`${score/20} of 5 correct`);
 expect(host.textContent).toContain('Grouped by the question types');
 expect(host.querySelectorAll('h4')).toHaveLength(5+5-score/20);
 why.forEach(text=>expect(host.textContent).toContain(text));
 wrong.slice(score/20).forEach(text=>expect(host.textContent).toContain(text));
 expect(host.textContent).not.toMatch(/The correct choice is|You correctly chose|stored correct|PARTIAL_OR_TOO_NARROW|UNSUPPORTED_INFERENCE|correct_index|evidence_id|reason_code|passage_sha256/);
});
it('different selected distractors receive their distinct backend explanations',async()=>{
 const data=fixture(0),q=data.review!.question_reviews![1];
 await act(async()=>root.render(<LearningReview review={data.review}/>));expect(host.textContent).toContain(wrong[1]);
 q.selected_answer='Evening activities';q.selected_option=2;q.selected_explanation='Evening activities does not summarize the morning activities described.';
 await act(async()=>root.render(<LearningReview review={{...data.review!}}/>));
 expect(host.textContent).toContain(q.selected_explanation);expect(host.textContent).not.toContain(wrong[1]);
});
it('historical review clearly states limited explanation; cannot pretend to have semantic WHY',async()=>{
 await act(async()=>root.render(<LearningReview review={resultFixture(40).review}/>));
 expect(host.textContent).toContain('Limited review');expect(host.querySelectorAll('h4')).toHaveLength(0);
});
it.each(['selected_explanation','question_type','explanation'])('malformed rich %s is rejected, without generic downgrade',async field=>{
 const data=fixture(0);(data.review!.question_reviews![0] as any)[field]='';
 expect(validReview(data.review)).toBe(false);await act(async()=>root.render(<LearningReview review={data.review}/>));expect(host.textContent).toBe('');
});
it('authoritative type takes precedence over a misleading or ambiguous question wording',async()=>{
 const data=fixture(0);data.review!.question_reviews![0].question='What can be inferred?';
 await act(async()=>root.render(<ResultExperience data={data} onNavigate={()=>{}}/>));
 expect(host.querySelector('article')?.textContent).toContain('Review focus: Detail');
});
