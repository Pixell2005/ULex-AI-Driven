# ULex Listening Phase L1 — Source/script hardening

Branch: `backup/reading-phase16f-stable`  
Baseline commit: `25aef79ae78e112511239804145a660c2fa4dbc9`  
Audit baseline: [Listening current-state audit](listening-current-state-audit.md)  
Verification: 11 October 2026; offline tests with synthetic material and mocked transports.

## Audited source-ID flow

Previously the Listening provider selected `passage_source_ids` from the source catalogue. The shared resolver sorted the selected IDs and joined their text with newlines. It did not require adjacency and accepted a provider-supplied `script` when selectors were missing. Exact individual citations therefore did not prove the provenance or coherence of the entire script.

L1 bypasses that resolver for Listening. The server selects and validates the script before provider setup. The provider receives this fixed script and its evidence catalogue and generates questions only. Top-ups use the same script. The shared resolver remains unchanged for existing callers/tests; it is no longer called by the hardened Listening generation flow.

## Implemented behavior

1. Existing material authorization and Active-profile checks precede private PDF extraction. Selection uses the verified profile CEFR, not the Student's request-level field.
2. The Listening-only selector examines at most 50,000 extracted characters and 600 units. It records source offsets, partitions contiguous runs, and selects a bounded interval deterministically from owner/material/action/CEFR. The result is exactly `source[start:end]`, preserving wording and internal whitespace. No separator is inserted and no AI rewrites the text.
3. Page counters, URLs, metadata labels, section/task headers, numbered exercise directions and detected instructions end a run. Blank paragraph boundaries conservatively separate contexts. Excluded content is never removed and then bridged to another unit. Complete dialogue turns and prose sentences are supported; dialogue windows begin at a speaker turn.
4. Scripts require at least two units, 16 words and 60 characters; maximum length remains 3,000 characters. A local bounded suitability gate checks Latin-letter coverage, English function-word evidence and common non-English markers, both locally and across the excerpt. Clearly non-English, ambiguous, instruction-only and unreadable content fail closed with the existing controlled HTTP 422 before question generation/TTS.
5. The normal provider contract returns questions only. A legacy `script` field is accepted only when it equals the complete server-selected script exactly. Supplied `passage_source_ids` must equal the complete, ordered catalogue for that script. Missing, duplicate, reordered, non-adjacent, unknown or subset selectors cannot select/compose a replacement. A provider `passage` replacement is rejected. Legacy exact question quotes continue through the unchanged evidence/answer validators; they cannot authorize a replacement script.
6. The route additionally checks that the generated script equals its selected private-PDF excerpt before persistence. The session-audio endpoint locally validates the saved script before synthesis and returns a controlled 422 for unsuitable content without calling TTS.

## Preserved behavior and privacy

- Verified CEFR, within-level score adaptation, five-question blueprints, candidate retention/top-up, three-call maximum and bounded history preferences remain in place. No Reading semantic verifier is invoked for Listening.
- Existing backend scoring, owner checks, answer-key protection, atomic generation/completion, Result, History and Progress code remain unchanged.
- The private script uses the existing server-only `exercise_questions.reading_passage` storage and existing persistence RPC. The generation response still returns `script: null`, with questions/options but no `correct_index`. Completed owner review retains the existing transcript behavior.
- TTS still uses the saved script/CEFR and the existing MP3 service/response. Voice, speed, audio caching and frontend player behavior were not changed.
- No migration is needed: the existing private passage field and RPC already store the exact bounded script.

## Reading preservation

All seven `reading*.py` source files, shared exercise-design/evidence resolution, all 76 tracked frontend source files and all 15 tracked Supabase files match the task baseline hashes. Dedicated Reading generation functions remain AST-identical. The shared message builder adds only an early Listening dispatch; its Reading branch and remaining previous AST are unchanged.

Three historical preservation tests now remove only that exact new Listening dispatch before comparing their previous function hashes. This is an exact AST normalization, not an exemption for arbitrary changes. The new L1 test also checks the previous complete message-builder AST after that normalization. Existing Reading behavioral regressions remain in the full suite.

## Offline acceptance evidence

| Check | Result |
| --- | --- |
| New L1 tests | 25 PASS, included in backend total |
| Full backend suite | 461 PASS; 0 failures/errors |
| Full frontend suite | 316 PASS across 23 files |
| TypeScript `tsc --noEmit` | PASS, exit 0 |
| Python `compileall -q app tests` | PASS, exit 0 |
| Vite production build | PASS, exit 0 |
| `git diff --check` | PASS, exit 0 |
| Real provider calls | 0 |
| Live database/Storage changes | 0 |

