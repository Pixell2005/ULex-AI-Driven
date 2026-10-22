# Writing v5 feedback and Student experience

This is an offline presentation and evaluator-instruction improvement. Review v5 revision 2, the strict provider schema, rubric, score weighting, half-up calculation, minimum 20-word submission, evidence resolution and persistence are unchanged. Historical saved results, including the score-83 v5 review and score-85 v3 review, are not rewritten.

## Student view

Result and History use the same v5 component:

1. **What went well:** at most two explicit criterion strengths. When a strength is null, a NO_ISSUE criterion with a demonstrated-achievement performance basis may contribute its **unchanged observation**, labelled “From your score explanation”. The UI copies text; it does not generate a paraphrase, certify semantic truth or write a strength back to storage. If neither source exists, it says that no separate strength was recorded.
2. **What to improve:** up to three supported targets; observed issues appear before developmental targets, with lower criterion scores first within a group. This is display ordering, not rescoring. Up to two existing corrections per target show original words, suggested text and the saved explanation. All remaining corrections stay available in detail. A developmental target is explicitly labelled as a skill to build, not an error.
3. **Next learning goal:** one or two clearly labelled practice ideas tied to those targets. With a correction, write a new sentence and check meaning; otherwise revise using the saved guidance and task. If there is no supported target, an optional new response to the same task is offered without inventing a weakness. There is no provider action or new exercise generation in this presentation.
4. Four native expandable criterion panels retain scores, band labels, full explanations, guidance and corrections. Nested details retain exact evidence, task expectation, CEFR descriptor and performance basis. Task requirements, relevance, coverage and provisional rubric information remain accessible.

Native `details`/`summary` controls provide browser keyboard semantics. Responsive padding, wrapping and minimum-width rules support narrow layouts and long text without cutting feedback. DOM tests do not substitute for testing real devices or assistive technology.

The false “Saved feedback; detailed review unavailable” message came from checking only objective question rows and legacy `criteria_reviews`. V5 stores its criteria in `ai_assessment`. The legacy summary is now bypassed only for a validated v5 review, which supplies its own summary and details. Invalid v5 data still uses the existing safe unavailable path. History similarly avoids duplicating the old generic sections for valid v5 reviews.

## Feedback policy in the existing prompt

The full authorized answer, persisted task and CEFR snapshot remain authoritative. CEFR is a performance standard, not an age category. All six levels use simple, friendly English: short sentences, familiar words, specific observations and practical advice. Simple sentences that meet the task are not penalized. No age metadata, length penalty, score gate or mandatory field was added.

The instructions distinguish third-person singular present-tense agreement from **modal + base verb**, which applies to singular and plural subjects. They ask for a real strength when supported, and explain what observation, task relation and guidance should each do. Original quotations come from resolved evidence. Any additional example or paraphrase must be labelled, not described as the Student's original words.

These are instructions, not a new deterministic grammar checker. No four-operation grammar reconstruction was restored. The AI still makes academic judgments and natural-language suggestions. Exact provenance and schema validation cannot prove that every free-text explanation is true.

## Illustrative feedback for Teacher review

The following are authored synthetic examples, not provider outputs, new Student answers, saved reviews or new scoring rules. The same clear English is used throughout. Teachers must validate both standards and advice.

| Level and task demand | What went well | What to improve / why | Next learning goal |
| --- | --- | --- | --- |
| A1: describe a familiar place with the requested basic details | “You name the place and give clear details. Your short sentences fit this task.” | If the answer actually contains an agreement error: “Use **is** with one room. Example: **The room is small.** This is an example, not a quote from your answer.” | “Write two short sentences about another place. Check each subject and verb.” |
| B1: explain an idea, give reasons and a relevant example | “You explain your idea and show why it matters. Your example helps the reader follow your point.” | If a modal error is present: “After **may**, use the base verb. This rule is the same for one person and several people.” The original and correction must use the actual evidence selected for that answer. | “Write one new sentence with **may**. Check the verb after it.” |
| C1: compare alternatives, weigh trade-offs and qualify a conclusion | “You explain both choices and connect your reasons. Your main point is clear.” | If the conclusion overlooks a real limitation: “Your final choice is clear. Explain when the other choice could work better. This will make your comparison more balanced.” This is a developmental target, not a fabricated grammar correction. | “Add one condition that could change your choice. Check that it follows from the reasons you gave.” |

An A1 answer does not need C1 argumentation. A C1 answer does not earn a high score merely because it has long sentences. Correct, weak, partially correct and off-topic responses remain assessable under the unchanged criterion rules. A non-perfect score never forces a correction.

## Verification and preservation approach

Offline tests exercise the actual v5 evaluator, strict schema, production parser, request-local evidence resolution, SDK MockTransport, two-call budget, zero SDK retries, saved-review readers and frontend Result/History paths. Existing tests cover weak, off-topic and uncertain cases, historical reviews, invalid provenance and no completion after assessment rejection. New checks cover full-answer/CEFR transmission, truthful example labelling, empty strengths, verbatim strengths/observations, progressive disclosure, long escaped text and safe invalid-review presentation.

Preservation comparisons use a separate exact hash-pinned prompt/presentation delta. Historical manifests and snapshots stay unchanged, unknown modifications are not normalized, and historical source bytes are never executed as implementation.

Remaining risks: model explanations may still misstate a rule or quote words not actually present despite the improved prompt. Existing historical prose is preserved, including imperfect explanations. Copying a validated observation is not independent academic verification. Numerical CEFR calibration and feedback usefulness require Teacher review; no live provider validation or real Result/History test is implied by offline passes. A future real pilot requires a restarted source-attested backend and fresh authorization; stopped campaigns must remain stopped.
