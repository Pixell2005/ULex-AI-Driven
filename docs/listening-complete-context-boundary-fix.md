# ULex Listening — complete-context source boundary fix

## Outcome and scope

The defect was in source selection, not audio synthesis. Listening now selects complete sentence/turn boundaries, retains safe PDF wraps and requires enough local content for five questions. The final script remains an exact contiguous Teacher PDF slice. Branch: `backup/reading-phase16f-stable`; baseline HEAD: `25aef79ae78e112511239804145a660c2fa4dbc9`, with existing L1/L2/L3 work preserved.

Only `backend/app/services/listening_source.py` changed in production. No Reading selector, semantic logic, renderer, frontend production code, L2 verifier, L3 audio service/route, scoring, persistence or migration changed. There were **zero AI provider calls and zero live database/Storage writes**. Read-only session/material/PDF provenance checks were performed; no private source text, locators, credentials or answer keys are included in this report.

## Confirmed real failure and structural evidence

Request: `5ce0c4ed-b215-424e-b84b-51aa03864876`. Session: `235ba5ad-0ff9-4c9d-80be-a04c39463de7`.

The local aggregate log records B1 generation from 9,455 extracted characters, HTTP 200 and successful persistence. It records two generation calls plus one semantic batch: 14 candidates verified, 12 accepted, 2 rejected, with all five B1 types retained. Historical raw provider prompts and selected offsets were not captured in that log.

A read-only inspection retrieved the actual persisted script and privately extracted the current Teacher PDF. The PDF length matches the historical diagnostic length. The saved script occurs exactly once. Before editing the selector, replay with the historical owner/material/action/CEFR reproduced the saved slice exactly.

Offsets below are zero-based, end-exclusive; unit indexes are zero-based legacy PDF-piece indexes, not new complete-sentence indexes.

| Piece | Source offsets | Characters / words | Structural finding |
| --- | --- | --- | --- |
| Immediately preceding unit 112 | `[2483, 2525)` | 42 / 7 | English fragment, no terminal punctuation; old `_artifact` rejected it |
| Selected unit 113 | `[2526, 2568)` | 42 / 8 | Lowercase initial reference; terminal punctuation made old gate accept it |
| Selected unit 114 | `[2569, 2663)` | 94 / 18 | Complete-looking sentence; old gate accepted it |
| Immediately following unit 115 | `[2664, 2667)` | 3 / 1 | Nonterminal English fragment; old gate rejected it |

The persisted interval is **`[2526, 2663)`**, **137 characters / 26 words / two legacy units**. It begins after a single PDF newline, rather than a paragraph break, with a lowercase reference needing preceding context. The previous English fragment was incorrectly treated as an exclusion boundary, so the excerpt began inside the wrapped sentence/context. A following fragment was also excluded, further shortening the usable run.

The old gate required only 60 characters, 16 words, two units and local English signals. It did not require a self-contained beginning or enough distinct content for five tasks. This two-unit slice therefore passed. The reported TTS response was already HTTP 200, `audio/mpeg`, 130,560 bytes and approximately eight seconds: successful synthesis of insufficient saved content, not evidence of missing synthesized turns. Its audio duration was not independently remeasured in this task.

Historical prompt bodies are unavailable, so their literal content is not claimed as captured evidence. The unchanged route/service code passed only the selected excerpt to question generation, used that same script for semantic verification and checked equality before persistence. Offline integrated tests now verify those exact payload identities. The defect was inadequate source context; generation was not intentionally given a broader PDF than the audio script.

Evidence: `listening-context-before-evidence.json` preserves the original successful selector replay; `listening-context-real-structural-evidence.json` records the post-fix replay. The forensic helper emits aggregate structure only and handles rotated local diagnostic logs.

## New complete-boundary and context rules

The selector keeps the existing limits of 50,000 source characters, 600 physical units and 3,000 script characters. It first classifies physical PDF pieces, then builds complete prose sentences or complete labelled speaker turns while preserving source offsets.

Single PDF newlines can remain inside a sentence or turn. Nonterminal fragments are no longer automatically discarded as headings: continuation case, grammatical linking endings, short pronominal subjects and adjacent continuation structure provide bounded wrap signals. Standalone sections/headings, task/instruction units, metadata, non-English units, blank paragraphs and excluded pieces split safe runs. No expansion crosses such a boundary. Original numeric text remains intact.

