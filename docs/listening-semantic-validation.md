# ULex Listening L2 — Semantic candidate validation

Branch: `backup/reading-phase16f-stable`  
HEAD: `25aef79ae78e112511239804145a660c2fa4dbc9`  
Baseline: [Listening L1 source hardening](listening-source-hardening.md). Existing uncommitted L1 work was preserved. Verification performed offline on 11 October 2026. No real provider request, live Supabase mutation, commit, push or deployment.

## 1. Confirmed real failure and structural replay

Request `f7227fa3-9413-454a-8d7c-ce1a2b2ce1d3`, action `f0b53e33-9972-4a3a-88de-14a23087c0fb`: Listening, verified B1, 9,455 extracted PDF characters. The retained local metadata record confirms:

| Attempt | Returned | Parsed/retained | QUESTION_NOT_RELEVANT | ANSWER_NOT_SUPPORTED | Entity mismatch flags | Low lexical support flags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 0 | 2 | 8 | 5 | 5 |
| 2 | 10 | 0 | 2 | 8 | 3 | 7 |
| 3 | 10 | 0 | 2 | 8 | 3 | 7 |

All three transports returned successfully. The final stage was `FINAL_SET_VALIDATION`, with `generation_invalid`; persistence was not reached. No session was generated for subsequent TTS. All attempts recorded evidence-ID use, zero candidate reference failures and no legacy quote path.

The local normal diagnostic file was inspected with shared read access; no unrelated private capture was read. There is **no retained private candidate/script capture for this request**. The structural replay reproduces these metadata totals: 30 returned, 0 retained, 24 answer-support rejections, 6 relevance rejections, 19 low-lexical flags and 11 entity flags. It does not reconstruct candidate bodies or adjudicate their meaning.

Downstream answer/relevance checks show that the L1 suitability/provenance guards had already passed. No L1 source/reference failure is demonstrated. Exact historical script bytes cannot be independently recovered from these aggregate records. Historical semantic validity remains **NOT DETERMINABLE**: the entity flags might include real factual defects, and low lexical overlap does not establish either correctness or incorrectness.

Evidence: [retained safe metadata](listening-l2-real-failure.json), [structural replay](listening-l2-structural-replay.json), [offline replay script](listening-l2-structural-replay.py).

## 2. Exact legacy validation path and root cause

The L1 route authorized the material, extracted its private PDF, selected a contiguous script, and passed that selected script to `generate_exercise`. The generation service revalidated the script before provider setup. Provider questions cited its `S` catalogue; `bind_script` prevented replacement before candidate parsing.

The legacy Listening path then called:

`candidate_pool → resolve_row → _parse_question → supported_answer → supporting_clause → select_candidates → parse_exercise`

`parse_exercise` applied the same support checks again to the final set. The material argument on this path was the **selected script**, not the full 9,455-character PDF. Evidence IDs resolved against that script's source catalogue. `supported_answer` evaluated the proposed option against both `source_quote` and `passage_quote`, using the selected script for context.

Exact emitters:

- `answer_grounding.supporting_clause` constructs normalized content anchors and requires them to fit a quoted clause plus bounded adjacent identity context. If no matching clause exists, it selects `ANSWER_ENTITY_MISMATCH`, `ANSWER_NUMBER_MISMATCH` or `ANSWER_LEXICAL_SUPPORT_LOW` and calls `fail`, normally producing `ANSWER_NOT_SUPPORTED`.
- That function also checks question anchor/predicate/name overlap. Failed relevance can call `fail(..., category='QUESTION_NOT_RELEVANT')`, including an entity-mismatch subreason.
- `exercise_design._vocabulary_target` can separately produce `QUESTION_NOT_RELEVANT` when an explicitly detected target is absent. The retained aggregate record does not identify the precise emitting branch for each of the six relevance failures.
- `answer_grounding.fail` records the fixed answer subreason and raises the local validation error. `_parse_question` invokes this before accepting a candidate; the legacy final parser invokes it again.

