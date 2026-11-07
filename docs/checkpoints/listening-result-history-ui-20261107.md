# Listening Result and History UI checkpoint

This checkpoint follows the Listening saved script evidence backend commit. Result and Practice Detail consume the same authenticated saved review and retain the score header, existing cards, question order, navigation and explicit audio control.

## Files

- `frontend/src/components/LearningReview.tsx`
- `frontend/src/components/ListeningResultReview.tsx`
- `frontend/src/components/ResultExperience.tsx`
- `frontend/src/lib/backend.ts`
- `frontend/src/lib/listening-evidence.ts`
- `frontend/src/lib/review.ts`
- `frontend/tests/listening-evidence-fixture.ts`
- `frontend/tests/listening-evidence-pages.test.tsx`
- `frontend/tests/listening-evidence-ui.test.tsx`
- `docs/checkpoints/listening-result-history-ui-20261107.md`

## Review and evidence

The browser checks question identity, metadata version and scope, SHA-256, the exact Unicode code-point slice, uniqueness, grapheme boundaries and dialogue boundaries before placing a highlight. Repeated quotations and whole-script questions do not receive local positions. Unavailable evidence leaves the saved score, answers and valid explanations visible. Legacy plain-script reviews show the saved answers and a limited explanation notice. The interface does not invent a rationale for a missing distractor explanation.

The shared renderers use the new paths only for Listening. Highlight navigation and reading the script do not fetch audio. The existing audio control retains its explicit action and request behavior.

## Offline verification

TypeScript, isolated Vite build and all 374 frontend tests passed. This includes 24 new Listening tests and the 327 tests previously run at the Reading checkpoint. The six legacy failures observed during UI development pass with the limited-review fallback. The authenticated ASGI fixture and frontend verifier agree on all four evidence statuses. Chrome fixture checks at 1280 and 390 pixels passed for layout, exact script text, keyboard focus and mobile overflow.

Browser evidence used synthetic data. Production rendering, live audio playback and model judgment quality remain unverified.
