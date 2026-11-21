# Listening L4: source quality and natural delivery

## Scope and baseline

Branch: `backup/reading-phase16f-stable`. HEAD: `25aef79ae78e112511239804145a660c2fa4dbc9`. The checkout already contained uncommitted work from earlier tasks. This report describes incremental L4 changes against `docs/listening-l4-baseline.json`, rather than attributing all working-tree changes to L4.

No real AI/TTS request, live Supabase mutation, deployment, commit or push was performed. Reading, Listening L2, the repaired MP3 frame/sample implementation, the frontend and migrations 001–009 remain unchanged against the task baseline. No migration or dependency change is needed.

## 1. Why the glossary could pass

The earlier pipeline was private authorized PDF extraction → bounded physical pieces → safe runs → complete sentence/turn reconstruction → English, length, proposition and CEFR relationship gates → seeded exact interval → generation → semantic verification → persistence → session audio.

Its gates established readable English and enough apparent facts, but did not establish connected discourse. Lowercase headwords, POS labels and definitions could behave like wrapped sentence fragments. Punctuated definitions contributed terminal sentences and distinct propositions; definitions containing function words and relationship cues could satisfy the language/B1 checks. A valid prose preface could provide an independent beginning. There was no repeated dictionary-pattern rejection or natural-content ranking. Semantic question verification can confirm answers from such a script, but cannot make that script a natural Listening passage.

## 2. Structural reference detection

`listening_quality.reference_ranges` examines at most 50,000 characters and 600 nonempty lines. It returns excluded intervals, never replacement text. Repeated neighboring headword/POS/definition patterns require at least two entries; a POS word alone is insufficient. Three neighboring compact or vertical dictionary definitions and repeated term/meaning/example label structures are reference patterns. Repeated bullet/number/option entries, tables and four consecutive bare short terms are excluded structurally.

The fixed POS and definition-prefix patterns describe grammar/document structure. There is no dictionary of observed headwords. Tests use invented terms. Compact entries require distinct headwords so returning speaker labels such as Sarah/Kevin/Sarah do not become dictionary entries merely because turns start with “A …”. Wrapped definitions and missing terminal punctuation cannot turn a glossary into a valid connected passage. Existing instruction, metadata, answer-section and language checks remain in force. A glossary-only source fails with the existing controlled source/generation 422 before obtaining a provider client.

## 3. Natural ranking and quality

Each candidate must still satisfy L1/context suitability and the existing five-question depth/B1 relationship gate. New local assessment uses reasonable sentence lengths, repeated lexical topics/referential starts, distinct statements and connected sentence density. Four-or-more-sentence prose needs at least 25% measured continuity; at least 65% of sentences must have 4–60 words. These are conservative local signals, not linguistic certification.

Ranking is lexicographic: coherent explicit multi-speaker dialogue, natural narrative/descriptive prose, then connected explanatory prose. Within a tier, a bounded score combines continuity, unique sentence density and sentence-length suitability. The explanatory classification uses a small grammatical signal; it is not a semantic model. The owner/material/action/CEFR seed chooses only among equally ranked candidates. Novelty cannot promote excluded or lower-ranked content. Reusing the only suitable natural excerpt is allowed. L2 question-history and provider-call limits remain unchanged.

## 4. Exact provenance and complete context

Excluded reference intervals are hard boundaries before reconstruction. Unrelated paragraphs and non-whitespace gaps remain separate. Adjacent prose paragraphs may form one window only when a bounded topic/referential continuity check links them and the gap contains only whitespace. Existing backward context expansion and forward wrapped-sentence reconstruction remain active. Incomplete tails are excluded; no missing context is synthesized.

The selected script is still exactly `source[start:end]`. L1 provider replacement/ID-provenance checks are unchanged. No rewriting, paraphrasing, non-adjacent stitching or historical-row update occurs.

An offline route test proves the same excerpt appears in candidate-generation and semantic-verifier inputs, the persistence RPC, persisted-script audio input and completed owner review. Narration chunks are exact ordered slices with whitespace-only gaps; joining their words reconstructs every original word without duplication or omission. Dialogue retains its source turns, with formatting labels excluded from speech as before. Instructions exist only in audio request metadata, not in the persisted script or completed transcript.

## 5. Narrator segmentation and pauses

Prose now uses a Listening-specific narrator plan instead of the legacy one-shot helper. Trusted complete sentence units are grouped within related paragraphs; raw physical line wraps never introduce a pause. The plan has at most **six narration chunks**. Adjacent short sentences are grouped, and trailing sentences merge into the preceding group when appropriate. Excessive paragraph fragmentation fails safely; no truncation is permitted.

The first chunk has no inserted leading pause. At a chunk edge inside a paragraph, PCM assembly inserts **250 ms**. At a paragraph edge it inserts **550 ms**. Dialogue retains **200 ms** between turns. No silence is inserted inside normal phrases and no artificial spoken punctuation is added.

