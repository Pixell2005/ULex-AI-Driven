# Reading semantic verifier: candidate fault isolation

Date: 2026-10-11. Branch: `development`, HEAD `4be1b92`. Substantial earlier uncommitted work was present and preserved. This task performed no provider request, live Supabase operation, deployment, commit or push.

## 1. Latest real failure evidence

Request `9e763878-107e-4a0a-a360-7e2beb5dc966`, action `b24afdc8-6426-4e79-acb7-6de749a19504`: two generation calls retained 18 candidates with complete B1 type coverage. The single semantic call returned 18 results, HTTP 2xx, finish `stop`, no refusal; reported usage was 5,998 prompt and 2,841 completion tokens. Thirteen review metadata rows had passed before a Vocabulary row failed `SEMANTIC_REVIEW_GENERIC_EXPLANATION`, with `NOT_SUPPORTED` assessment and `GENERAL_EXPLANATION_INVALID`. One earlier Main Idea candidate was contradicted. The request returned controlled 422 and never reached persistence.

The retained structural capture confirms the mapped failure at candidate 14 and preserves original PASS evidence for 13 rows. Private questions, options, contexts and review prose are not reproduced in this report.

## 2. Why batch-wide abort was brittle

`reading_semantics.parse_results` previously re-raised a known `ReviewContractError` from one candidate. The verifier exception handler converted that into whole-batch provider-contract failure. Thus a correctly rejected generic explanation discarded unrelated valid candidates and prevented later rows from being assessed. The transport, result count and index mapping were not the problem.

## 3. Deliberate failure matrix

| Condition | Scope and behavior |
| --- | --- |
| Transport, timeout, HTTP/API error, refusal, truncated/content-filtered/empty/oversized response | Batch-fatal; existing controlled failure, no verifier retry. |
| Invalid JSON, duplicate JSON fields, invalid top-level object/results array or extra root fields | Batch-fatal. |
| Result count mismatch; non-object row; missing, non-integer, out-of-range, duplicate or incomplete result indexes | Batch-fatal; full correspondence preflight precedes any approval. |
| Unknown row fields, missing core wire fields, invalid core verdict/reason enum, non-boolean compatibility/uniqueness, out-of-range/non-integer supported option | Batch-fatal strict core wire-schema violation. Core wire fields remain strictly required; rich-review fields are treated separately. |
| Validly parsed reason incompatible with verdict/type; invalid negative-result relationships | Candidate-fatal; reject mapped row and continue. |
| Contradiction or uncertainty | Candidate rejected under existing conservative policy. |
| `type_compatible=false`, non-unique answer, proposed-key disagreement, literal factual veto | Candidate rejected; no repair or relabeling. |
| Missing rich-review fields; malformed option assessments; invalid type/status/key relationships; generic/circular/prohibited correct or distractor prose | Candidate-fatal known review failure; entire candidate rejected. |
| Unexpected internal validator/parser exception | Batch-fatal; no assumption that the quality validator completed safely. |
| Too few fully valid survivors to fill every required type | Final blueprint fails closed with controlled `generation_invalid`; no persistence. |

This isolates known candidate-local relationships and review failures while retaining strict core schema and mapping safeguards. Invalid candidates are never sanitized into valid ones.

## 4. Per-candidate flow

First validate the complete envelope, row count, core fields and one-to-one indexes. Only then process mapped rows. Clear stale metadata on each candidate, apply reason/verdict/type and key/uniqueness checks, then run the unchanged strict rich-review validator. Catch only known `ReviewContractError` as a candidate rejection, record safe facts and continue. Unexpected internal errors still abort safely.

Only a row passing every required acceptance check receives review metadata and enters the approved pool. All safely parsed rows are processed before final selection. No explanation is removed, replaced, synthesized or repaired.

## 5. Final blueprint and atomicity

B1 still requires exactly one Detail, Main Idea, Vocabulary, Cause/Effect and Inference. Existing selection/finalization consumes only approved objects, verifies ordered type membership and mechanical invariants, and validates full metadata/provenance again. A valid replacement can fill a rejected candidate's slot. Without a valid survivor for a required type, the route returns controlled 422 without reaching persistence.

