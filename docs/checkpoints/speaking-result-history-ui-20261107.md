# Speaking Result and History UI checkpoint

7 November 2026. This local checkpoint follows the Speaking structured corrections backend checkpoint.

Result and History render the same saved Speaking review. The transcript card adds highlights, correction details, priority ordering, and keyboard focus between the transcript and its findings. The interface checks the saved sidecar against the owner, session, level, transcript and review hashes, and exact Unicode spans before showing highlights. Missing or invalid metadata uses the existing transcript and saved assessment. The backend projection remains the authority for receipt, action, material, and snapshot binding.

The existing score header, main card order, navigation, and four criteria were compared against the checkpoint. The UI preserves the saved score and transcript. Wording identifies the independent check as AI and explains partial coverage and transcription uncertainty. Review interactions read saved data and require zero additional provider calls.

## Review results

- Frontend regression had 304 PASS in 14 suites, including 18 new Speaking tests and regression for Writing, Reading, and Listening. TypeScript noEmit and the isolated Vite build passed.
- Five fixtures matched the backend contract. Desktop and 390 px mobile checks used synthetic data and covered keyboard focus, overlap, exact transcript display, and legacy and invalid sidecar fallback.
- The seven Writing baseline failures and 15 historical preservation failures remain recorded. The known Speaking inventory preservation failure is recorded in the backend checkpoint. The review preserved the existing assertions and pins.
- The UI and the quality of GPT judgments have only offline fixture evidence. Semantic completeness and budget sufficiency for every 20-finding case remain unverified live.

## Commit files

- `frontend/src/components/ResultExperience.tsx`
- `frontend/src/components/SpeakingCorrections.tsx`
- `frontend/src/components/SpeakingSavedResult.tsx`
- `frontend/src/lib/backend.ts`
- `frontend/src/lib/speaking-corrections.ts`
- `frontend/src/lib/speaking-review.ts`
- `frontend/src/pages/student/PracticeDetail.tsx`
- `frontend/tests/speaking-corrections-fixture.ts`
- `frontend/tests/speaking-corrections-pages.test.tsx`
- `frontend/tests/speaking-corrections-ui.test.tsx`
- `docs/checkpoints/speaking-result-history-ui-20261107.md`