Tests cover coherent dialogue/prose, exact source offsets and whitespace, invalid/non-adjacent ID rejection, metadata/instruction boundaries, separate paragraphs, accepted English, clearly rejected Indonesian/Spanish/French/non-Latin content, mixed-language boundaries, retained room/time/quantity/decimal numbers, bounded output, deterministic actions, questions-only generation, unchanged top-up script/catalogue, five questions, CEFR/history, and Reading selector/verifier isolation. Route tests cover authorization before PDF/provider work, verified-profile CEFR, private persistence, safe response projection, provenance mismatch rejection, unsuitable-PDF rejection before generation, and unsuitable saved scripts rejected before TTS. Existing tests verify valid session audio, owner denial, scoring and completion.

Evidence: [check summary](listening-l1-checks.json), [baseline hashes](listening-l1-baseline.json), [backend log](listening-l1-backend.log), [frontend log](listening-l1-frontend.log), [frontend observations](listening-l1-frontend-evidence.json), [TypeScript log](listening-l1-typescript.log), [compile log](listening-l1-compile.log), [build log](listening-l1-build.log), [diff log](listening-l1-diff.log). Full-suite backend evidence writes use the `listening-l1-suite-` namespace. The existing frontend suite regenerates its synthetic `phase16f2b-frontend-evidence.json` output; a copy is retained under the L1 namespace.

Build warnings are existing JSON-import-attribute and large-chunk notices. Git also reports the configured LF/CRLF conversion notice for `tts.py`; the whitespace check passes.

## Exact source/test changes

Production:

- Added `backend/app/services/listening_source.py`: bounded selection, source offsets, artifact/language gates, exact provenance binding and Listening-only prompt.
- Updated `backend/app/services/openai_service.py`: Listening dispatch, pre-provider selection and exact script binding.
- Updated `backend/app/routes/ai.py`: selection from the authorized full private PDF and pre-persistence script equality check.
- Updated `backend/app/routes/tts.py`: pre-synthesis saved-script suitability gate.

Tests:

- Added `backend/tests/test_listening_source.py`.
- Updated `backend/tests/generation_test_support.py`, `test_reading_passage_variety.py`, `test_reading_reference_cardinality.py`, and `test_reading_verifier_observability.py`: exact Listening-dispatch normalization for existing preservation assertions.
- Updated `backend/tests/test_evidence_reference_investigation.py`: expect Listening replacement rejection before answer grounding.
- Updated `backend/tests/test_phase16e2a_security.py`: suitable English PDF/script for the Listening fixture; default fixtures for other skills retain their previous text.

Documentation/evidence: this report, the L1 baseline/check summary, offline backend runner, task-scoped logs and synthetic suite evidence. No frontend production file, Reading selector/semantic file, scoring/persistence source or migration changed. No commit, push or deployment was performed.

## Limits and controlled-test preparation

The local language gate is conservative suitability screening. It cannot certify all languages, resolve every ambiguous word or identify every possible instructional phrasing. Short/fragmented English, unusually formatted speaker labels and PDF line wrapping without sentence punctuation can be rejected. The scan bounds can exclude usable text later in a long PDF. Exactness refers to extracted PDF text; extractor ordering/OCR errors are not repaired.

Contiguity and structural boundaries prevent sentence stitching; they do not independently certify semantic discourse coherence or CEFR readability. Questions retain CEFR personalization, while Teacher wording remains unsimplified.

Existing historical sessions are not rewritten or retroactively assigned source provenance. The new TTS gate checks their local suitability; it cannot prove how an older saved script was originally generated. Use a fresh action/session to accept the L1 generation architecture.

Real-provider generation, spoken-audio accuracy, device playback and current live RLS were not exercised. These remain controlled-test checks, not offline PASS claims. No paid flow was run.

For a future explicitly authorized controlled test:

1. Use an enrolled Student and an authorized Teacher PDF with a complete English prose/dialogue section; start a fresh Listening action.
2. Confirm five questions, profile CEFR, playable audio and no script/answer key in the pre-completion browser response.
3. Compare the completed transcript against one contiguous excerpt of the extracted Teacher PDF, including quantities and speaker order.
4. Submit answers and confirm backend score, Result transcript, History and Progress; test mobile playback separately.
5. Use an instruction-only/non-English fixture and confirm controlled rejection before TTS. Keep Reading regression evidence unchanged.

LISTENING SOURCE HARDENING COMPLETE — READY FOR CONTROLLED TEST
