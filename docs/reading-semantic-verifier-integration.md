# ULex Reading semantic verifier integration

**Verdict: SEMANTIC VERIFIER INTEGRATED — READY FOR CONTROLLED REAL ACCEPTANCE.**

Implementation and offline contract/orchestration verification are complete. Real-provider semantic accuracy is **UNTESTED**. No paid/provider request, live database mutation, deployment, commit, push, history reset, material/CEFR change, or Phase 16F.3 work was performed.

## Baseline and scope

Branch: `development`. HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. The working tree already contained extensive changes from earlier ULex phases; they were retained. This report identifies this task's changes rather than treating the entire Git diff as new work. Authentication, authorization, material loading, persistence/evaluation routes, frontend product code and migrations were not changed by this task.

## Architecture and call scheduling

The live Reading branch of `generate_exercise` now delegates to `_generate_reading`:

1. Keep the existing server-selected contiguous passage and local R catalog.
2. Generate at most ten candidates; parse JSON and apply mechanical/reference guards.
3. Optionally spend one second generation call on missing types. If all types exist but recent history is repeated, it may request fresh alternatives for the same passage instead. A malformed first response may also consume this second generation opportunity.
4. Deduplicate and retain at most twenty pending candidates. Pending does **not** mean semantically valid.
5. If any blueprint type is still missing, stop safely without calling the verifier.
6. Submit the whole pending pool in **one** strict semantic-verifier request to the existing configured model.
7. Select five approved candidates in blueprint order and recheck their mechanical invariants. Return them through the unchanged transactional persistence/answer-key isolation architecture.

An ordinary successful action costs two provider calls: generation + verification. A top-up, history-variety request, or malformed-generation recovery costs at most three. Verifier rejection/failure cannot trigger another generation, another verifier call, or an unverified fallback. SDK retries remain disabled (`max_retries=0`); the configured client timeout is 45 seconds, and the verifier also has an explicit 45-second await deadline. There are no per-candidate requests or JSON-mode downgrade for verification.

Listening, Writing and Speaking retain their existing generation paths. History remains a preference: finite-source reuse is allowed only among semantically approved Reading candidates. No history is cleared.

## Why lexical matching is no longer the final Reading authority

`_parse_question` now separates mechanical validation from the existing lexical validator through an internal `mechanical_only` argument. Live Reading uses mechanical preparation followed by semantic approval; it does not call `supported_answer` or the old exact-spelling vocabulary test as its semantic gate. Historical direct validator tests and the Listening path retain their previous behavior.

Answer wording, synonym choice, contextual definitions, inflection and grammatical restructuring are judged by the batch verifier. Capitalization alone does not create a new entity mismatch. No local NLP model, synonym table, lowered overlap threshold or regex semantic fallback was added.

The small literal contradiction veto recognizes only otherwise identical token propositions with an opposing explicit digit quantity, before/after, supported direction pairs, or an explicit `not` reversal. It is not an equivalence classifier. Everything beyond these narrow contradictions goes to semantic verification. A positive verifier response cannot override a literal veto.

## Deterministic guards retained

The pipeline keeps bounded response parsing, duplicate-JSON-field/invalid-constant rejection, valid candidate indexes, supported types, current CEFR/difficulty blueprint, four distinct nonempty bounded options, strict integer keys 0–3, evidence existence/cardinality, exact server-resolved evidence membership, fixed passage ownership, within-set deduplication, history preference, and final five-question selection. Invalid candidates are isolated; invalid verifier contracts reject the batch. All final selected objects come from the verified pool; no answer key or option is repaired.

Existing JWT/Active-profile enforcement, private PDF downloads, ownership, durable action recovery, atomic question/session persistence and immutable completed evaluation remain outside this module and unchanged. Existing reliability/security regressions remain in the full automated suite. This task does not claim new live security acceptance.

## Semantic contract and full-MCQ uniqueness

The verifier receives only:

- batch-local candidate index;
- question type and question;
- all four options and proposed correct index;
- bounded server-resolved authoritative context;
- vocabulary target when explicitly identifiable, otherwise null for existing implicit prompts.

There is no profile identity, credential, JWT, action/material identifier, unrelated history or original unbounded PDF in this payload.

Strict schema: `ulex_reading_semantic_verdicts`, an object containing at most twenty results, with required fields and `additionalProperties=false`. Each result has `candidate_index`, `semantic_verdict` (`SUPPORTED`, `CONTRADICTED`, `UNCERTAIN`), boolean `unique_answer`, integer 0–3 or null `supported_option_index`, and a fixed `reason_code` enum. The local parser requires exactly one result per submitted candidate, permits reordered results, and rejects omissions, duplicates, invalid indexes/types/extra fields and incompatible reason families.

Acceptance requires SUPPORTED, a type-compatible positive reason, `unique_answer=true`, and the exact original proposed key. All four options are explicitly included and the instructions require exactly one defensible answer. A wrong/missing supported key, ambiguous options or non-supported verdict rejects the complete candidate. No replacement key is adopted. Correctness of the model's uniqueness judgment still requires real-provider acceptance.