A prose candidate cannot begin lowercase or with a leading reference from a small grammatical class (`it`, `this`, `that`, `they`, `he`, `she`, `these`, `those` and possessive forms). For a dependent start, selection expands backward to the beginning of its same safe paragraph/run. It does not guess that the nearest independent sentence necessarily supplies the antecedent. If the run has no independent beginning, or inclusion of the requested unit and preceding context exceeds the bound, that candidate is rejected.

Wrapped final sentences are assembled through their terminal punctuation before a window can end there. Incomplete trailing fragments cannot become excerpt endpoints. Where a complete earlier excerpt is adequate, it can be selected without the unfinished tail; otherwise selection fails. No missing words are invented or rewritten.

Dialogue units retain their full labels and multiline content until the next turn. Windows begin/end on complete turns; incomplete turns split runs and are never bridged. Pure L3 parsing also checks selected dialogue structure and its existing turn bounds. L3 still removes labels only from spoken input and assigns voices exactly as before.

## Adequacy for five-question Listening

The old English/size gate remains a base check, with additional selection-only depth requirements:

1. At least **four complete sentences**, counted across prose or full dialogue turns rather than PDF lines.
2. At least **three distinct assertion opportunities** with three or more spoken words; question turns and duplicate normalized statements do not inflate this count.
3. At least **eight distinct content-word forms** after excluding existing English function words and speaker labels, providing bounded vocabulary/context diversity.
4. For **B1–C2**, a bounded relationship/inference cue such as explicit causality, enabling/helping, modality, relative timing, proximity, frequency or preference must be present.
5. The complete exact script must still pass the local English, contiguous-boundary and source-format checks.

These are conservative local suitability signals, not a full grammar/coreference model or a guarantee of semantic question quality. An ambiguous or unusually formatted source can fail closed rather than forcing generation. Leading impersonal/pronominal openings may be rejected conservatively. L2 remains responsible for actual supported answers, question-type compatibility, unique answers and a complete CEFR blueprint; the lexical cue gate does not replace it.

Inadequate material returns the existing controlled HTTP 422 **before provider setup**, without generation, verifier, TTS or persistence. A two-sentence script is no longer adequate even if it has an independent beginning and causal wording. Shared saved-script validation accepts complete wrapped content and rejects incomplete structural starts; it does not synthesize a repair, impose the five-question depth count on TTS, or change audio-service behavior.

## Provenance, identity and preservation

Each selected script is `source[start:end]`, with original whitespace, punctuation, labels and wording intact. No non-adjacent units are stitched together. Provider-supplied script replacement and unordered/subset source IDs remain rejected by the unchanged binding contract.

On the same real material and historical action, the repaired source-only replay selected **`[5003, 5265)`**, **262 characters / 40 words / five complete prose sentences**. It has an independent uppercase beginning and exact contiguous provenance. It is a suitable alternative safe excerpt from the same authorized PDF; it is not an AI rewrite or a database replacement. This replay made no generation/TTS request and persisted nothing.

An integrated offline test executes the real generation endpoint/service with mocked PDF/provider/database boundaries, checks both generation and semantic-verifier `authoritative_script` against the exact persisted `p_passage`, then executes the real owned-session L3 endpoint and checks its narrator input against that same saved script. A separate wrapped-prose/dialogue/long-run test proves service reselection cannot shorten a route-selected final excerpt. Public script/key hiding and ownership remain covered.

L2 production files, B1 five-type blueprint and maximum two-generation/one-verifier architecture are hash-preserved. L3 parser, voice mapping, MP3 assembly, request deduplication and player are hash-preserved. The new task baseline freezes every other existing production file, including Reading, auth, scoring, idempotency, Result/History/Progress, frontend and migrations 001–009. The existing historical Reading/Listening preservation tests still pass.

**NO NEW MIGRATION REQUIRED.** The historical bad session was not modified or repaired. Durable action recovery intentionally returns an already saved action before new selection runs, so repeating its old action ID is not a valid acceptance test of this fix. Legacy structurally invalid scripts can be refused by saved-script validation; TTS never fabricates their missing context.

## Final regression results