The new 18-row offline route regression exercises actual finalization and the mocked atomic RPC boundary: generation succeeds with five valid questions, omits the rejected Vocabulary candidate and performs three logical provider-boundary calls. A companion route test removes every Main Idea survivor, returns `generation_invalid`, calls recovery only and performs no persistence.

## 6. Generic explanation remains rejected

The same `GENERAL_EXPLANATION_INVALID` quality rule rejects the complete Vocabulary candidate. Its metadata remains absent; a valid alternate Vocabulary candidate may survive independently. Tests also reject generic correct explanations and malformed rich metadata. There is no frontend template fallback or local WHY synthesis.

## 7. Type compatibility preserved

The existing required boolean schema, independent semantic type instructions and false-type rejection remain. A Detail-shaped question cannot be relabelled or retained in a Main Idea slot. Missing/non-boolean core compatibility remains a schema failure. Candidate isolation does not change the verifier prompt, response schema, reason matrix or type definitions.

## 8. Passage cleanup preserved

`reading_suitability.py`, `reading_passage.py`, passage variety and source-selection code are unchanged from this task's baseline. The latest trace's reported exclusions (`SOURCE_LABEL_FRAGMENT=1`, `STANDALONE_NUMBER=3`) are preserved architectural evidence; no new live passage was generated here. Boundary, suitability, exact-source provenance, reference-cardinality and history/variety regressions pass.

## 9. WHY, security and persistence preserved

The strict semantic review quality contract, Migration 009 meaning/paraphrase validation, ownership checks, public metadata projection, answer-key hiding, objective scoring and atomic persistence are unchanged. Every accepted final row still carries a correct explanation, four valid option assessments, distinct explanations, distractor-specific WHY and exact provenance/evidence. Action/idempotency and transaction boundaries remain intact.

Provider orchestration and budget are unchanged: at most three logical calls, no fourth repair request, disabled SDK retries, existing 45-second verifier timeout and existing token/output caps. No live provider was called in this task.

## 10. Safe diagnostics

Normal diagnostics retain bounded verified/accepted/rejected counts, supported/contradicted/uncertain counts, fixed candidate-rejection reason counts, valid/invalid review metadata counts and surviving type enums. `first_candidate_failure` is a fixed enum and does not imply batch failure. `verifier_failure_reason` remains reserved for an actual batch failure.

Existing first review-failure subreason/type/assessment/style evidence is preserved with first-write behavior. Opt-in private structural rows additionally retain their first fixed candidate rejection reason; candidate index appears only there. Later review results continue to receive PASS/FAIL observations. Byte caps, environment gates, harmless diagnostic failures and privacy whitelists remain enforced. No arbitrary exception message or private prose is added to normal diagnostics.

## 11. Offline structural replay and limits

`reading-isolation-structural-replay.py` reads retained structure locally and emits counts/enums only. It checks all 18 indexes against the retained server input's type/proposed key without reconstructing question or explanation prose.

| Retained evidence | Result |
| --- | --- |
| Original fully passed metadata rows, with compatible type/key/reason/status structure | 13: indexes 0–10, 12, 13 |
| Confirmed valid type counts | Detail 4; Main Idea 3; Vocabulary 2; Cause/Effect 2; Inference 2 |
| Confirmed rejected | Index 11 contradicted; index 14 invalid generic Vocabulary explanation |
| Later rows lacking original local prose validation | Indexes 15, 16, 17 |
| Complete B1 type representation among the 13 confirmed valid rows | YES |
| Exact new-parser replay of historical WHY prose | SKIPPED: verifier output explanation bodies were intentionally not retained |
| Exact historical final-selection/persistence counterfactual | NOT PROVEN: type coverage is proven; later WHY and final selection constraints are not replayed |

The 13 earlier PASS rows remain independent evidence. No later candidate is falsely marked valid. Separate invented 18-row regressions prove that the new parser reaches later rows, rejects the generic row, retains safe survivors and can finalize/persist a complete set. Fixture verifier verdicts do not measure real-provider semantic accuracy.

## 12. Migration conclusion

**NO NEW MIGRATION REQUIRED.** Migrations 001–009 are unchanged; no Migration 010 was created. Migration 009 is already live according to the user. The fix changes verifier control flow and bounded diagnostics, with no persisted-schema change and no live SQL operation.

## 13. Regression totals

