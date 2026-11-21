# Speaking visible-context generation 422: offline forensics

Date: 2026-10-14. Scope: diagnosis only. No production changes, real provider calls, live Supabase access, migrations, commit, push or deployment. All reproduction text is invented; no historical provider body, task, source or expected-answer text was recovered.

## 1. Baseline

Branch `backup/reading-phase16f-stable`; HEAD `501cc803850ec9f28e61b7d41e6bbd84332b12c3`, checkpoint: add material-first Speaking context. Tracked working tree clean on entry and after investigation. Historical untracked documentation remains. New files are this report, the docs-only offline runner, aggregate evidence JSON, safe historical metadata JSON and focused regression log, all prefixed `docs/speaking-visible-real-422-`.

## 2. Real diagnostic facts

The matching metadata-only record was found in local rotating generation logs for request `19c449a6-f201-4b1e-a76a-6e9aee9bf5b6`. It independently confirms B1 Speaking; history counts 6/5/2; outer source 9455 characters; selected block 1449; 31 eligible blocks; catalog 16. Both attempts selected valid evidence index 2, length 83. Both generation calls succeeded, envelope and JSON validated, old local preparation validated, then `OTHER_VALIDATION_FAILURE`, field null, before semantic verification. Generation calls 2, verifier calls 0, local rejections 2, semantic rejections 0, persistence not reached/succeeded, final `NO_VALID_SPEAKING_CANDIDATE` / `SPEAKING_NO_VALID_CANDIDATE`.

HTTP 422 `generation_invalid` is the supplied observed response and the corresponding route mapping; the exported historical HTTP fields are null, not independently captured status evidence. No claim is made that either real candidate used a particular mode or context-ID set.

## 3. Exact control flow and flag meaning

`speaking_generation.generate` requests generation; `speaking_semantics.request` validates envelope and parses JSON; `speaking_task.prepare` checks the seven-field set and enum values; `speaking_source.prepare_evidence` resolves the evidence and validates text, English/productive response constraints and version-1 provenance. At `speaking_source.py:92`, it sets `local_prepare_valid=true` and returns.

**That flag means the older evidence preparation passed. It does not mean all version-2 task/context validation passed.** The remaining interval is:

1. Self-contained mode/context compatibility and hidden-dependency heuristic, or grounded ID validation, contiguous span construction, antecedent expansion and context filtering (`speaking_task.py:57–65`).
2. Construct version-2 snapshot; validate it (`speaking_task.py:66–68`; `speaking_source.py:172–188`).
3. Return evidence; construct verifier payload and student view (`speaking_generation.py:43–44`).
4. Enter `verify`, assemble fixed check schema/policy/system prompt (`speaking_semantics.py:102–138`).
5. Set `semantic_reached=true` at `speaking_semantics.py:139`; only then serialize candidate payload and request the verifier.

The route maps exhausted candidate `ValueError` to 422 at `ai.py:249–250`. Persistence and snapshot encoding occur later. They cannot explain this trace.

## 4. Gate and OTHER_VALIDATION_FAILURE inventory

Unless noted, the listed local `ValueError` has no specific new diagnostic and the generator's `rejected` event assigns `OTHER_VALIDATION_FAILURE`. It is candidate-local, allows one alternative, and prevents verifier entry for that attempt.

