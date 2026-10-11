# Reading evidence-reference investigation and repair

Verdict: **EVIDENCE PIPELINE FIXED — READY FOR ONE CONTROLLED READING ACCEPTANCE**.

This verdict covers the repaired contract and offline validation, not a successful real-provider generation. The five latest real answer-support failures remain unadjudicated because their private content was not retained. No paid provider call was made in this turn.

## 1. Real trace and baseline

Branch: `development`. HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. Existing uncommitted work was preserved. No commit, push, deployment or Phase 16F.3 work occurred. No Student history, sessions, CEFR or material was changed.

The latest retained normal metadata matches the supplied trace: Reading/B1, source window [0,9455), four history sessions, eight questions, three scores, HTTP 422 `generation_invalid`. All three provider calls succeeded. Attempts 1 and 3 had attempt-level `EVIDENCE_NOT_IN_SOURCE`, zero recorded returned/parsed/retained candidates, and last stage `CANDIDATE_VALIDATION`. Attempt 2 recorded five returned candidates, zero accepted, one number mismatch, one entity mismatch and three lexical-support failures; its anchor counters were 16 total and 1 supported. Selection failed blueprint coverage. History-similarity counters were zero; persistence was not reached. Zero similarity in this failed trace does not prove that candidate novelty was evaluated: the history stage follows successful final-set validation.

Only the older private capture remains locally. There is no private capture for this latest request. Its raw provider JSON, exact selectors, questions and evidence cannot be reconstructed from metadata. The older capture was not reused as evidence of what the latest provider returned, printed or exported.

## 2. Meaning of attempt-level EVIDENCE_NOT_IN_SOURCE

Before this repair, the sequence was: provider returns → decode JSON → resolve shared passage → enter candidate pool and count rows. `resolve_passage` raised `EVIDENCE_NOT_IN_SOURCE` for a non-array selector, an empty or oversized selector array, non-string selectors or unknown S IDs. Therefore a successful provider return could fail before any candidate row was counted. The observed zero meant **candidate accounting was not reached**, not necessarily that the response contained zero questions.

The exact malformed/unknown subtype cannot be determined for the real attempts. Previous metadata did not distinguish them. It would be incorrect to claim that the model definitely invented IDs.

All objective attempt-scope source-error paths were audited: shared selector resolution and final `parse_exercise` source membership. Final source membership can propagate at attempt scope, although selected questions have already passed the same checks. `_parse_question`/`resolve_row` source errors inside `candidate_pool` are caught per row and do not become attempt failures. The separate Writing/Speaking path can also raise an attempt-level source error for its prompt quotation; it is unrelated to this Reading trace. Envelope failures have a separate fixed category.

The repaired accounting records the number of observed provider rows before shared resolution. A shared failure still has zero parsed candidates, but no longer hides rows that were returned. Existing historical zero counters are not retroactively reinterpreted as an observed row count.

## 3. Evidence-unit contract and schema alignment

`evidence_units` scans the selected source window (maximum 12,000 characters), splits at sentence/newline boundaries, and splits long excerpts at spaces with an 800-character maximum. It emits ordered exact text slices with `S1`, `S2`, etc., capped at 120 units. JSON serialization supplies objects with `id` and `text` inside `source_evidence_units`. The actual unit count for the latest failed request was not logged and cannot be inferred from 9,455 characters alone. The invented test source has five units; future runs record the actual count.

Previously the initial illustrative response required both S and P IDs while P IDs were described in prose as selected-source ordinals. The server actually generates its P catalog by running `evidence_units(passage,'P')` on the assembled passage. The initial P catalog was not explicitly supplied to the provider. Source ordinal and displayed ordinal are different when a subset is selected. Top-ups had an explicit P catalog, but still received initial passage-selection instructions and schema. Simultaneous instructions to provide verbatim quote fields and not return quote strings were contradictory.

The new initial response shape is:

```json
{
  "instruction": "Read and answer.",
  "passage_source_ids": ["S2"],
  "questions": [{
    "question_index": 0,
    "question_type": "detail",
    "difficulty": "standard",
    "question": "What did Sam carry?",
    "options": ["A book", "A bag", "A flower", "An umbrella"],
    "correct_index": 0,
    "evidence": {"source_id": "S2", "answer_support": "The selected fact states what Sam carried."}
  }]
}
```

This is an invented shape example, not a complete five-question exercise or a real provider output. Actual prompt catalogs enumerate the allowed IDs; the parser requires exact case-sensitive strings. Placeholders in the prompt shape are identified as catalog values, not literal valid IDs. The provider response format remains JSON-object mode, not an API-enforced JSON Schema; invalid output remains possible.

Initial generation omits P IDs. The server selects one to eight unique valid S IDs, sorts them into source order, joins their exact texts with newlines, and rejects joined text exceeding 3,000 characters. Each candidate's source ID resolves to its exact unit; that exact unit must also occur in the authoritative displayed passage under the existing normalized membership rule. That same text becomes its internal passage quotation. It is not inferred, paraphrased or guessed.

Top-up prompts preserve the authoritative passage, provide its actual P catalog and allowed P IDs, and request both `source_id` and `passage_id`, with no new passage selectors or quote fields. Initial and top-up response shapes are separate. History-variety attempts with a complete fallback use the initial contract rather than receiving a conflicting top-up schema.

The parser deliberately retains safe backwards compatibility: legacy quote-only rows still pass exact membership and grounding; valid explicit P IDs still resolve; source-only references can derive displayed evidence only through exact membership. A supplied invalid P ID is never replaced by the implicit path. Consistent quote/ID pairs are accepted; conflicting quote/ID pairs reject. Internal references are stripped before parsed question output and persistence. No browser contract or database schema changed.

## 4. Shared passage versus individual candidates

One invalid candidate reference was **already isolated** by `candidate_pool` before this repair. No whole-attempt candidate salvage was necessary. A regression now explicitly demonstrates ten rows with three bad IDs: those three reject and all seven other rows continue through grounding and remain valid.

An invalid shared selector is different: no authoritative passage exists against which to validate otherwise plausible rows. Such an attempt still fails. Unknown shared IDs are not dropped, normalized into known IDs or inferred from candidate content. Shared duplicate/size/order rules remain deterministic. A top-up cannot replace the already validated passage; replacement selectors/text are ignored in favor of that authority.

## 5. Contract defects repaired

- Conflicting quote-field and ID-field instructions were removed; quotes are described as server-resolved internal evidence.
- Initial generation no longer requires a second unsupplied P ID space. Exact source-to-display membership derives its displayed evidence.
- Top-up schema/instructions no longer request initial shared passage selection.
- Complete-fallback variety attempts no longer receive a top-up response shape.
- Provider rows are counted before shared resolution.
- Shared failures now expose a fixed metadata reason; candidate failures have a separate aggregate count.

This repair does not claim that strict rejection of an unknown shared selector was itself a security defect. It fixes contract ambiguity and observability while retaining that rejection.

## 6. Reference diagnostics

`generation_diagnostics.references` accepts only bounded integers, booleans and a closed shared-failure reason enumeration. Fields initialize to zero/false for every attempt. No actual S/P IDs, source text, question/options, keys, private body, identity, credential or exception text is logged.