Final results are recorded in the task-prefixed logs and evidence files. The focused isolation tests are included in the full backend total; R-01 through R-13 observations are also part of backend coverage, not extra unique test cases.

| Check | Result |
| --- | --- |
| New candidate-isolation tests | 8 PASS, 0 FAIL |
| Full backend | 436 PASS, 0 FAIL |
| R-01 through R-13 | 91 PASS observations, 0 FAIL |
| Full frontend | 316 PASS across 23 files, 0 FAIL |
| Isolated PostgreSQL migrations 001–009 | 63 PASS, 0 FAIL, 1 SKIPPED |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| `git diff --check` | PASS |

Coverage includes semantic verifier/WHY/meaning/reasons, structural observability, type compatibility, passage suitability/variety/boundary/provenance, references, Result/type outcomes, objective scoring/review, ownership/security, action/idempotency and atomic persistence. The first frontend attempt ran no tests because sandbox temporary-cache renames returned EPERM. A workspace-local disposable cache runner addresses that restriction without changing application code.

The requested out-of-sandbox retry was not executed: automatic permission review timed out. The final frontend PASS uses the workspace-cache alternative. SQL initially could not resolve its existing PGlite installation through the sandbox's substituted TEMP path; explicitly pointing the task runner at the already installed local module resolved this without installing dependencies or contacting a service.

SQL's skip is true simultaneous multi-connection lock contention: PGlite is single-connection; serialized competing finalizations and row locking are exercised. Production build passes with the existing large-chunk warning. Historical output-prose replay and the new controlled real-provider test remain explicitly unperformed; they are not included in PASS totals.

## 14. Exact task files

Production modified:

- `backend/app/services/reading_semantics.py`
- `backend/app/core/verifier_diagnostics.py`
- `backend/app/core/deep_generation_diagnostics.py`

Existing tests updated for deliberate candidate-local behavior:

- `backend/tests/test_reading_semantic_verifier.py`
- `backend/tests/test_reading_reason_contract.py`
- `backend/tests/test_reading_verifier_observability.py`
- `backend/tests/test_semantic_review_metadata.py`
- `backend/tests/test_semantic_review_observability.py`

New tests/report/runners/evidence:

- `backend/tests/test_reading_candidate_isolation.py`
- `docs/reading-semantic-candidate-fault-isolation.md`
- `docs/reading-isolation-baseline.json`
- `docs/reading-isolation-preservation.json`
- `docs/reading-isolation-backend-check.py`
- `docs/reading-isolation-evidence-redirect.cjs`
- `docs/reading-isolation-sql-check.mjs`
- `docs/reading-isolation-structural-replay.py`
- `docs/reading-isolation-structural-replay.json`
- `docs/reading-isolation-suite-phase16f2b-audit-evidence.json`
- `docs/reading-isolation-expected-catalog.json`
- `docs/reading-isolation-sql-evidence.json`
- `docs/reading-isolation-focused.log`
- `docs/reading-isolation-backend.log`
- `docs/reading-isolation-frontend.log` — original cache-permission failure, no tests executed.
- `docs/reading-isolation-frontend-workspace.log` — final passing frontend run.
- `docs/reading-isolation-replay.log`
- `docs/reading-isolation-sql.log`
- `docs/reading-isolation-typescript.log`
- `docs/reading-isolation-compile.log`
- `docs/reading-isolation-build.log`
- `docs/reading-isolation-diff.log`

The preservation inventory compares 160 pre-existing source/test/migration files: three intended production files and five existing test files changed; the remaining 152 are unchanged. Frontend source, semantic review quality rules, passage cleanup, persistence and migrations remain unchanged. Disposable test cache lives under ignored `frontend/node_modules`; generated production build output is ignored. Earlier working-tree changes were preserved.

## 15. Real test required

One separately authorized controlled real Reading generation is still required to verify provider behavior with candidate-level isolation. Use a new action, inspect aggregate rejection/survivor counts and verify all five final types, rich WHY, exact passage boundaries, persistence and scoring. The invalid Vocabulary candidate must never be selected merely to fill a slot. This task has not triggered that real test.

**READING SEMANTIC CANDIDATE ISOLATION COMPLETE — READY FOR CONTROLLED REAL TEST**