| Gate / location | Condition; internal fixed reason | Compatible with both real attempts? |
|---|---|---|
| Task schema, task.py:51–53 | Seven-field set mismatch; specific `SCHEMA_FIELD_SET_INVALID` | No: before old flag, specific category |
| Mode/form, task.py:55 | Wrong type or unknown enum; `Invalid Speaking task mode.`; currently generic | No: before old flag |
| Evidence/source preparation, source.py:67–91 | Bad ID, span, text, productivity or v1 provenance | No: old flag not set; most have specific categories |
| Self compatibility, task.py:58 | Four required-context modes or nonempty/non-[] IDs; `Speaking context is required.` | Yes |
| Self dependency, task.py:61–64 | Extracted material name in question or fixed reference phrase; `Speaking task requires visible source context.` | Yes |
| Context set, task.py:30–31 | Not list, outside 1–4, wrong ID type, unknown, duplicate or missing primary; `Invalid Speaking context references.` | Yes |
| Context order/adjacency, task.py:32–33 | Catalog positions not ascending consecutive; same references error | Yes |
| Context size, task.py:41–43 | Constructed/expanded span exceeds 1200; `Invalid Speaking context.` | Yes |
| Context artifacts, task.py:41–43 | Any line matches artifact or teacher/model-answer prefix; same context error | Yes |
| Context ending, task.py:44 | No terminal sentence punctuation; same context error | Same flag shape; normally redundant for genuine catalog endpoints |
| Version-2 snapshot, source.py:172–188 | Field/version/task/level/text/offset or public-context invariant failure; saved-evidence/task errors | Same flag shape; defensive checks normally implied by successful v1/builder |
| Payload creation, generation.py:43–44 | Type/Key/Index/Attribute error from invalid internal evidence structure | Generic but batch-fatal; one failed attempt, not two |
| Verifier setup, semantics.py:102–138 | Fixed constants/schema/prompt construction failure | No ordinary candidate-dependent gate; internal errors are possible in principle, not demonstrated |
| Source setup, generation.py:14–18 | Type/Key/Index/Attribute error; explicit generic source category | No: before generation/preparation |
| Candidate catch, generation.py:52–58 | Unannotated ValueError gets generic fallback; Type/Key/Index/Attribute explicitly generic then rethrown | ValueError matches; other types batch-fatal |
| Variety/history, generation.py:48–51 | Ranking/similarity errors can fall through the same catch | No: occurs after semantic acceptance |

`generation_diagnostics.py:60` also normalizes unknown category strings to OTHER; line 126 assigns it when no category was recorded. Generic Reading diagnostic helpers exist in the same module, but the active Speaking generator uses `speaking_observe`. Legacy source preparation has its own old flag, but new generation calls `prepare_evidence`, not that legacy path. Verifier parse/verdict failures have semantic diagnostics and raise RuntimeError; they cannot explain zero verifier calls and semantic not reached.

Span slicing, regex iteration, public snapshot construction and fixed verifier schema building introduce no additional explicit candidate `ValueError` gates. Unexpected internal type/key failures remain batch-fatal. No historical exception message/stack or new gate identifier was retained.

## 5. Seven-field provider contract

| Field | Before old flag | After old flag |
|---|---|---|
| question | String, bounds, controls, productive/English checks | Self hidden-dependency heuristic; later semantic matching |
| instruction | String/bounds/controls/productivity | Copied to snapshot; later semantic student-view check |
| evidence_id | Exact catalog membership and authoritative span | Must be included in grounded context IDs |
| expected_response_context | String/bounds/controls | Copied to private snapshot; later semantic check |
| task_mode | Exact enum/type | Required-context compatibility; semantic activity matching later |
| context_requirement | Exact enum/type | Selects self vs grounded rules |
| context_evidence_ids | Presence only in field-set check | [] for self; 1–4 unique known ordered adjacent IDs including primary for grounded |

Provider JSON validity does not establish compliance with these later rules. The prompt explicitly requires adjacent IDs, source order, primary inclusion and [] for self; those restrictions are aligned, but not enforced by generation's JSON-object transport schema. Missing grounded IDs, duplicates, nonadjacency and wrong primary reproducibly pass old preparation then fail.

Contract gaps: the prompt does not enumerate the four locally REQUIRED modes, the 1200-character context ceiling, antecedent expansion cost or broad name/phrase heuristic. An independently answerable personal oral summary is locally forbidden as SELF_CONTAINED even though the prompt describes personal tasks as eligible. This is a demonstrated coverage mismatch, not proof that either historical candidate selected that combination. There is no universal contradiction: valid personal and grounded candidates reach verification and return HTTP 200 with mock acceptance.

## 6. Task modes

All nine known modes pass enum checks. Four require grounded context: CONTEXT_EXPLANATION, CONTEXT_PERSONAL_COMPARISON, ORAL_SUMMARY, DIALOGUE_RESPONSE. The other five permit either form locally. Prompt wording does not have to match a local template: the requested description, reflection, opinion, scenario, explanation and comparison examples all pass local preparation in invented fixtures with appropriate forms/IDs.

`classify` is ordered regex inference used for historical preference/ranking. It is not applied to reject the new candidate before the verifier. The verifier later judges actual mode compatibility. Therefore no pre-verifier `TASK_MODE_SEMANTIC_MISMATCH` gate exists locally.

## 7. Context IDs and adjacency