This bounded lexical/grammar mechanism is not semantic entailment. It can reject supported definitions, paraphrases and coreference when the necessary wording falls outside its closed rules. For the 19 recorded low-lexical cases, lexical support was the decisive local rejecting gate. The architecture used that heuristic as the final judge without a Listening semantic verifier. No synonym dictionary was expanded, and the shared legacy validators remain unchanged for unrelated callers.

## 3. Listening-specific architecture and call budget

The generation service now dispatches Listening to its own bounded pipeline after L1 selection and client setup. Reading's dispatch, selectors, verifier, prompts and review logic retain their existing behavior.

| Step | Work | Bound |
| --- | --- | --- |
| Generation 1 | Fixed server script; candidate questions | Up to 10 candidates |
| Optional generation 2 | Missing mechanically valid types, or justified history variety | Up to 10 candidates; same script |
| Semantic verification | One batch over retained candidates | At most 20 candidates; one call |
| Final selection | Verified survivors only | Exactly five CEFR blueprint slots |

There are **at most three logical generation/verification calls**, with no fourth repair request or SDK automatic retry. Complete coverage without a history trigger proceeds directly to verification, consuming two calls. The client retains `max_retries=0` and 45-second timeout; the verifier additionally has a 45-second async deadline. A missing mechanical blueprint after two attempts fails without verification. A deficient semantic blueprint fails after the one verifier call.

The existing subsequent session-TTS request is a separate audio operation. L2 does not alter that operation or synthesize audio during this task.

## 4. Mechanical checks versus semantic judgment

Listening preparation reuses `_parse_question(..., mechanical_only=True)` and exact evidence resolution. It checks candidate indexes, permitted CEFR types, difficulty, nonempty bounded text, four distinct options, integer key range and exact source evidence. Repeated literal evidence is located by its exact source ID; ambiguous legacy citations fail conservatively. Local relevant context includes adjacent source units, bounded to 1,600 characters; overall discourse types use the complete script, bounded to 3,000 characters.

The new path does **not** call legacy `supported_answer`, `_vocabulary_target`, or the legacy final `parse_exercise`. Lexical overlap, tokenized capitalization/entity guesses and keyword-only relevance are no longer final Listening support gates. A final mechanical recheck applies to the exact approved objects, without re-entering those lexical validators.

The verifier receives the authoritative script, server-owned candidate index/type, question, four options, proposed key, exact cited evidence and bounded relevant context. Its strict response contains only:

- `candidate_index`
- `semantic_verdict`: SUPPORTED / CONTRADICTED / UNSUPPORTED / UNCERTAIN
- `unique_answer`
- `supported_option_index`
- `type_compatible`
- `reason_code`, drawn from a fixed small enum

No rich WHY, option explanations, provider reasoning or chain-of-thought is requested or retained. One universal positive reason (`SUPPORTED`) avoids a separate positive reason/type contract. Negative reasons identify insufficient support, entity/number/time/negation/cause/event errors, unsupported inference, multiple supported options, type mismatch, ambiguity or key mismatch.

## 5. Actual type and unique-answer compatibility

The verifier independently checks question meaning against its server-supplied type. For B1: Detail requires a specific stated fact/event; Main Idea concerns the full script; Vocabulary concerns an actual expression's contextual meaning; Cause/Effect requires the genuine causal/conditional relationship and direction; Inference requires a conservative conclusion that is licensed but not explicitly stated. Instructions also cover the existing other-CEFR Sequence/Purpose/Interpretation/Implication slots.

A Detail-shaped question labeled Main Idea cannot pass `type_compatible`. Type classification uses semantic verification rather than a local keyword classifier. The verifier must examine all four options, require exactly one defensible answer and preserve the proposed key. SUPPORTED acceptance requires true uniqueness and type compatibility, the exact proposed key and the positive reason. A different supported index is rejected; the backend never changes the answer key. Uncertainty, ambiguity or no determinable answer fails closed.

## 6. Candidate isolation and final blueprint

The entire response must first have a safe index mapping: expected result count, all indexes present exactly once, correct primitive types, fixed enums and no unknown fields. Reordered results are safe when this mapping is complete.