| Check | Result |
| --- | --- |
| New boundary/context/identity/preservation tests | 22 PASS |
| Combined Listening L1/L2/L3/context suite | 104 PASS |
| Full backend, including generation/TTS/scoring/security/Reading | 540 PASS, 0 failures/errors |
| Full frontend, including Exercise/Result/history/progress/auth/Reading suites | 324 PASS across 24 files |
| TypeScript `tsc --noEmit` | PASS, exit 0 |
| Python compile, app and tests | PASS, exit 0 |
| Production frontend build | PASS, exit 0 |
| `git diff --check` | PASS, exit 0 |
| Live provenance inspection | PASS, read-only; no private text printed |
| AI generation / semantic provider / real TTS | SKIPPED by instruction; zero calls in this task |
| SQL execution | Not rerun; no migration/schema change, hashes unchanged |

Invented fixtures cover the requested A–O boundary/context/provenance cases: backward paragraph context, lowercase wraps, independent starts, internal references, unsafe external references, forward completion, hard boundaries, insufficient depth, adequate prose, dialogue labels/voices, exact source slices, generation/verifier/persistence/TTS identity and Reading preservation. Additional cases cover duplicate facts, B1 relationship signals, long-window bounds, reselection identity and controlled 422 before providers.

Semantic verdicts and provider responses are mocked. These tests prove bounded enforcement and script identity, not the quality or duration of future real-model questions/audio. Existing test-dependency deprecation, Vite JSON-import/large-chunk and Git LF/CRLF notices are non-blocking.

Logs/evidence: `listening-context-focused-run.txt`, `listening-context-backend-run.txt`, `listening-context-frontend-run.txt`, `listening-context-typescript-run.txt`, `listening-context-compile-run.txt`, `listening-context-build-run.txt`, `listening-context-diff-run.txt`, `listening-context-checks.json`, the two structural evidence files and `listening-context-forensics-run.txt`. Existing-suite artifacts use the task-specific `listening-context-suite-*` / `listening-context-frontend-evidence.json` namespace.

## Exact incremental files changed

Production:

1. `backend/app/services/listening_source.py` — complete safe runs, wrap preservation, structural start/end validation, bounded context expansion and five-question adequacy.

Tests:

1. Added `backend/tests/test_listening_context.py` — 22 offline tests.
2. `backend/tests/test_listening_source.py` — extends the invented numeric fixture from three to four complete sentences so it meets the explicitly strengthened minimum; numeric preservation assertion retained.

Documentation/tooling:

1. Added this report, `docs/listening-context-forensics.py`, `docs/listening-context-baseline.json`, `docs/listening-context-before-evidence.json`, `docs/listening-context-real-structural-evidence.json` and `docs/listening-context-checks.json`.
2. Added `docs/listening-context-backend-check.py`, `docs/listening-context-evidence-redirect.cjs` and the generated task-specific logs/evidence listed above.

Inherited L1/L2/L3 modifications remain in the working tree and are not new changes in this task. Git branch was preserved; no commit, push or deployment occurred.

## ONE controlled real test — not executed

1. Restart the local backend with this source-selector code. Use an Active test Student with the authorized Teacher material from the failed acceptance run and the assigned B1 level.
2. Start **one fresh Listening practice action** with a new action ID. Do not Retry/reuse the historical saved action or session: durable recovery would replay its old truncated excerpt. Do not create artificial live mutation fixtures or manually rewrite saved scripts.
3. Trigger generation once and let its existing one automatic TTS request run on success. Confirm a five-question B1 exercise, no pre-submit transcript/key, one playable MP3 and the expected narrator/speaker behavior. Check that the audio begins/ends with complete context and no wrapped sentence/turn is cut; listen privately rather than printing source/provider content. Script sufficiency is judged by coherent content, not an arbitrary minimum number of audio seconds.
4. Submit once when the content is adequate, then privately inspect the completed transcript for a complete start/end and sufficient distinct facts. Confirm all questions, evidence, audio and completed transcript refer to that same excerpt, and Result/History/Progress use the same persisted session.
5. Stop after this attempt. On controlled 422 or another failure, retain only request ID/status and aggregate structural evidence; do not automatically repeat paid calls. A different eligible excerpt from the same material is allowed; success does not require reproducing the old offsets or exact topics.

LISTENING COMPLETE-CONTEXT BOUNDARY FIX COMPLETE — READY FOR CONTROLLED REAL TEST