Grounded arrays must have 1–4 exact IDs, uniqueness, primary inclusion and ascending consecutive **catalog positions**. They are validated, not automatically sorted. Non-adjacent semantically relevant IDs are rejected regardless of possible semantic validity; the provider prompt does explicitly require adjacency. One primary item can pass; there is no minimum multiple-item rule.

Catalog adjacency does not guarantee no omitted source unit lies between endpoints. Exact slicing includes everything in that source interval. Invented omitted metadata between adjacent catalog items triggers the artifact filter. This protects against leaking metadata but is a provider-selection failure the current diagnostic does not identify.

## 8. Self-contained dependency heuristic

Broad daily-routine/theme prompts pass. A source-person fact question fails as intended. Two independently understandable invented tasks falsely fail: a personal prompt referring to something the Student previously mentioned, and a fully introduced fictional classmate scenario whose name happens to match a person extracted from the material. The heuristic checks any fixed phrase/name occurrence, not whether the task actually needs hidden facts. It checks question text; instruction dependence remains a semantic concern. These are confirmed synthetic false positives, not recovered historical tasks.

## 9. Grounded context construction

Exact Teacher span wording is preserved. Synthetic one-item, adjacent multiple-item, comparison, pronoun expansion and two-speaker dialogue cases pass. Unknown/duplicate/missing-primary/nonadjacent/reversed/empty/over-four IDs fail after old preparation. A span over 1200, antecedent expansion over 1200, an omitted artifact pulled in by expansion or contiguous slicing, and teacher-only content all fail with the same generic shape.

Pronoun/dialogue detection prepends up to two preceding regex sentence spans without re-checking their catalog eligibility first. It is a bounded heuristic, not guaranteed antecedent resolution. Expansion can include an artifact or exceed the ceiling although the provider selected a short valid item. The final filter rejects those cases. No relaxation is justified solely from this trace. Catalog endpoint punctuation normally makes the final-punctuation guard redundant; no genuine-catalog counterexample was found.

## 10. Variety

Preferred historical modes are prepared before the provider call. Actual candidate `variety_cost`, history penalty, similarity and fallback ranking run after `await verify` returns true. Even repeated accepted work is retained as a valid fallback. Variety cannot explain the recorded semantic-not-reached failure. A proposed VARIETY_SELECTION_INVALID category is unnecessary for this incident.

## 11. Offline reproduction results

Runner: `speaking-visible-real-422-offline.py`; aggregate evidence: `speaking-visible-real-422-offline-evidence.json`. Invented source: 16 catalog items, selected E2 index 2 and exact 83-character quote, source block 1301 characters. This matches catalog/primary structure, not private source wording or full source/history lengths.

The 20,160 matrix entries cross all 9 modes, both forms, all 16 primary IDs, every possible contiguous 1–4 ID array within that catalog, [] and representative malformed sets. Some arrays overlap the representative cases; totals are execution counts, not unique valid task counts. The fixed neutral question is used to test structural acceptance, not semantic mode quality. Arbitrary malformed arrays are not exhaustively enumerable.

| Matrix result | Count |
|---|---:|
| Local prepare passed | 1430 |
| Self mode/context compatibility rejection | 10000 |
| Grounded reference rejection | 8730 |
| Rejections with old flag true / OTHER / semantic false | 18730 |

These rejected combinations are expected negative fixtures, not failed test assertions. All completed runner assertions passed. It also records 32 targeted special cases. Six full generator fixtures reproduced two successful mocked generation responses, two local rejections, no semantic call and exhaustion: nonadjacency, missing primary, self-summary mismatch, independent mentioned phrase, excessive context and antecedent artifact.

Four mocked HTTP cases: nonadjacency and self-summary return 422; valid personal and grounded explanation return 200 with one verifier call. Rejected cases have one mocked action-recovery RPC call and no final persistence; accepted cases have recovery plus persistence. RPC call count must not be mistaken for practice persistence or live database mutation. External provider calls and live database calls: zero.

## 12. Historical recoverability

The matching metadata record does not store task_mode, context_requirement, ID-set validity, dependency flags, context size/expansion/artifact result, v2 completion or rejection gate. No request-named capture file was found by filename inspection. Speaking generation does not retain candidate bodies for this path. No private captures/provider bodies were inspected. Two candidates can have identical recorded evidence metrics while failing different new gates, as the offline reproductions demonstrate.

