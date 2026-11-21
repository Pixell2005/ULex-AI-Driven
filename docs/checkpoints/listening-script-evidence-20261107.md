# Listening saved script evidence checkpoint

The parent is `72a70eeb6cfe98fe3f902a01e699e408ab3ed9f9` on `feature/exercise-feedback-improvement`. This checkpoint covers the saved Listening review projection and its offline tests.

## Files

- `backend/app/services/listening_native.py`
- `backend/tests/test_listening_script_evidence.py`
- `docs/checkpoints/listening-script-evidence-20261107.md`

## Contract

The existing authenticated saved review binds the five question rows to the canonical action and the script and task to the audio receipt. After those checks, the projection returns Q1–Q5 and optional evidence metadata with a SHA-256 hash of the canonical script's UTF-8 bytes. A unique exact quotation gets `ANCHORED` with Unicode code-point offsets. Repeated or overlapping quotations get `AMBIGUOUS` without a position. A main-idea question gets `GLOBAL_CONTEXT` for the entire script. A local excerpt that cannot be safely projected gets `UNAVAILABLE`. Dialogue evidence with a position must come from one spoken turn.

Result, completed recovery and History use the same projection. Legacy plain-script reviews retain their previous read path. The script, question order, answer keys, deterministic grading, Generation, audio pipeline and provider policy remain unchanged. Projection adds no persistence step.

## Offline verification

All eight anchor tests passed, including 36 combinations of six CEFR levels and scores 0/20/40/60/80/100. The tests cover recovery, source and receipt mismatch, forged client metadata, repeated quotes, Unicode, and matching Result and History responses. The Listening regression run had 142 passes and the same two preservation failures as its baseline, with identical failure details.

The relevant Reading tests had 62 passes and five baseline failures. Writing and shared tests had 174 passes and seven baseline failures. Speaking had 45 passes and its known preservation failure. Four of these rerun failures overlap the 15 failures in the [historical checkpoint inventory](../checkpoint-before-exercise-feedback.md). Baseline pins and assertions were preserved.

Tests used synthetic data and mocked services. Live model semantics and audio playback with a real Student session remain unverified. This checkpoint is local and has no production activation.
