# Dynamic Result & Evaluation experience

Verdict: **BLOCKED for the complete requested semantic-explanation contract.** The dynamic Result UI, coherent performance model and safe educational review are implemented and tested. They do not constitute verified semantic reasons for every correct answer and distractor. That remaining requirement cannot be claimed complete from the currently persisted data within the instruction to preserve generation/persistence and make no provider calls.

Baseline: `development`, HEAD `4be1b92`. The working tree already contained extensive tracked and untracked work from previous phases. This task preserves that work; nothing was committed, pushed or deployed. No live account, database or provider requests were made.

## 1. Previous flat/template problems and data audit

The header always celebrated completion. The page used separate 80/65 score thresholds, duplicated the skill initial, omitted objective correct/total counts and displayed generic comprehension bars. Strengths came from aggregate strings such as “Good comprehension” even for a low score. The summary carried an AI badge despite objective feedback being deterministic. Every question used the same stored-answer comparison and nearly identical tip. Navigation used `navigate(-3)`, which depended on unrelated browser history.

Available data: authorized saved score, skill, feedback, strengths, improvements, aggregate breakdown, validated objective question text, selected/correct answer text, correctness, actual count, literal source context where recoverable; productive review has four actual rubric scores, feedback, exact student excerpts, corrections and learning examples. Listening can include a post-completion transcript. Speaking feedback is transcript-only.

Unavailable data: persisted Reading generator question type, semantic explanation, distractor rejection reasons and verifier evidence provenance. Migration 006 writes question text/options/key/passage, without those fields; the existing completed-review query also does not return them. Material/chapter titles previously destructured by Result are absent from that API response. No additional history query was added. No improvement-over-time claim is made.

## 2. Canonical performance model

`performance()` is the single Result presentation scale:

| Saved score | Label |
| --- | --- |
| 90–100 | Excellent |
| 75–89 | Strong |
| 60–74 | Developing |
| 40–59 | Needs more practice |
| 0–39 | Needs focused practice |

Header, score status/color, summary and productive criterion interpretation use this scale. The backend scoring formula is unchanged. Correctness counts come from the validated review, not from reverse-calculating a count from the score. A score/count discrepancy greater than rounding tolerance omits that objective review and shows the saved aggregate result without contradictory details.

## 3. Dynamic completion and score behavior

High scores receive “Excellent work!” or “Strong work!”; other scores receive supportive “Practice complete” and an appropriate next-focus message. No confetti or improvement claim. Score remains prominent, accompanied by the skill and canonical status. Objective correct/total appears only when actual validated counts agree with the saved score. Productive attempts do not invent question counts.

## 4. Breakdown behavior

Objective outcomes show correct/incorrect for a single question, or actual correct/total counts for repeated focus groups. No synthetic precision bars or mastery claims. Explicit question wording can identify Detail, Main Idea, Vocabulary, Cause & Effect or Inference as a **review focus**, not authoritative generator metadata. Ambiguous wording remains “Question review”; no category is assigned by question position. The UI discloses the origin and limited meaning of these labels.

Productive breakdown uses the actual four criterion scores. Historical attempts without detailed review do not invent a rubric or category counts.

## 5. What went well

Objective strengths name the actual correctly answered question numbers and up to two recognizable focus groups with correct/total counts. Zero correct uses factual completion as the starting point. Productive strengths use existing criterion observations for criteria scoring at least 60, limited to two; otherwise completion is the baseline. Generic historical “Good comprehension” is suppressed; low historical scores do not reuse unsupported aggregate praise.

## 6. Needs more practice

Missed questions determine up to three distinct review-focus priorities. Unknown focus receives source-comparison guidance. All-correct attempts explicitly say all answers were correct and suggest explaining choices in another practice, without inventing a weakness. Productive priorities use actual rubric tips ordered by criterion score, limited to three. Reading guidance contains no audio/replay wording.

## 7. Learning summary

“Learning feedback” replaces the misleading AI badge. Objective summaries combine canonical performance wording, actual correct/total, successful focus groups and missed question numbers with the first priority. Productive summaries state the evaluation basis and use actual criterion advice; detailed corrections remain the existing provider-generated evaluation. Historical feedback remains archived data with an unavailable-details note. No additional provider/API request is used for wording.

## 8. Per-question explanation strategy and remaining blocker

Every card identifies the actual correct answer, acknowledges the selected answer when wrong, and gives a focus-specific comparison strategy. Detail guides fact checking; Main Idea distinguishes whole-text coverage from one detail; Vocabulary asks for contextual substitution; Cause & Effect checks causal direction; Inference requires source clues rather than assumptions. A literal quote is labelled context. The UI never invents a claim that a distractor is absent, a causal link is proven, or an inference follows from a quote merely containing an answer phrase. Developer language, keys and verifier codes are not displayed.

**Not completed:** a verified, content-specific semantic “why this answer is correct / why your distractor is unsupported” explanation for every question. Existing persisted review data cannot reliably establish those relationships, especially paraphrase, main idea and inference. Question wording cannot supply semantic entailment. The implemented text therefore gives honest answer-specific comparison guidance rather than fabricated reasoning. Completing that requirement would need an explicitly authorized approach to retaining validated generation-time semantic explanation/evidence metadata (and a historical-record fallback), or another approved grounding approach. A new provider call has not been proven unavoidable and was not made. Generation and persistence were left intact.

## 9. Review UI