The strict schema and refusal handling follow the installed OpenAI SDK and [official Structured Outputs documentation](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat).

## Type-aware behavior

| Type | Semantic requirement |
|---|---|
| Detail | Same fact; allow supported paraphrase, dialogue speaker labels and unambiguous local coreference. |
| Vocabulary | Contextual sense, including normal inflection; definition words need not occur in evidence. Reject wrong sense and vague category substitutes. |
| Main idea | Supported summary of the full bounded relevant passage; reject incidental-detail summaries and overgeneralization. |
| Cause/effect | Preserve participants, cause, effect and direction; allow active/passive and reordered causal grammar. |
| Inference/implication | Conservative licensed conclusion; reject invented motive, preference, emotion, certainty and stronger frequency. |
| Sequence | Preserve explicit order/timing. |
| Purpose/interpretation | Supported intent/meaning; no invented motive or external factual claim. |

## Reference and context policy

Vocabulary and Detail retain exactly one local R reference. Existing reference existence, duplicate/cardinality and explicit-quote consistency checks remain. Safe legacy quote/S/P compatibility is still resolved against the selected passage only; Detail/Vocabulary legacy quotes must fit one catalog unit. Conflicting source/display quotes or an ambiguous repeated legacy quote cannot choose an arbitrary occurrence.

Cause/effect and inference may cite two adjacent units or endpoints separated by **at most one intervening catalog unit**, with the whole contiguous span at most **1,600 characters**. More distant pairs fail. The server includes the intervening text; it never supplies a disconnected union. Context may include whole immediately surrounding units only while staying within the same 1,600-character bound.

Main idea may cite two non-adjacent endpoints but receives the **whole server-owned selected passage**, capped at **3,000 characters**. Purpose, interpretation and implication also receive this bounded discourse scope, while retaining their existing reference-cardinality restrictions. Catalog offsets bind contexts to the cited occurrence, including repeated text. No provider-selected replacement passage participates.

## Failure behavior

Timeout, refusal, truncation/filtering, malformed envelope/JSON/schema, unsupported strict provider format, missing/duplicate candidate result or invalid option index fails closed. A complete semantically approved blueprint is required before persistence. Existing safe generation errors reach the Student; provider/verifier body, reasons and exception text do not. The route failure test verifies that semantic failure calls only durable recovery and never the persistence RPC.

## Diagnostics and privacy

Normal metadata adds `SEMANTIC_VERIFIER` plus `verifier_called`, verified/support/contradiction/uncertainty counts, unique-answer failure count, fixed reason-code counts and retained blueprint-type enums. It includes no question, option, evidence or free-form explanation. `supported_count` counts SUPPORTED provider verdicts; retained types reflect acceptance after key/uniqueness/veto checks. Generation-attempt parsed/retained counts now describe mechanically pending candidates, not semantic approval.

An optional private development capture stores the minimal verifier input and schema-validated enum output. It uses the existing parent/deep opt-in flags, development/test gate, secret redaction, exclusive files/lock and **256 KiB** cap. No raw SDK envelope or invalid free-form provider body is captured. It is off by default and unavailable in production. Gating, bounds and diagnostics parity are tested.

## Mocked evidence and private replay

Eighteen new test methods exercise eight invented positive examples and eleven adversarial examples, plus ambiguous options/wrong keys, strict result/schema failures, deadline/refusal failures, privacy/gating, all CEFR blueprints, route non-persistence and the two/three-call schedule. Positive examples cover synonyms, different wording, passive/active grammar, contextual definition, summary, causal paraphrase, conservative inference and dialogue/coreference. Negative examples cover actor, quantity, timing, polarity, direction, cause, invented motive/preference, contextual sense, overbreadth and stronger inference. The two-defensible-option fixture is separately rejected.

These are explicit **mocked verifier decisions**, not predictions or accuracy measurements. Updated legacy transport tests use a test-only SDK fixture with invented garden data. Historical lexical diagnostics are replayed directly where appropriate; obsolete three-generation expectations were replaced with the reserved-verifier budget. No private capture is fed to this fixture.

The private request `377355fe-c377-4e43-99e6-9fcb258966ff` was replayed locally without exporting passage/question/option content. Its 29 rows reconstruct server references from captured catalog positions: **27** pass mechanical preparation and **2** fail reference contracts. Ready types: Detail 3, Main idea 7, Vocabulary 6, Cause/effect 6, Inference 5. This individual-row replay includes all three historical attempts for investigation; production accepts at most two generation pools, not all 29 rows in a verifier batch.

The human baseline remains 22 supportable / 3 unsupported / 4 unsafe or inconclusive complete MCQs. That adjudication is not used by the pipeline or mock outputs. The 27 mechanical-ready rows are **not** 27 semantic approvals, and cannot establish precision/recall against that baseline. Real-provider semantic verdicts remain untested. Aggregate-only evidence: `reading-semantic-verifier-private-replay.json`.