| Field | Meaning |
|---|---|
| `source_unit_count_available` | Actual source catalog size |
| `source_ids_requested_count` | Maximum selectable source slots: min(8, catalog size), or zero when a retained passage is authoritative; not an observed response count |
| `source_ids_returned_count` / `valid_count` / `unknown_count` | Aggregate shared-selector and candidate source references observed; repeated occurrences count separately; malformed/non-catalog values count as unknown |
| `passage_unit_count` | Actual server-generated displayed catalog size |
| `passage_ids_returned_count` / `valid_count` / `unknown_count` | Explicit candidate P references observed; implicit evidence does not fabricate a returned P ID |
| `candidate_reference_failures` | Rows rejected during reference resolution, including conflicting explicit quotations |
| `shared_passage_reference_failure` | Shared passage could not safely be constructed |
| `shared_passage_reference_reason` | `missing`, `malformed`, `unknown`, `duplicate` or `too_long` |
| `malformed_reference_count` | Malformed selector shape/type or candidate ID types |
| `derived_passage_reference_count` | Exact source-unit membership used to derive displayed evidence |
| `legacy_quote_path_used` / `evidence_id_path_used` | Paths used; these can both be true for a mixed response |

Candidate counters are capped at 1,000. A malformed shared container and an unknown catalog value are distinguishable through the fixed reason and type counter. A missing/bad row reference remains visible independently of shared passage failure. Diagnostic emission remains metadata-only under the existing development/test gating; deep diagnostics remain false by default and were not enabled.

## 7. Five answer-support failures

The latest private answers and quotations are unavailable. Metadata establishes the failure categories, not whether those rejections were semantically correct. No additional paid capture or automatic semantic relaxation was performed.

Invented paired fixtures test number equivalence with a wrong-number negative, correct subject with a wrong-entity negative, direct lexical support with a wrong-color negative, causal actor matching and proposition negation. Positive supported structures pass and their adversarial versions reject. Existing calibration and mixed-root-cause tests also pass, including the prior nine confirmed false-negative shapes. No new structural false negative was confirmed in this investigation; `answer_grounding.py` was not changed. Broader paraphrase/inference failures remain possible and fail closed.

## 8. Anchor counter meaning

`answer_check` sums values from every executed `supporting_clause` call across the attempt. A candidate normally checks source first and passage second; if source fails, passage is not checked. Successful final-set revalidation adds checks again. Multiple candidate alternatives also contribute. These counters therefore are neither unique answer facts nor a per-candidate acceptance rate.

For an unmatched clause, supported count is the largest local overlap with answer anchors, not complete semantic support. Other failures such as polarity/quantity may record total anchors as supported even though the candidate rejects. A successfully accepted candidate has full anchor support in its executed checks, while an attempt containing that candidate can have low aggregate support because other candidates fail. Low counters cannot by themselves diagnose semantic quality. A specific regression proves that a source failure counts no unexecuted passage check.

The invented real-trace regression reproduces exactly 16 total and 1 supported across one number, one entity and three lexical failures, without using private content or bypassing the validator.

## 9. Fuzz behavior and real-trace regression

| Input shape | Required result |
|---|---|
| All valid shared S IDs | Exact source-ordered passage |
| Out-of-order shared IDs | Sort by source order; preserve antecedent order |
| Unknown/lowercase shared ID | Shared failure, fixed `unknown` reason |
| Duplicate shared IDs | Shared failure, `duplicate` / invalid structure |
| Empty/over-eight array, string instead of array, numeric/non-string entries | Shared failure, `malformed` reason |
| Missing selector and no legacy passage | Shared failure, `missing` reason |
| Missing selector with valid legacy passage | Legacy strict validation |
| Oversized joined shared text | Shared failure, `too_long` |
| Unknown/missing/malformed candidate S ID | Reject that row; retain unrelated good rows |
| Nonexistent/lowercase/non-string P ID, including valid S with invalid P | Reject that row; no replacement P guess |
| Source-only candidate | Derive only if its exact source unit is present in the displayed passage |
| Legacy quotation only | Existing membership and grounding checks |
| IDs plus consistent quotations | Resolve and validate exact consistent evidence |
| IDs plus conflicting quotation | Reject that row |
| Valid shared passage plus bad candidate or malformed adjacent row | Other candidates remain usable |
| Invalid shared passage plus otherwise good candidates | Attempt fails; do not invent authoritative text |