Each question has its own bordered card, question number, explicit textual correctness marker and selected answer. Incorrect answers also show the correct answer outside the collapsible section. Expanded content contains review focus, learning guidance, source context and a practice tip. Correct cards keep the selected correct answer visible without redundant repetition.

## 10. Adaptive density

Incorrect reviews start expanded; correct reviews start compact. Native `<details>/<summary>` supports keyboard interaction and does not hide essential correctness. Long answers and source context wrap in one column and remain ordinary text. The shared component also improves History detail review without introducing a data fetch.

## 11. Practice tips

Two deterministic variants per focus, selected by question index and outcome. All questions, including correct ones, receive a tip. Listening adds audio checking only when a transcript is available; Reading does not. Substitution uses word boundaries, preserving “context” rather than accidentally rewriting part of the word. No random praise, provider generation or extra API call.

## 12. Skill-aware wording

Reading refers to passage/source reasoning. Listening uses transcript comparison and relevant audio replay. Writing uses actual written-response rubric observations and corrections. Speaking explicitly states that content and language of the transcript are evaluated; no pronunciation, accent, intonation, speed or audio-quality judgment is added. Productive AI examples remain labelled as examples. Missing historical details are not reconstructed.

## 13. Micro-interactions

The score card enters once with a 350 ms opacity/4 px translation. Native expand/collapse responds immediately. Existing button hover states remain. Reduced-motion removes the score animation and transitions; no repeated or decorative animation.

## 14. Mobile and accessibility

Wrapping score layout, one-column review, responsive two-column outcome/strength cards, minimum 44 px navigation/summary targets and visible keyboard focus. Correctness uses text and symbols in addition to color. React renders answers/context as text, with no HTML injection. Browser acceptance uses synthetic data only: 360/768/1366 px, six scores, two motion preferences, long options/context, native Enter toggle; additional mobile checks cover Listening/Writing/Speaking. Screenshots were inspected; all tested layouts had no horizontal overflow.

## 15. Security and preservation

Result continues retrieving the completed review through `getPracticeReview`; navigation-only scores are rejected. The verified user/session pair, render-time identity check, effect cancellation, logout/account-switch and late-response handling remain. No direct browser question-table query was added. The unchanged backend authenticates, requires Student ownership and rejects incomplete review before reading protected questions. Existing wrong-owner, incomplete and malformed review regressions pass in the backend suite. Before completion, this task adds no answer, explanation or context exposure.

Hash verification: 49 backend/migration/Exercise/Reading workspace files unchanged, including score math, keys, generation, verifier, passage selection/variety, auth, idempotency and persistence. No completed records or CEFR/progress/recommendation behavior changed. CTAs only navigate to `/student/practice` and `/student/history`; no automatic generation or progress write.

## 16. Regression results

Final evidence is in the adjacent `dynamic-result-*` logs/JSON artifacts. Backend: **393 tests PASS**. Reliability fault-injection evidence: **91 PASS** observations, with R-01–R-13 relevant regression exercised by the unchanged full backend/frontend suites. Frontend: **304 tests PASS across 22 files**. Result-specific matrix adds **36 tests** covering six scores across four skills, five focuses with both outcomes, counts, all/mixed/wrong reviews, malformed consistency, safe navigation, long content/text injection and the context-word regression. Existing review and identity tests retain their security checks; only display-copy expectations and an internally inconsistent synthetic fixture were corrected.

Browser: 39 synthetic scenarios PASS, zero failures. TypeScript PASS; Python compile PASS; production build PASS; `git diff --check` PASS. Existing Vite native-config and >500 kB bundle warnings remain. SQL/PGlite SKIPPED as instructed: no query, persistence or SQL changes. Real provider/live mutation/live-account checks NOT RUN. No payment or paid flow was triggered.

## 17. Exact task files

Existing production files edited:

- `frontend/src/pages/student/Result.tsx`
- `frontend/src/components/LearningReview.tsx` (already untracked at task start)

New production files:

- `frontend/src/components/ResultExperience.tsx`
- `frontend/src/components/result-experience.css`
- `frontend/src/lib/resultExperience.ts`

Existing tests edited for the intentional display changes, preserving access assertions:

- `frontend/tests/critical-reliability-result.test.tsx`
- `frontend/tests/phase16f2-review.test.tsx`

New synthetic tests/preview:

- `frontend/tests/dynamic-result.test.tsx`
- `frontend/tests/dynamic-result-fixtures.ts`
- `frontend/tests/dynamic-result-preview.html`
- `frontend/tests/dynamic-result-preview.tsx`

Documentation/check artifacts created:

- `docs/dynamic-result-evaluation-experience.md`
- `docs/dynamic-result-baseline.json` (protected-file hashes; review component already edited when captured, so preservation claims exclude it)
- `docs/dynamic-result-preservation.json`
- `docs/dynamic-result-backend-check.py`
- `docs/dynamic-result-evidence-redirect.cjs`
- `docs/dynamic-result-browser-check.mjs`
- `docs/dynamic-result-backend-tests.log`
- `docs/dynamic-result-frontend-tests.log`
- `docs/dynamic-result-build.log`
- `docs/dynamic-result-diff-check.log`
- `docs/dynamic-result-browser-evidence.json`
- `docs/dynamic-result-mobile.png`
- `docs/dynamic-result-desktop.png`
- `docs/dynamic-result-suite-phase16f2b-audit-evidence.json`
- `docs/dynamic-result-frontend-evidence.json`

No backend production, schema, migration, provider contract, generation or persistence file was edited by this task.
