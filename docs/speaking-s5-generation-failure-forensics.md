# Speaking S5 generation failure: offline forensics

## Verdict and baseline

**Classification: C — INSUFFICIENT TELEMETRY.** The failing control-flow region is identifiable, but the exact rejected field/condition is not recoverable. Neither genuinely unsuitable real output (A) nor a valid real candidate incorrectly rejected by an implementation defect (B) has been established.

Branch: `backup/reading-phase16f-stable`. HEAD: `18a9e04cce89dd7807f6f2bfd31a451bc5aa8b0f` (`checkpoint: complete Speaking saved review`). Failed request: `156b50f2-cb2d-4051-adbd-b1c73644d020`.

This investigation changed no production/test files or real `.env`, made no real provider request or failed-action retry, accessed/mutated no live Supabase data, and created no migration, commit, push or deployment. Only this report and a docs-only synthetic replay helper/aggregate JSON were added. No Teacher PDF, private excerpt, original candidate, provider body, credential/header/token or private source snapshot was read or copied into the report.

## Observed safe facts

The matching record was read selectively from `backend/.diagnostics/generation.jsonl`, line 14. The existing diagnostics/evidence search found only that log for the request before this report was created.

| Fact | Observed |
| --- | --- |
| Skill / CEFR | Speaking / B1 |
| Extracted text length | 9,455 characters |
| Outer window | 0..9455, length 9455 |
| Total logical provider calls | 2 |
| Attempt records | 1 and 2, both started=true, returned=true, status=success |
| Candidate returned/parsed/retained counters | All 0 in both attempts |
| Rejection/attempt failure maps | Empty in both attempts |
| Durable action found | false |
| Persistence reached / succeeded | false / false |
| Error / HTTP | generation_invalid / 422 |
| Final recorded stage | SOURCE_WINDOW |
| SEMANTIC_VERIFIER stage | absent |

The candidate counters are uninstrumented default values here; they do **not** prove that the provider returned zero candidates. Similarly, status=success records a returned SDK call before response finish/refusal/JSON/field validation, not an accepted candidate.

## Exact call graph

1. `routes/ai.py:generate_exercise_endpoint` validates material ID, loads material metadata and authorizes material access before private PDF extraction.
2. It obtains CEFR from the Active profile, checks durable action recovery and loads owner/material/skill-scoped recent context. The observed action was not recovered.
3. It extracts the authorized private PDF. Unreadable/empty source uses different error codes; these were not the observed exit.
4. At `ai.py:212–225`, it records SOURCE_WINDOW and selects Speaking's outer window using `source_windows.select_source`. A 9,455-character extraction is below MAX_SOURCE=12,000, so the sole outer window is the entire extraction. That metric is not the inner Speaking block.
5. `openai_service.py:313–316` dispatches Speaking directly to `speaking_generation.generate`. It returns **before** the generic PROVIDER_SETUP and generic candidate/stage instrumentation.
6. `speaking_generation.py:11–22` checks CEFR, calls `usable_source` to select a <=4,000-character block, sets up a zero-retry/45-second client and places that exact block in the generation payload.
7. Each of at most two iterations calls `begin_attempt`, then `speaking_semantics.request` for a generation candidate (max_tokens=2000). The shared request increments the logical provider counter before calling the client and records success immediately on return.
8. `request` validates provider envelope/finish and strict JSON; `speaking_source.prepare` validates the exact generation fields, bounded text, quote and local task/language rules.
9. Only after `prepare` returns does `verify(kind='task')` issue another logical provider call (max_tokens=600) and check the strict semantic verdict. A valid negative verdict permits the one alternative; malformed verifier output raises RuntimeError.
10. An accepted task can return immediately or remain as a validated history fallback. Two unsuccessful candidates with no fallback end at `speaking_generation.py:39`, raising ValueError. The route's catch at `ai.py:238–239` maps it to generation_invalid/422.
11. Only a returned task reaches FINAL_SET_VALIDATION/PERSISTENCE and the private instruction-envelope encoding/RPC. The failed request did not reach this point.

## What the two calls mean

Under the inspected checkpoint, **the observed calls were generation candidate 1 + generation candidate 2, with no semantic-verifier provider call**.

This follows from more than the missing stage marker:

- `request`, `speaking_semantics.py:37–42`, increments the same active trace once for every generation **and** verifier request.
- Every generation iteration calls `begin_attempt` before its compulsory generation request.
- Both attempt records show a returned provider call, and the total is exactly two.
- Therefore each attempt has exactly its one generation call. A verifier request in either iteration would make the total at least three when the second iteration also makes its observed generation call.