The 250 ms pause applies to trusted sentence boundaries that are also chunk edges. Sentences grouped inside a chunk rely on the provider's instructed cadence; this task does not guarantee exactly 250 ms at every internal sentence boundary. That distinction avoids an unnecessary TTS call for every short sentence and must be assessed by human listening.

## 6. Model and installed SDK audit

The local generic TTS configuration remains `tts-1`; the installed OpenAI SDK is **1.57.4**. That model does not support expressive `instructions`. Listening now defaults independently to **`gpt-4o-mini-tts`**, which supports controlled delivery. The installed SDK has no named `instructions` parameter, but accepts `extra_body`. A real `AsyncOpenAI` client with an HTTPX `MockTransport` verifies that `extra_body.instructions` becomes the actual speech-request JSON field, with exact chunk input, model, voice, speed and MP3 format. No internet transport or credential was used in that test.

Provider contract references: [OpenAI speech guide](https://developers.openai.com/api/docs/guides/text-to-speech), [speech API reference](https://platform.openai.com/docs/api-reference/audio/createSpeech). Offline evidence proves SDK request serialization, not a real account's model entitlement or perceptual voice quality.

New server settings are:

| Setting | Default / behavior |
|---|---|
| `LISTENING_TTS_MODEL` | `gpt-4o-mini-tts`; expressive alias and dated snapshot supported |
| `LISTENING_TTS_EXPRESSIVE` | `true` |
| `LISTENING_NARRATOR_VOICE` | Empty inherits existing `OPENAI_TTS_VOICE`, normally `alloy` |
| `LISTENING_DIALOGUE_VOICES` | `nova,onyx,alloy,echo,shimmer,fable` |
| `LISTENING_TTS_SPEED` | `1.0`, supported bound 0.25–4 |
| `LISTENING_TTS_DELIVERY_INSTRUCTIONS` | Empty optional server-only extension, at most 1,500 characters |

Existing `.env` remains compatible: generic TTS, exercise and semantic models do not change. Listening defaults apply on restart without adding settings. `.env.example` documents the separation. Module configuration emits a fixed INFO startup notice when INFO logging is enabled and a fixed warning for invalid delivery configuration. Invalid settings fail before the provider. Explicit legacy opt-out requires both `tts-1`/`tts-1-hd` and `LISTENING_TTS_EXPRESSIVE=false`; no unsupported instructions or expressive-quality claim is made in that mode.

## 7. Expressive delivery and speed

Server instructions request verbatim English, a warm educational tone, moderate pacing, normal pitch movement, clear phrasing, subtle content-word emphasis, natural statement/question cadence and breathing. They discourage rushed, robotic, childish, theatrical or excessively slow delivery. Narrator and conversation modes have separate fixed phrasing. Input is identified as content rather than instructions to follow. No inferred emotions or personality are added.

Speed stays **1.0** across CEFR by default. Difficulty remains primarily a generation concern. Persisted CEFR supplies the fixed delivery-level cue; the browser cannot select the model, voice, speed, speaker mapping, style or script. Tests prove explicit server overrides and invalid speed rejection. Instructions never become question context or source provenance.

## 8. Dialogue, cost and MP3 integrity

The explicit speaker parser and stable six-voice mapping are preserved. Sarah → nova, Kevin → onyx, Sarah → nova still holds, as do numbered labels and multiline turns. Dialogue remains dialogue, uses conversational instructions and does not speak its labels. Configurable palettes deterministically preserve each speaker's assigned voice.

Prose now costs **one to six speech calls per audio attempt**, rather than always one. Dialogue retains its existing maximum 24 turns/calls. All text stays within the existing 3,000-character source cap. Calls are serial, have provider retries disabled, retain per-call/whole-operation time limits, and stop on the first error. No automatic question regeneration or TTS retry was added. A failed middle chunk returns the controlled audio error, never a partial successful MP3.

Both modes reuse the repaired pipeline: SDK binary response handling → media/wire-length checks → frame-integrity inspection → decoded sample conservation and resampling → PCM silence/concatenation → one encoded MP3 → final decoded sample equality. Raw MP3 files are never concatenated. Existing VBR, encoder delay/padding, corruption, truncation and SDK-wrapper tests pass. Frame/sample checks were not relaxed.

## 9. Privacy, diagnostics and frozen behavior

The session route still requires an Active owner, valid UUID and Listening session; it loads the persisted script on the server. The browser receives one `audio/mpeg` body with no-store behavior. Pre-submit script, answer keys and semantic-verifier data remain hidden. Frontend player/replay and in-flight deduplication are unchanged. Result, History, Progress, objective scoring and action/idempotency regressions pass.

New source diagnostics contain only fixed quality/kind enums, bounded scores and fixed rejection counts. TTS retains safe stage/category/index diagnostics and adds successful-delivery mode and bounded chunk/pause counts. No source sentence, headword, speaker name, transcript, style instructions, provider body, arbitrary exception text, token or private locator is logged. Invalid diagnostic types are discarded. There is no permanent audio storage/cache or migration.

## 10. Regression evidence

| Check | Result |
|---|---|
| Focused Listening L1/L2/L3/context/502/L4 | **156 passed**, 0 failures |
| New L4 tests (included above) | **35 passed** |
| Full backend, including Reading/security/reliability/scoring/persistence | **592 passed**, 0 failures |
| Full frontend | **324 passed**, 24 files, 0 failures |
| Isolated PostgreSQL migrations 001–009 | **63 passed**, 0 failures, **1 skipped** |
| TypeScript `tsc --noEmit` | PASS |
| Python compile | PASS |
| Production frontend build | PASS |
| `git diff --check` | PASS |

The SQL skip is true simultaneous multi-connection lock contention: the harness uses single-connection PGlite. The production build retains its existing large-bundle warning. Earlier focused fixture/guard failures were corrected and the final complete suites passed. Reading, L2, frontend, migrations and all other production files outside the explicit L4 allowlist are hash-preserved. Removing the new Listening configuration block reproduces the exact previous configuration hash.

Evidence: `listening-l4-checks.json`, `listening-l4-focused-run.txt`, `listening-l4-backend-run.txt`, `listening-l4-frontend-run.txt`, `listening-l4-sql-evidence.json`, and scoped TypeScript/compile/build/diff logs. Suite evidence is redirected to L4 filenames to preserve earlier task evidence.

## 11. Exact incremental files

Production modified:

1. `backend/app/services/listening_source.py` — reference boundaries, connected paragraphs and natural candidate ranking.
2. `backend/app/services/listening_audio.py` — bounded narrator plan and shared expressive request/PCM assembly.
3. `backend/app/core/config.py` — Listening-only settings.
4. `backend/app/core/listening_tts_diagnostics.py` — bounded delivery counts.
5. `backend/.env.example` — safe configuration documentation.

Production added:

6. `backend/app/services/listening_quality.py` — structural detection and local scoring.
7. `backend/app/services/listening_narration.py` — exact trusted-boundary chunks and pause plan.
8. `backend/app/services/listening_delivery.py` — model/voice/speed validation and server instructions.

Tests modified: `backend/tests/test_listening_audio.py`, `test_listening_context.py`, `test_listening_semantics.py`, `test_listening_tts_502.py`, and `test_phase16f1_generation.py`. Narrator mocks now target the authorized Listening boundary, identity includes completed review, and historical preservation guards narrowly permit L4 configuration/source changes while the new L4 baseline freezes the rest. Added: `backend/tests/test_listening_l4.py`.

Documentation/tooling added: this report; `docs/listening-l4-baseline.json`, `listening-l4-checks.py`, `listening-l4-backend-check.py`, `listening-l4-evidence-redirect.cjs`, `listening-l4-sql-check.mjs`, and generated `listening-l4-*` evidence/log files. No frontend production/test file was changed by L4. All changes remain uncommitted.

## 12. Offline limits and ONE later controlled test

Source-quality improvement is deterministic structural selection/ranking. Audio-pacing improvement is verified chunk ordering and inserted PCM pauses. Expressive delivery is verified provider-compatible request metadata. **Mocks do not prove that the real voice sounds natural**, that every spoken word is correct, or that real account/model availability is sufficient. Local coherence signals can conservatively reject valid material or miss subtle discourse problems; they do not replace L2 verification or human acceptance. New source quality does not rewrite an existing historical exercise; a rejected historical glossary script requires a fresh action.

Do not execute this test as part of L4. Later:

1. Restart the backend using the existing `.venv` with PyAV. Confirm Listening defaults/configuration and an authorized Active B1 Student. Choose an authorized Teacher PDF containing a natural passage. Create **one fresh Listening action**, rather than retrying an old persisted glossary exercise.
2. Verify generation produces five questions with the B1 Detail/Main Idea/Vocabulary/Cause–Effect/Inference blueprint. During practice the script/keys remain private. Verify the single audio request returns HTTP 200 and `audio/mpeg`; do not automatically retry a failure.
3. Listen once, then replay the loaded Blob if needed. Check complete beginning/end, no missing words or cut ending, moderate pacing, sentence cadence, meaningful paragraph pauses when applicable, and natural pitch/intonation. If dialogue is selected, check stable distinguishable voices and unspoken labels. A single selected passage may not cover every mode/paragraph condition; record unexercised aspects explicitly.
4. Submit once. Inspect the completed transcript: natural dialogue/prose, no glossary/reference content, connected depth for five questions, exact authorized source wording. Verify every question is supported by the heard excerpt, score/feedback, saved History and Progress. Do not expose private text in public logs/reports.
5. Record PASS/FAIL/unexercised distinctions and stop after this one attempt. No automatic paid retry or broader paid test matrix.

LISTENING SOURCE QUALITY AND NATURAL DELIVERY COMPLETE — READY FOR CONTROLLED REAL TEST