Transport failure, refusal, incomplete/filter response, invalid/duplicate-field JSON, malformed core schema, and missing/duplicate/unknown index mapping are batch-fatal. There is no verifier retry or partial acceptance from an unsafe mapping.

Within a mapped batch, unsupported/contradicted answers, incompatible type, non-unique answer, key mismatch and inconsistent known semantic relationships reject that candidate and preserve other safe survivors. Final selection applies history/diversity preferences only to approved objects. B1 requires exactly one Detail, Main Idea, Vocabulary, Cause/Effect and Inference in blueprint order. Missing survivors return controlled `generation_invalid` and cannot reach persistence. Transport errors retain a controlled unavailable response.

## 7. L1, privacy and persistence preservation

`listening_source.py`, both routes, the TTS service, all Reading source files, shared exercise/evidence validators, scoring, authorization, action RPCs and migrations remain byte-identical to the L2/L1 baseline. The sole changed existing production file is `openai_service.py`, adding the Listening-specific dispatch. Three new Listening modules contain the new behavior.

L1 still selects an exact contiguous English interval from an authorized private Teacher PDF. Artifact/instruction boundaries, no non-adjacent stitching, exact source wording and provider-replacement rejection remain intact. TTS still receives the private persisted server script and enforces the existing session ownership/suitability gates.

Pre-submit responses retain the existing safe projection: session/skill/level/instruction/questions/options and compatibility fields such as `script: null`. No actual script, correct index, verifier result, supported option, reason code or rich review metadata is returned. RPC question records contain only question/options/backend key; the private passage uses the existing field. No Listening WHY metadata is persisted.

Route tests confirm authoritative profile CEFR, safe projection, failed-semantic/malformed-mapping persistence denial and same-action recovery without further generation/verifier calls. Existing scoring, session ownership, Result/History/Progress and reliability regressions continue to pass.

**NO NEW MIGRATION REQUIRED.** Migration 008/009's Reading review schema and all migration 001–009 files were preserved.

## 8. Safe observability

The `listening_semantics` diagnostic record stores bounded aggregate fields: `semantic_verifier_called`, `candidate_count_verified`, `candidate_count_accepted`, `candidate_count_rejected`, retained blueprint types, fixed batch-failure enum and rejection counts:

- LISTENING_SEMANTIC_UNSUPPORTED
- LISTENING_SEMANTIC_CONTRADICTED
- LISTENING_TYPE_INCOMPATIBLE
- LISTENING_NON_UNIQUE_ANSWER
- LISTENING_KEY_MISMATCH
- LISTENING_INVALID_SEMANTIC_RELATIONSHIP

Rejection flags may overlap for a candidate; accepted/rejected candidate counts are separate exact totals. Batch-fatal responses leave verified count zero and record the fixed failure category. Generation begins with an explicit false/zero record. Logical call totals include the verifier. The diagnostics helper is harmless on logging failures and ignores arbitrary text, unknown fields and wrong primitive types. The L2 path does not capture provider prose/question/options/script/reasoning in development diagnostics.

## 9. Regression results and limits

| Check | Result |
| --- | --- |
| New L2 semantic/route tests | 37 PASS |
| Listening L1 tests | 25 PASS |
| Combined focused L1/L2 | 62 PASS |
| Full backend | 498 PASS; 0 failures/errors |
| Full frontend | 316 PASS across 23 files |
| Isolated PostgreSQL, migrations 001–009 | 63 PASS, 0 FAIL, 1 SKIPPED |
| TypeScript | PASS, exit 0 |
| Python compile | PASS, exit 0 |
| Production build | PASS, exit 0 |
| `git diff --check` | PASS, exit 0 |
| Real providers / live mutations | 0 / 0 |

The full backend includes generation, objective scoring, authorization/security, TTS route ownership, action recovery/idempotency, persistence, Reading regressions and the existing R-01–R-13 reliability suite. SQL checks cover real migration application/reapplication, private browser boundaries, atomic persistence/completion, rollback and Reading review parity. The SQL skip is true simultaneous multi-connection lock contention: the isolated PGlite runtime is single-connection.