Both generated responses consequently failed envelope/JSON validation or local `prepare` validation, were caught as ValueError at `speaking_generation.py:35–36`, and left no accepted fallback. The terminal no-valid-task ValueError maps to the observed 422. **Which local/envelope condition failed in either attempt is unknown.**

Two calls alone, without the two attempt records and final error, would be ambiguous: generation + verifier is a normal successful combination. A malformed verifier also produces two calls in one attempt, but raises RuntimeError and maps to generation_unavailable/502. Those combinations do not fit the observed full record.

This inference assumes the failing process ran the inspected S3/S4 implementation. The log does not independently record the loaded code revision; no deployment/runtime revision check was performed.

## All generation_invalid exit classes

The single public mapping for this region is the route's catch of ValueError, TypeError, KeyError, IndexError and AttributeError around source selection/generation. The table lists its direct/transitive sources and separates them from differently coded failures.

| File / function / location | Precise condition | Provider may already have returned? | Semantic reached? | Distinguishable now / compatible with this record? |
| --- | --- | --- | --- | --- |
| `source_windows.py:source_windows/select_source`, lines 12–49 | Invalid input type, invalid action UUID or unexpected window/range access raises a caught exception | No | No | No dedicated Speaking reason; incompatible with two completed calls |
| `speaking_generation.py:generate`, line 11 | Level absent from CEFR mapping | No | No | Generic 422; excluded by B1 and calls |
| `speaking_source.py:usable_source`, lines 13–32 | No eligible block with >=12 alphabetic words; oversized single lines can be discarded; no English marker; >=3 configured foreign markers | No | No | Generic 422; excluded by two calls |
| `openai_service.py:_get_client`, lines 32 onward, called at generation line 13 | Missing API key raises ValueError; other caught setup type errors would also map to 422 | No | No | Generic 422; excluded by successful returned calls |
| `speaking_semantics.py:request`, lines 47–52 | Missing/malformed choices/message; refusal; finish_reason length/content_filter; invalid/empty content | Yes; success flag precedes this validation | No for a generation response | No specific reason; compatible |
| `speaking_semantics.py:strict_json`, lines 25–34, via generation request | Non-string/empty/>20,000-character content; invalid JSON; duplicate keys; NaN/Infinity constants | Yes | No | All become the same ValueError; compatible |
| `speaking_source.py:prepare`, lines 43–44 | Top-level not dict or keys not exactly question/instruction/source_quote/expected_response_context | Yes | No | Missing/extra fields unrecorded; compatible |
| `speaking_source.py:text/prepare`, lines 36–46 | Non-string, blank, over-limit or forbidden control character in task (1000), instruction (500), quote (800) or expected context (400) | Yes | No | Field/type/length failure unrecorded; compatible |
| `speaking_source.py:prepare`, line 47 | Trimmed quote occurs zero times or more than once in the exact selected block | Yes | No | Absent quote vs duplicate quote not distinguished; compatible |
| `speaking_source.py:prepare`, lines 49–50 | Configured foreign/instruction words match in task+instruction | Yes | No | Local English rejection unrecorded; compatible |
| `speaking_source.py:prepare`, lines 51–52 | Objective/fill-blank/repeat/one-word instruction pattern or >=3 underscores | Yes | No | Local productive rejection unrecorded; compatible |
| `speaking_source.py:prepare`, lines 53–54 | Binary-question opening with no configured explanation/reason/example/discussion marker | Yes | No | Local yes/no rejection unrecorded; compatible |
| `speaking_generation.py:generate`, lines 29, 38–39 | Valid semantic verdict is negative for both candidates, or one is negative and the other locally invalid; no accepted fallback | Yes | Yes for each semantically rejected candidate | Reason discarded; can yield 422 generally, but requires >=3 calls with two attempts and is incompatible here |
| Route catch / directly called helpers | Unexpected caught type/key/index/attribute error in generation/source/JSON payload/history comparison | Possibly, depending on location | Depends on location | No dedicated exception site; no evidence for such an unexpected error here. Normal history processing follows a verifier and cannot explain the observed two-call/two-attempt pattern |
| `speaking_generation.py:generate`, lines 35–39 | Every attempt's local/envelope ValueError is swallowed; loop exhausts without accepted fallback | Yes | No if both fail before verification | **The normal control-flow exit compatible with this exact record**; its underlying category is lost |

Not generation_invalid exits:

- Material/PDF unreadable or empty: material_unreadable/material_insufficient 422; earlier failures.
- Inactive/unauthorized/profile/action/history failure: their existing 403/409/502 paths, not this generation_invalid event.
- Provider call exception or malformed/unmappable/inconsistent verifier: RuntimeError -> generation_unavailable 502. Successful transport flags alone do not exclude malformed response content, but the observed 422 excludes the verifier RuntimeError branch.
- `speaking_source.validate/encode` snapshot field/offset/size failure: invoked **after** generation at persistence, producing practice_unconfirmed/502. It cannot explain persistence_reached=false.
- History novelty alone: an accepted repeated task is retained and returned as a valid fallback; it does not fabricate a task or force 422.

## Why SOURCE_WINDOW/SEMANTIC_VERIFIER are misleading here

Speaking S3 records `begin_attempt` and provider flags but never calls `diagnostics.stage` for provider setup/envelope/local parsing/semantic verification/history. Its discarded ValueErrors do not call `reject` or `rejected_exception`. `verify` neither records a semantic-called flag nor stores the fixed reason/failed booleans. The generic OpenAI path's richer stages are bypassed by the early Speaking dispatch.

Consequently SOURCE_WINDOW can remain the last recorded stage throughout all generation/verifier calls. The missing SEMANTIC_VERIFIER stage **alone does not prove** the verifier was skipped. The synthetic successful generation+verifier case reproduced that missing marker. For this real request, the call partition and two attempt records supply the additional proof that no verifier request occurred.

## Contract-risk audit

| Area | Code finding / risk assessment |
| --- | --- |
| Generation response schema | JSON-object request mode plus prompt instructions, followed by exact four-key local schema. No API JSON schema enforcement. Missing expected context or an extra field causes rejection; original keys unknown |
| Quote <=800 / expected context <=400 | Character limits are checked before outer whitespace stripping. Validity failure is not categorized; do not increase limits without evidence |
| Quote case/punctuation/whitespace | Exact Python substring matching after trimming outer quote whitespace. PDF line wraps, typography, casing or interior whitespace copied differently can cause zero matches. No canonicalization/fuzzy repair exists; whether this occurred is unknown |
| Quote uniqueness | `source.count(quote)==1` required. Repeated headers/sentences in selected material can make a genuine quote non-unique; membership and multiplicity currently share one error |
| Inner source <=4000 | Line-based contiguous accumulation, not the outer 9455-character window. Lines shorter than five alphabetic words/artifact prefixes break blocks; a >4000 single line is dropped, not sentence-chunked |
| Context/offsets | Exact slice around unique quote, at most 350 characters on each side; maximum 1500 < stored 1600 cap. Offsets are context-relative and mechanically consistent. Boundary clipping can affect later semantics, but no verifier request occurred here |
| English/productive local heuristics | Small lexical/regex gates, not semantic English recognition. They may over-reject English discussion that quotes matching foreign/instruction terms. This is a risk/known limitation, not proof the real candidate was valid |
| CEFR semantic contract | B1 input valid; exactly candidate_index=0, nine strict booleans and a fixed reason. No automatic CEFR relabeling. Not reached for this record |
| Strict verifier JSON | Duplicate fields, malformed JSON, wrong index/keys/types/reasons or all-true/reason inconsistency fail closed as RuntimeError/502, not the observed 422 |
| Reason/all-true mapping | All checks true iff ACCEPTED; otherwise a valid negative verdict rejects. No permissive uncertain acceptance. The actual semantic reason is not captured, even when verification runs |
| Second candidate | Maximum two generations and two verifiers; local rejection can consume two generations only. No unbounded retry; alternative instruction does not include a specific rejected category |
| 9455-character PDF selection | Outer selector has exactly one window; inner block boundaries/length are not logged. Calls prove the inner selector passed, not that it selected the pedagogically best block |
| Source consistency | The same local `source` variable is serialized into generation and supplied to `prepare` in both attempts. Context also slices that same source. **No deterministic generation-vs-validation source mismatch was found.** Trimming/rejoining source lines changes formatting relative to raw extraction but does not change which string these two stages use |

None of these risks establishes which original candidate was returned. Blanket quote normalization, removing uniqueness, accepting extra fields, disabling language/task rules or bypassing semantics would be unjustified remediation.

## Offline reproduction

Docs-only helper: `docs/speaking-s5-offline-replay.py`; aggregate output: `docs/speaking-s5-offline-replay.json`. It ran with `python -B`, invented English source, mocked client/completions and an explicit network guard. It did not load the original PDF/candidates, run an HTTP request, retry the action or write normal generation diagnostics. Production/test files were not edited.

**21 synthetic control-flow cases completed; 14 reproduced two generation calls, two successful-return attempt flags, ValueError exhaustion and no rejection/stage details.** Those include missing/extra schema fields, quote absence/case mismatch/length/non-uniqueness, long expected context, local English/productive/yes-no/control-character failures, malformed/duplicate JSON and truncated finish.

