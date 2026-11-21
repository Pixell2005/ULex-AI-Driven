# Reading evidence anchor checkpoint

The parent is `225e4f5555cde295548629ec5bfc300fcae84413` on `feature/exercise-feedback-improvement`. This checkpoint covers the saved Reading review projection and its offline regression tests.

## Files

- `backend/app/services/reading_native.py`
- `backend/tests/test_reading_evidence_anchor.py`
- `docs/checkpoints/reading-evidence-anchor-20261107.md`

## Contract

An authenticated native Reading review can project optional evidence metadata after the existing saved-session and material binding checks. A unique exact quote gets `ANCHORED` with Unicode code-point offsets and a SHA-256 hash of the canonical passage. Repeated or overlapping occurrences get `AMBIGUOUS` with no position. A whole-passage question gets `GLOBAL_CONTEXT`. Evidence that cannot be safely projected gets `UNAVAILABLE`. Existing legacy review fallbacks remain available.

The evidence is computed when the saved review is projected. The stored binding, review hash, five question positions, answer keys, deterministic scoring, Generation, V1 SQL and provider policy are unchanged.

## Offline verification

All eight anchor tests passed, including the 36 combinations of six CEFR levels and six scores. Synthetic tests also checked Result and History payload equality, completion recovery, owner and material binding, exact Unicode slices, and the rejection of forged client evidence. The Reading regression run had 54 passes and the same five failures as the parent baseline, including matching failure details.

The Writing and shared backend suite had 174 passes and seven baseline failures. The Speaking suite had 45 passes and its known preservation failure. Two failures from these reruns are also in the list of 15 historical preservation failures. No baseline pins or assertions were changed. See [the earlier checkpoint](../checkpoint-before-exercise-feedback.md) for the historical inventory.

This evidence covers projection and client binding with synthetic fixtures. Live model semantics, production parity and deployment are unverified.