Consequently the precise historical gate is **not recoverable from the available safe diagnostics**. This is not a verifier transport/contract incident: no verifier call was attempted.

## 13. Proven conclusion

Failure is localized to the post-evidence / pre-semantic interval. The strongest evidence-supported explanation is a new task/context ValueError collapsed into the generic category. The source preparation flag's narrow scope and loss of the subsequent rejection reason are confirmed. Several concrete gates reproduce the entire failure shape; selecting one as the real cause would be speculation. There is no proven production fix for these particular two candidates yet.

## 14. Smallest safe future remediation

First add gate-specific, fixed safe diagnostics without changing acceptance rules. Align the generation prompt with the existing REQUIRED mapping and context budget, then determine the actual failing gate before changing it. If confirmed, address independent-task heuristic false positives narrowly; do not bypass the semantic student-view check, relax provenance/adjacency or truncate context silently. No change has been implemented in this task.

## 15. Smallest diagnostic enhancement

Preserve the old evidence flag for compatibility; add `task_prepare_reached`, `task_prepare_valid` and a fixed `task_validation_stage`. Record exact mode/form only after allow-list validation; bounded ID count, primary inclusion, uniqueness/known/order/adjacency booleans; bounded expanded-context length and antecedent-added/artifact booleans. No arbitrary exception messages, IDs, names, text or provider bodies.

Justified fixed categories: TASK_MODE_INVALID, CONTEXT_REQUIREMENT_INVALID, MODE_CONTEXT_MISMATCH, CONTEXT_ID_SET_INVALID, CONTEXT_PRIMARY_EVIDENCE_MISSING, CONTEXT_IDS_NON_ADJACENT (including order), CONTEXT_TOO_LONG, CONTEXT_SOURCE_ARTIFACT, CONTEXT_CONSTRUCTION_FAILED (terminal/span invariant), SELF_CONTAINED_DEPENDENCY_INVALID, SNAPSHOT_V2_INVALID and OTHER_TASK_VALIDATION_FAILURE. Separate SELF IDs mismatch from required-mode mismatch through a fixed field/reason. Extend the diagnostic field allow-list for the three new contract fields. Keep observation harmless and fail closed. Semantic mismatch belongs to the later verifier, not a fabricated local gate.

## 16. Future files

Likely diagnostics: `backend/app/services/speaking_task.py`, `backend/app/core/generation_diagnostics.py`, and tests. Prompt alignment: `backend/app/services/speaking_generation.py`. Snapshot diagnostic wrapping may need `speaking_source.py`. No Reading, transcription, evaluation, frontend or database changes are indicated by this incident. `speaking_semantics.py` need not change merely to report these local failures.

## 17. Checks and required tests

Executed focused regression command: unittest modules `test_speaking_s5_diagnostics`, `test_speaking_visible_context`, `test_speaking_s3`. **74 run: 73 passed, 0 assertion failures, 1 ERROR.** The existing `PreservationTests.test_all_other_tracked_production_files_frozen` requests `a63c538:backend/app/services/speaking_task.py`, which does not exist in that old commit. This is a historical preservation-harness error, not evidence that current files changed; tracked diff against current HEAD is empty and diff check passes. The error was not hidden, skipped or fixed.

The matrix and mocked generation/HTTP assertions passed on the completed run. Two initial synthetic-fixture assertions needed correction (exact invented quote length and a colon causing single-speaker catalog exclusion); these changed docs-only fixtures and were not application failures. Full backend/frontend, TypeScript and build were not rerun: this forensic task changes no application code. Previous totals are not represented as fresh passes.

Future diagnostics tests must cover each gate/category after old preparation, v2 completion flag ordering, no private sentinels, invalid enums before old flag, logger failure/disabled parity, unchanged budgets/status/persistence, exact source and accepted personal/grounded paths. Prompt changes need REQUIRED/budget alignment tests. Any heuristic fix needs independent-task positives and hidden-source negatives, plus existing Reading/Speaking regression suites. Repair the historical test's baseline handling separately before relying on its preservation verdict.

## 18. Another real generation

**Not justified yet.** An uninstrumented paid retry would repeat the observability gap. After authorized safe gate diagnostics and offline coverage, one controlled generation could resolve which gate actually fires. No retry or new provider action was taken or requested here.

SPEAKING VISIBLE REAL 422 FORENSICS — INSUFFICIENT TELEMETRY