| Synthetic class | Logical calls | Attempts / outcome |
| --- | --- | --- |
| Both candidates rejected before semantics | generation, generation | 2 / ValueError -> route 422 |
| Both semantically rejected | generation, verifier, generation, verifier | 2 / ValueError -> route 422 |
| One local rejection and one semantic rejection, either order | 3 | 2 / ValueError -> route 422 |
| Malformed verifier | generation, verifier | 1 / RuntimeError -> route 502 |
| Accepted task with no semantic stage recorded | generation, verifier | 1 / accepted |
| Accepted history fallback plus invalid alternative | generation, verifier, generation | 2 / accepted |
| No usable source | 0 | 0 / pre-provider ValueError |

A synthetic 9455-character window selected a bounded 3976-character block and demonstrated that repeated exact quotes can exist within that block. This is an invented control-flow example, **not a reconstruction or inference about the real material**.

The replay confirms the localized failure class and telemetry blind spot. It cannot prove real semantic validity, original quote formatting, returned keys, missing fields or English/task content. The original specific rejection is not recoverable from existing metadata.

## Smallest next remediation — recommendation only

No generation acceptance/grounding/scoring fix is justified as a confirmed root-cause repair yet. The confirmed engineering gap is **Speaking rejection observability**.

Smallest useful instrumentation for a later authorized single retry:

1. Assign fixed typed rejection categories at local validation sites, without arbitrary text: GENERATION_ENVELOPE_INVALID, GENERATION_JSON_INVALID, SCHEMA_FIELD_SET_INVALID, TEXT_TYPE/EMPTY/LENGTH/CONTROL_INVALID (with known field enum), QUOTE_NOT_FOUND, QUOTE_NOT_UNIQUE, LOCAL_NON_ENGLISH, LOCAL_NOT_PRODUCTIVE, LOCAL_YES_NO_ONLY.
2. Record source-selection pass/fail and bounded block length/counts. Record a local candidate parse/prepare pass flag, then semantic-reached/returned and the existing fixed semantic reason/failed-check enums.
3. At the `except ValueError` boundary, retain that safe category for attempt 1/2 rather than silently discarding it. Record final NO_VALID_SPEAKING_CANDIDATE and fallback/alternative use.
4. Distinguish generation and task-verifier provider calls, and emit the actual relevant stages. Keep at most four logical-call records and two attempt records. Preserve original exception types, response codes, call limits and acceptance gates.

Unknown causes should record only OTHER_VALIDATION_FAILURE or an allowlisted exception class/site enum. Missing/extra fields can use known required-field enums/extra-field count; never log arbitrary provider keys. Size buckets, quote occurrence class 0/1/multiple and booleans suffice. Do not log prompt/instruction/quote/context, response strings/bodies, exception messages/tracebacks, source hashes, credentials, URLs or provider objects. Diagnostic failure must never alter generation behavior. No private capture is needed.

Likely files for a separately authorized diagnostics implementation:

- `backend/app/services/speaking_source.py` — fixed local failure categories and safe source/quote facts.
- `backend/app/services/speaking_generation.py` — stages, categorized rejection capture, bounded alternative/final outcome.
- `backend/app/services/speaking_semantics.py` — call kind, envelope/JSON category, semantic stage/verdict enums.
- `backend/app/core/generation_diagnostics.py` — bounded Speaking-specific allowlist/schema, without changing Reading/Listening diagnostics.

The route need not change its public error or persistence behavior. No SQL/migration, frontend, recorder, STT or evaluation change is needed for diagnosing this generation failure.

Required future offline tests: every local category; exact two-generation pattern; verifier reached with negative/malformed/accepted verdict; four-call ceiling; provider errors; source failure before calls; known-field bounds; unknown-category filtering; privacy against sentinel private source/provider/credential strings; telemetry on/off behavioral equivalence; logger failure harmlessness; S1–S4/Reading/Listening preservation. They must assert categories/call kinds rather than private content.

## Paid retry decision and final state

**Another paid retry is not justified now.** First implement and offline-test the narrow safe diagnostics under a separate authorization. After that, one explicitly authorized controlled attempt could distinguish the field/rejection class; it must not be executed automatically or blindly repeat the failed action. A subsequent confirmed category should drive a targeted repair only if evidence establishes an implementation defect. Preserve the current safety gates.

No production fix, logging change, provider call, real-action retry, database write or migration was performed. Tracked Git diff remains empty. The only new artifacts from this investigation are the report, docs-only replay helper and its sanitized aggregate JSON.

SPEAKING S5 FORENSICS — INSUFFICIENT TELEMETRY