Invented tests exercise positive low-overlap paraphrases/contextual Vocabulary/Main Idea/Inference, negative entity/number/time/negation/causal/inference cases, multiple valid options, type mismatch, wrong key, local rejection with replacement, deficient blueprints, unsafe mappings, duplicate JSON, privacy, call bounds, history fallback and recovery. Semantic oracle responses are explicitly mocked: these tests prove enforcement and isolation, **not real-model semantic accuracy**. The original candidates are unavailable for adjudication. One real controlled test remains necessary. Existing L1 suitability limits and absence of durable audio caching remain unchanged.

Non-blocking notices: existing Vite JSON-import/large-chunk warnings, configured LF/CRLF notice and test dependency deprecation warning.

Evidence: [check summary](listening-l2-checks.json), [baseline](listening-l2-baseline.json), [focused log](listening-l2-focused.log), [backend log](listening-l2-backend.log), [frontend log](listening-l2-frontend.log), [SQL evidence](listening-l2-sql-evidence.json), [SQL log](listening-l2-sql.log), [TypeScript](listening-l2-typescript.log), [compile](listening-l2-compile.log), [build](listening-l2-build.log), [diff](listening-l2-diff.log). New suite outputs use the L2 namespace.

## 10. Exact L2 files changed

Production:

1. `backend/app/services/openai_service.py` — three-line Listening dispatch after unchanged Reading dispatch.
2. Added `backend/app/services/listening_generation.py` — bounded generation/retention/history and one verifier batch.
3. Added `backend/app/services/listening_semantics.py` — mechanical preparation, context, strict semantic contract, candidate-local rejection and approved-only finalization.
4. Added `backend/app/core/listening_diagnostics.py` — aggregate-only bounded observability.

Tests:

1. Added `backend/tests/test_listening_semantics.py`.
2. `backend/tests/generation_test_support.py` — explicit Listening transport verdict fixture.
3. `backend/tests/test_listening_source.py` — preserve L1 assertions while accounting for L2 call bounds.
4. `backend/tests/test_phase16f1_generation.py`.
5. `backend/tests/test_reading_contract_fix.py`.
6. `backend/tests/test_reading_mixed_repair.py`.
7. `backend/tests/test_critical_reliability.py`.
8. `backend/tests/test_reliability_audit.py`.
9. `backend/tests/test_evidence_reference_investigation.py`.

Existing test updates adapt Listening transports/call-count assertions only; Reading assertions and production behavior are preserved. Earlier L1 route/source/test changes remain in the working tree and are not new L2 production changes.

Documentation/tooling: this report; `listening-l2-baseline.json`, `listening-l2-checks.json`, `listening-l2-real-failure.json`, `listening-l2-structural-replay.py/.json`, `listening-l2-backend-check.py`, `listening-l2-sql-check.mjs`, `listening-l2-evidence-redirect.cjs`, and generated `listening-l2-*` logs/evidence. No frontend production file, live resource or migration changed.

## 11. ONE controlled real Listening test

No real request was made in this task. For the next explicitly authorized acceptance step:

1. Ensure the backend is running the new code; retain the verified B1 Student and an enrolled Teacher material. Begin **one fresh Listening action** instead of repeatedly retrying a previous action.
2. Trigger generation once. Capture only safe diagnostic aggregates and the request ID; do not publish script/options, headers, tokens or provider bodies. Stop after this attempt, including on failure.
3. Confirm at most two generation calls and one semantic batch; inspect candidate acceptance/rejection counts and the complete verified B1 blueprint. Generation must not persist if a required type is missing.
4. On success, confirm the pre-submit response contains no script/key/verifier details. The existing separate TTS operation should play the server-persisted excerpt. Submit once and confirm score, completed transcript, Result and History.
5. If it fails, retain the safe request metadata for diagnosis; do not automatically request another paid generation. Historical success or semantic correctness must not be inferred from transport success alone.

LISTENING SEMANTIC VALIDATION COMPLETE — READY FOR CONTROLLED REAL TEST