## Final checks

| Check | Result |
|---|---|
| Full backend | 326 passed, 0 failures; includes 18 new verifier tests |
| Full frontend | 256 passed across 20 test files |
| Isolated SQL/PGlite | 49 passed, 0 failed, 1 skipped |
| TypeScript | Passed |
| Python compile | Passed |
| Production build | Passed |
| Git diff whitespace check | Passed |

Evidence files use the `reading-semantic-verifier-*` prefix and preserve earlier phase evidence. SQL skip: true simultaneous multi-connection contention, which single-connection PGlite cannot exercise. Existing production bundle-size warning is non-blocking. Installed local Python is 3.13.2. Windows TestClient loopback required running the offline suites outside the restricted sandbox; no live provider/database activity was added.

## Files changed in this task

Production:

- `backend/app/services/reading_semantics.py` — new preparation, strict batch contract, semantic approval and final selection.
- `backend/app/services/openai_service.py` — Reading dispatch, reserved call scheduling and updated generation instructions.
- `backend/app/services/exercise_design.py` — internal mechanical-only question validation.
- `backend/app/services/reading_passage.py` — opt-in bounded semantic reference scope; default legacy reference behavior retained.
- `backend/app/core/generation_diagnostics.py` — enum/count verifier metadata.
- `backend/app/core/deep_generation_diagnostics.py` — optional gated bounded verifier capture.

Tests:

- `backend/tests/test_reading_semantic_verifier.py` — new.
- `backend/tests/generation_test_support.py` — test-only invented transport fixture.
- `backend/tests/test_phase16f1_generation.py`
- `backend/tests/test_critical_reliability.py`
- `backend/tests/test_generation_diagnostics.py`
- `backend/tests/test_deep_generation_diagnostics.py`
- `backend/tests/test_reading_server_passage.py`
- `backend/tests/test_reading_provider_contract.py`
- `backend/tests/test_reading_calibration.py`
- `backend/tests/test_reading_contract_fix.py`
- `backend/tests/test_reading_mixed_repair.py`
- `backend/tests/test_reading_provenance.py`
- `backend/tests/test_evidence_reference_investigation.py`
- `backend/tests/test_reliability_audit.py`

Documentation/evidence: this report, the aggregate private replay script/JSON, and local check runner, redirect/catalog runners, results and logs under `docs/reading-semantic-verifier-*`. No dependency, migration, frontend product, evaluation/persistence, authentication or authorization change was introduced.

## Known limitations

A strict structured response does not guarantee semantic truth. Real-provider paraphrase, factuality, uniqueness and prompt-injection resistance need controlled acceptance; model output remains fallible. Unknown/incompatible configured models fail verification rather than silently weakening its contract. One verifier failure stops the action; latency/cost and real success rates are not measured here. If semantic rejections remove a type after both generation opportunities, the action fails safely; no post-verification repair budget is available. Legacy implicit vocabulary prompts use null target plus the question; newly requested generation prompts explicitly name the target. Existing 12,000-character source window and server passage-selection constraints remain. The isolated SQL concurrency skip and existing bundle-size warning remain.

## ONE future controlled real Reading acceptance — not executed

1. Retain this `development` working tree. Start the local backend/frontend with the existing configured provider and private material access. Keep the current Student, material, CEFR and history; do not rotate files, alter the database or reset history.
2. If private review is desired, explicitly enable local backend `APP_ENV=development`, `GENERATION_DIAGNOSTICS=true` and `GENERATION_DEEP_DIAGNOSTICS=true`, then restart the backend. Keep the diagnostics folder private and ignored by Git. Normal deployment must keep deep capture disabled.
3. Sign in as the authorized test Student and select the existing Reading material. Initiate **one fresh Reading generation action** through the app. This is one `/api/ai/exercise` action, with at most two generation calls plus one verifier call. Do not click Retry, refresh/resubmit, or initiate another skill while it runs. Recovery of an already persisted action makes zero new calls and is not a fresh generation acceptance.
4. Record only HTTP result, request ID and aggregate diagnostics. Verify `provider_call_count <= 3`, one `verifier_called`, the unchanged server-selected passage, five blueprint-ordered questions on success, and no answer key/evidence in the Student response. On failure, confirm no newly persisted partial practice and report the safe result without an automatic retry.
5. Locally adjudicate the bounded private verifier input, all four options and enum output: supported paraphrases/definitions must survive; factual changes, wrong sense, unsupported motives/stronger claims and multiple defensible answers must fail. Evaluate both retained and rejected candidates, not merely the selected answers. A new action need not reproduce the historical capture's 22/3/4 distribution.
6. Verify one durable practice with five questions if successful, then turn off deep diagnostics. Report aggregate counts and verdict disagreements only. Stop for review; do not begin Phase 16F.3 or trigger a second provider action.

Real acceptance is deliberately pending. The integrated architecture is ready for that controlled request, not declared semantically accurate based on mocks.
