# Reading Result and History UI checkpoint

This checkpoint follows the Reading evidence anchor backend commit. The saved Reading passage and Answer Review keep their existing positions. The score header, navigation, main cards and order of the five questions are preserved. Writing and Speaking continue to use their existing render paths.

## Files

- `frontend/src/components/LearningReview.tsx`
- `frontend/src/components/ReadingSavedContext.tsx`
- `frontend/src/components/ResultExperience.tsx`
- `frontend/src/lib/backend.ts`
- `frontend/src/components/ReadingResultReview.tsx`
- `frontend/src/lib/reading-evidence.ts`
- `frontend/tests/reading-evidence-fixture.ts`
- `frontend/tests/reading-evidence-pages.test.tsx`
- `frontend/tests/reading-evidence-ui.test.tsx`
- `docs/checkpoints/reading-result-history-ui-20261107.md`

## Contract

The UI validates the canonical passage hash, question identity, evidence status, exact quote, and Unicode code-point and grapheme boundaries before showing an inline highlight. It offers a quote without a jump for ambiguous evidence and a passage-level focus target for global evidence. Unsupported or invalid anchor metadata uses the unavailable state. Legacy History can still show saved review content without anchor metadata.

## Offline verification

TypeScript and the Vite build passed. All 327 tests across 16 frontend suites passed, including 23 new Reading tests. A synthetic backend Result and History response passed the frontend validator for all four evidence statuses. The previous browser checks at 1280 and 390 pixels used synthetic fixtures. They verified the layout, exact passage text and keyboard interaction. The rebuilt JavaScript and CSS match the reviewed build byte for byte.

Live rendering, production parity and model judgment quality are unverified.
