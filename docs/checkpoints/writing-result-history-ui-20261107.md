# Writing Result and History UI — local checkpoint

Date: 7 November 2026. Branch: `feature/exercise-feedback-improvement`.

This commit follows the [Writing structured-corrections checkpoint](writing-structured-corrections-20261107.md). Both stages are reviewed **offline only**, have not been deployed, and do not authorize live evaluation or data changes.

## Presentation and compatibility

- Inline annotations are inside the existing What to improve card. Navigation, the score-header container and number, main card order, Result flow and History flow are preserved. Card content can expand; this is not a claim that every pixel or card height is unchanged.
- The authoritative original answer is rendered unchanged. Metadata is checked against the authenticated session/owner, saved task/material/CEFR, canonical hashes and exact Unicode code-point spans before highlighting. Grapheme-unsafe or otherwise unconfirmed metadata falls back to the original text and saved assessment without highlights.
- Repeated occurrences retain their positions. Same-span issues share a highlight; overlaps produce non-overlapping display segments without nested buttons. Details contain category, original, suggestion, explanation and priority, with five initial findings and Show All/Show Less.
- Keyboard focus works from highlight to detail and back. Category labels, partial coverage and no-error states do not claim that every language error was found. AI output is React text, not executable HTML.
- What went well uses recorded strengths only. Identical summary strengths are deduplicated; the criterion detail remains available. Task requirements use saved statuses and actual evidence rather than frontend inference.
- Writing labels use the validated saved rubric: e.g. 75 is Developing. Old reviews without the pinned rubric receive a neutral saved-score label. Other skills keep their existing label policy.
- Result and History use the same saved projection and Writing component. No provider requests, reevaluation, new persistence or History backfill are added. Legacy History without correction metadata remains accessible.

## Constraints retained

Semantic status remains **`MODEL_SELF_CHECK_ONLY`**. There is no independent semantic verifier. GPT-5.5 still uses at most two evaluator attempts with the existing repair opportunity. Scores, rubric, weights and old History are unchanged.

The seven targeted backend failures and the 15 historical preservation failures described in the backend checkpoint remain unresolved. No test, pin or hash was changed to make those baselines pass. This UI checkpoint is not a declaration that the whole repository is stable or production-ready.

## Offline evidence

- Focused frontend rerun: **286 PASS, 0 FAIL** in 12 suites.
- TypeScript noEmit and the isolated Vite production-mode build passed during UI acceptance; pre-commit checks retain the same reviewed source hashes and verify these checks again.
- Relevant backend contract acceptance: **25 PASS**. The broader pre-commit backend rerun retains **174 PASS / 7 baseline FAIL**, with no new failing IDs.
- Prior isolated headless-browser acceptance covered Enter, Space, Escape, Show Less, unchanged original text, zero nested buttons and zero external requests. Real CSS viewports 1280 px and 390 px had no horizontal overflow, including long-token stress.
- Actual Result/History route tests use authenticated-GET mocks and check that both pages render the same saved findings without a provider call.

Browser screenshots and diagnostic evidence remain local, synthetic artifacts; they are not committed. No human screen-reader review, live runtime acceptance, or live GPT quality acceptance is claimed. No application server was restarted or deployed for this checkpoint.

## UI implementation manifest

This commit contains these 16 implementation/test files plus this document:

- `frontend/src/components/LearningReview.tsx`
- `frontend/src/components/ResultExperience.tsx`
- `frontend/src/components/WritingCorrections.tsx`
- `frontend/src/components/WritingReviewAIFirst.tsx`
- `frontend/src/components/writing-corrections.css`
- `frontend/src/lib/backend.ts`
- `frontend/src/lib/resultExperience.ts`
- `frontend/src/lib/writing-band.ts`
- `frontend/src/lib/writing-corrections.ts`
- `frontend/src/pages/student/PracticeDetail.tsx`
- `frontend/src/pages/student/Result.tsx`
- `frontend/tests/dynamic-result.test.tsx`
- `frontend/tests/writing-corrections-fixture.ts`
- `frontend/tests/writing-corrections-pages.test.tsx`
- `frontend/tests/writing-corrections-ui.test.tsx`
- `frontend/tests/writing-feedback-experience.test.tsx`

The two existing frontend assertions were updated only for the approved Writing presentation changes: legacy Writing cannot infer a global band, and a missing strength cannot be manufactured from the score explanation. Other-skill expectations, saved-score checks and negative controls are retained. All backend Stage 1 bytes remain unchanged by the UI stage.

Speaking implementation is a separate next task and is not started by this checkpoint. No push, production operation or deployment is included.