The failure-shaped regression uses successful mocked responses with a shared error in attempts 1/3 and five genuinely unsupported answers in attempt 2. It still fails safely, with the specified secondary reasons and 16/1 counters. New accounting records five observed rows even in the shared failures, rather than the historical unobserved zero.

A separate corrected regression supplies real supported invented facts, not validation stubs: an invalid reference is isolated in attempt 1, two candidates survive, two missing types arrive in attempt 2, and the last type arrives in attempt 3. Retained counts are 2 → 4 → 5. The authoritative passage persists and final output covers all five B1 types. No candidate is marked valid without normal evidence and grounding validation.

Candidate budgets remain ten alternatives distributed only over missing types (including 5/5 for two missing types and ten for one). Maximum provider calls remain three, SDK retries zero. No paid or additional verifier call was added.

## 10. Exact implementation scope

Changed production files in this turn:

- `backend/app/services/evidence_units.py`: shared failure classifications, aggregate reference accounting, exact source-only displayed evidence derivation, per-row reference-failure accounting.
- `backend/app/services/openai_service.py`: mode-specific response shapes, enumerated allowed catalogs and explicit contract metadata, removal of contradictory instructions, pre-resolution row counting, safe separation of top-up and complete-fallback variety prompts.
- `backend/app/core/generation_diagnostics.py`: initialized reference fields and bounded metadata whitelist.

Added test file: `backend/tests/test_evidence_reference_investigation.py` (17 test methods including table-driven fuzz cases). Added this report and `docs/reading-evidence-reference-*` offline runners, redirected evidence and logs. Other dirty repository files were inherited; `answer_grounding.py`, frontend and SQL implementation were not changed in this turn.

## 11. Safety invariants

Exact normalized source/displayed membership, proper entity/quantity safeguards, same-proposition polarity checks, exactly five questions, four distinct options, integer key bounds, duplicate rejection, CEFR/blueprint authority and browser answer-key isolation remain enforced. Private PDF extraction, material authorization, Active-profile enforcement, Migration 006 transactional persistence, immutable evaluation and R-01 through R-13 remain covered by passing existing suites. A shared invalid selector or insufficient grounded coverage still fails closed; diagnostics do not grant acceptance.

## 12. Final verification

| Check | Result |
|---|---|
| Existing focused Reading tests | 39 passed |
| New evidence/reference/trace/metric tests | 17 passed as part of full suite |
| Full backend, refreshed after final edits | 269 passed, zero failures |
| Full frontend | 256 passed, 20 files, zero failures |
| Isolated SQL | 49 passed, zero failures, one skipped |
| TypeScript | PASS |
| Python compilation | PASS |
| Production build | PASS |
| `git diff --check` | PASS |

The isolated SQL skip remains true simultaneous multi-connection contention: PGlite is single-connection. Row-locking and competing-finalization behavior were exercised, but multi-process concurrency was not. The build retains its existing non-blocking large-chunk warning. Backend coverage includes diagnostics, grounding calibration, mixed repair, Reading/Listening, Writing/Speaking and reliability checks. Backend and compile were refreshed after final edits; unaffected frontend/SQL/TypeScript/build checks were not repeated unnecessarily.

## 13. Remaining uncertainty and next acceptance

The shared contract ambiguity, counting gap and initial P dependency have been repaired and exercised offline. Real provider behavior is not guaranteed by mocks or JSON-object mode. The five latest semantic failures are unresolved evidence gaps, not proven validator defects or proven model errors. Strict grounding may continue to reject valid paraphrases, and the model may still return invalid selectors or insufficient alternatives.

Exactly **one controlled user-run Reading acceptance** is justified to evaluate this aligned contract with the new aggregate metadata. Use the same Student, material, B1 and history; keep deep diagnostics false. Do not retry automatically after failure. If it fails, inspect its retained metadata before authorizing any further provider call. This turn made no provider call, did not reset data and did not enable or export a private capture.

Stop here. Phase 16F.3 remains unstarted.
