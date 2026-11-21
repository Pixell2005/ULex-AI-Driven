import {resultFixture} from "./dynamic-result-fixtures";
export const why = [
  "Sarah has a statistics class at one o’clock. This identifies the class she has in the afternoon.",
  "Waking, exercise, breakfast and preparing for class together describe the overall morning routine.",
  "Statistics appears in the phrase statistics class, so it names a school subject in this context.",
  "If Kevin finishes his assignment early, he will meet Sarah for dinner. Finishing early is the condition for this plan.",
  "Kevin often misses breakfast. This suggests that breakfast is not a high priority in his routine."];
export const wrong = ["History is not identified as Sarah’s afternoon class.","Exercise is mentioned but is one detail, too narrow for the whole routine.","A meal does not fit statistics as the name of a class in this sentence.","Finishing early is not connected to going to bed; the stated plan is dinner.","Nothing in this account suggests that Kevin is always hungry."];
const types=["detail","main_idea","vocabulary","cause_effect","inference"];
const questions=["Which class does Sarah have this afternoon?","What is the main idea of Sarah’s routine?","What does statistics mean in this context?","What will Kevin do if he finishes early?","What can be inferred about Kevin’s breakfast routine?"];
const correct=["Statistics class","Morning routines","A school subject","Meet Sarah for dinner","Breakfast is not a priority"];
const distractors=["History class","Exercise habits","A morning meal","Go to bed early","He is always hungry"];
const evidence=["Sarah has a statistics class at one o’clock.",null,"Sarah has a statistics class at one o’clock.","If Kevin finishes his assignment early, he will meet Sarah for dinner.","Kevin often misses breakfast."];
export function richFixture(score=40) {
  const data=resultFixture(score);
  data.review!.question_reviews!.forEach((q,i)=>{q.legacy_review=false;q.question_type=types[i];q.question=questions[i];q.correct_answer=correct[i];q.selected_answer=q.is_correct?correct[i]:distractors[i];q.explanation=why[i];q.selected_explanation=q.is_correct?null:wrong[i];q.evidence=evidence[i];});
  return data;
}
