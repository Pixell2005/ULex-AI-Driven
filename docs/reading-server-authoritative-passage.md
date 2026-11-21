# Reading server-authoritative passage architecture

Verdict: **SERVER PASSAGE ARCHITECTURE PASSED — READY FOR ONE DEEP READING ACCEPTANCE**.

This is an offline architectural verdict. Real Reading acceptance has not been repeated. Residual real grounding failures remain unadjudicated; no semantic success is claimed from mocked tests.

## 1. Latest real trace and scope

The supplied latest Reading/B1/Daily Testing trace failed with HTTP 422 `generation_invalid`, three successful provider calls and no persistence. The same Student had substantial retained history. Source extraction produced 9,455 characters and the previous source catalog reached its 120-unit cap.

Attempt 1 returned ten rows: all 18 source-reference occurrences were valid, three candidate references failed displayed membership, seven reached grounding, and none were retained. Attempt 2 returned ten rows: all 18 source references were valid, six failed displayed membership, four reached grounding, and none were retained. Attempt 3 had a malformed shared selector and an attempt-level source error. Across the first two attempts, all eleven grounding candidates failed. Without their private content, neither genuine errors nor false grounding rejections can be established. A zero history-similarity counter on a failed set does not prove the post-validation history stage was reached.

Branch: `development`. HEAD remains `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. Existing dirty work was retained. No paid provider call, history reset, session deletion, CEFR/material change, live database operation, deployment, commit, push or Phase 16F.3 work was performed.

## 2. Why the old passage architecture was fragile

The provider independently selected a displayed subset and each candidate's source evidence. An S ID could be valid in the full window yet absent from the provider's own displayed subset. Strict membership correctly rejected that inconsistency. The shared passage selector was another independent provider-controlled failure point before grounding.

Reading now removes the provider's authority to choose either the passage or a broader source catalog. The server fixes both before the first call. Listening retains its existing legacy path; Writing/Speaking behavior and answer grounding remain unchanged.

## 3. Passage-selection algorithm

`reading_passage.py` selects from the already authorized, privately extracted source window, bounded to 12,000 characters:

1. Generate exact ordered source units and locate their offsets monotonically in that window. Source-side selection scans the complete bounded window, not just the former first 120 provider units.
2. If the whole window is at most 3,000 characters, retain it exactly.
3. Otherwise construct contiguous candidate spans beginning at sentence/newline boundaries. Each span extends to the last complete evidence-unit boundary within 3,000 characters. Normal candidate spans must contain at least 1,500 characters.
4. Prefer paragraph starts when at least two eligible paragraph alternatives exist; otherwise use local sentence/newline starts. No disconnected sentence list is assembled.
5. Select one eligible span with a stable SHA-256 scope. A pathological unpunctuated source without an eligible normal span falls back to its first bounded exact unit; it may be insufficient for generation and still fails closed if five grounded questions cannot be formed.
6. Slice the original source directly: `source[start:end]`. Original order, punctuation, whitespace and gaps are preserved. The server does not rewrite or simplify the source.

The displayed maximum is the explicit `MAX_PASSAGE = 3000`. Local catalog units are at most 800 characters and capped at 120. Source-side scanning can account for up to 12,000 units within the 12,000-character window, but that full catalog is never sent to the provider. Very small/fragmented units can make the local catalog cover only part of a passage; questions must still cite the supplied local units. Five-type coverage is attempted, not guaranteed for every source or randomly selected section.

This preserves source coherence through contiguous local text and preferred boundaries; it is not a semantic guarantee that every PDF section is an ideal B1 passage. PDF line breaks or long fragments can still affect grounding. No semantic joining or broad inference rule was introduced.

## 4. Retry determinism and action integration

The hash scope contains canonical action ID, material ID, `reading`, authoritative CEFR and the selected source-window text. It does not use Python `hash()`, process state, random seeds or mutable Student history. The endpoint now forwards the validated action/material IDs to `generate_exercise` and retains profile-authoritative CEFR.

The same logical action with unchanged source/context produces exactly the same passage across retries and process restarts. Existing durable action recovery still precedes generation; a completed action is recovered rather than regenerated. The selection is not a new database record and does not change transactional persistence.

## 5. Variation across new actions

A new action changes the stable hash and can select another eligible contiguous span when the source has alternatives. Hash collisions and a short source can select the same span; variation is not guaranteed for every pair of actions. Tests verify variation over several actions and selection beyond the old 120-unit prefix. Within the fixed passage, the provider can still vary supported question angles. Existing anti-repeat preferences and bounded valid fallback remain available; history does not invalidate an otherwise grounded exercise.

## 6. Provider response contract

The Reading provider receives only:

- the fixed `authoritative_passage` (at most 3,000 characters);
- its `passage_evidence_units`, containing only local R IDs and their exact text;
- an explicit allowed-ID list, requested blueprint types, difficulty, redundant budget and bounded prior-question history.

It receives no full source window, no 120-ID selectable S catalog, no backend offsets and no action/material identities in this prompt. Initial and top-up responses use the same small shape: a `questions` array. Instruction and passage are server-owned. A complete candidate example using invented neutral content is:

```json
{
  "question_index": 0,
  "question_type": "detail",
  "difficulty": "standard",
  "question": "What did Sam carry?",
  "options": ["A book", "A bag", "A flower", "An umbrella"],
  "correct_index": 0,
  "evidence": {
    "evidence_ids": ["R2"],
    "answer_support": "The cited fact states that Sam carried a book."
  }
}
```

The prompt forbids `passage_source_ids`, replacement passage/script, instruction, S/P references and quote fields. Extra provider passage/selector/instruction fields are ignored and overwritten with server authority. They cannot trigger shared-passage construction or modify the displayed text. JSON-object mode still permits malformed provider output; normal row/envelope validation remains necessary.

Correct options are requested in directly verifiable factual wording, with exact quantities/entities and no extra descriptive claims. Cause/effect cites an explicit relationship; inference must be conservative; main idea concerns this passage. `answer_support` is a concise cited fact, not chain-of-thought or permission to supply a missing answer fact. No extra verifier call was added.

## 7. Candidate evidence resolution

The new field is `evidence.evidence_ids`, an array of one or two unique exact, case-sensitive local R IDs. The server resolves each reference, sorts selected units into source order, and derives the quoted span from the fixed passage. Both internal source and displayed quotations use that exact text, which is also a contiguous slice of the original selected source.

Unknown IDs, missing/malformed arrays, duplicates or conflicting explicit quotations reject only that candidate. Other rows continue normally. Internal IDs are removed from parsed question evidence; no frontend or database schema was introduced.

Strict safe compatibility remains for old quote-only or S/P response fixtures: legacy references resolve against the selected passage only, not the whole PDF window. A legacy source quote outside this passage is rejected even when it appears elsewhere in the source. Quotes absent from the source retain a source-membership error. Compatibility does not grant the provider passage-selection authority.

## 8. Multi-unit policy

Maximum evidence IDs: **two**. Two units must be adjacent in the same fixed catalog and are allowed only for `main_idea`, `cause_effect` or `inference`. Detail/vocabulary use one local unit. Reverse ID order is normalized to source order; non-adjacent/distant selections reject.

The resolved quote is the exact contiguous span including its original intervening whitespace. Grounding still requires the answer relationship within supported propositions. There is no arbitrary union of distributed facts, new causal relation, entity substitution, numeric relaxation or polarity bypass. A valid adjacent-reference fixture passes normal validation; distant, wrong-entity, wrong-number and conflicting-polarity controls fail. Adjacent references do not guarantee a distributed answer will be accepted.

## 9. Top-ups and retained progress

The selection occurs once before the first provider call. Every subsequent attempt uses the exact same passage and catalog, even if the first attempt retains no candidates. Top-ups request only missing types, preserving all hard-valid candidates. Ten alternative slots are distributed over missing types: initially two per B1 type; three missing types receive 4/3/3; two receive 5/5; one receives ten.

The call budget remains three and SDK retries remain zero. Candidate failures do not erase prior valid progress. Complete valid sets with history similarity remain eligible for the existing bounded fallback rather than becoming novelty failures. No extra call is made for passage construction.

## 10. Obsolete Reading failure modes

Reading never calls `resolve_passage` to interpret provider shared selectors. Missing, malformed, unknown, duplicate or oversized provider `passage_source_ids` cannot invalidate the Reading shared passage. Replacement passage text is similarly powerless. Those validation rules remain for the legacy Listening/helper path.

A provider can still invent an unknown R ID; that row correctly rejects with a local evidence error. Thus the removed failure is **valid full-source references inconsistent with a provider-selected subset**, not all possible evidence-reference errors. Grounding, malformed envelopes, incomplete blueprint coverage and persistence failures remain genuine boundaries.

## 11. Diagnostics and private-capture preparation

New per-attempt metadata records:

| Field | Meaning |
|---|---|
| `reading_passage_server_selected` | True for this Reading path |
| `provider_selects_passage` | False for this Reading path |
| `source_unit_count_available` | Complete bounded source-side unit count, not a provider catalog |
| `passage_source_unit_count` / `passage_unit_count` | Local catalog size |
| `passage_character_count` | Exact displayed length; bounded to 3,000 |
| `candidate_evidence_reference_count` | R-reference occurrences observed |
| `candidate_evidence_reference_valid_count` | Occurrences that exist in the local catalog |
| `candidate_evidence_reference_failure_count` | New-path rows rejected during reference resolution |
| `candidate_multi_unit_reference_count` | Known two-reference selections attempted, including later adjacency/type rejection |

The old shared-selector counters remain zero/not applicable in the new Reading path. Legacy-compatible rows can still populate legacy row-reference counters. Normal metadata contains no actual IDs, text, questions, answers, keys or secrets. Source counts have a bounded 12,000 ceiling; other counts remain bounded; character counts now retain their actual value above 1,000.

The opt-in private hook records resolved source/displayed excerpts after reference resolution and before grounding. It retains the existing redaction, local ignored path, exclusive lock, maximum 30 rejected candidates, 256 KiB bound and development/test gating. It does not export complete PDF text or private data to normal logs, HTTP responses or documentation. The server-owned displayed passage is captured for rejected candidates; it is never taken from a proposed provider replacement.

Default deep diagnostics and the current local configuration are both **false**. This turn did not enable a real capture or touch the existing private capture. Tests used invented text and temporary private directories only.

## 12. Real-trace-shaped regression

The old-path fixture reproduces ten rows with three outside-passage references and seven grounding attempts, then ten rows with six outside-passage references and four grounding attempts, then a malformed shared selector. The candidate arrays contain independent objects; no validation result is stubbed.

The new-path counterpart supplies valid local R references while including ignored malformed shared-selector noise. All references resolve and the obsolete shared failure remains false; its deliberately unsupported answers still reject. No semantic success is manufactured.

A separate genuine supported fixture completes all five B1 types in three mocked calls with retained counts **2 → 4 → 5**. A bad adjacent candidate reference is isolated. The passage/catalog are identical across all calls, and the final set passes normal grounding and final validation.

## 13. Grounding intentionally unchanged

`answer_grounding.py` was not modified. The eleven latest real grounding failures remain an evidence gap. Earlier calibrated reference, noun, polarity and adversarial fixtures remain passing. No broad synonyms, lowered thresholds, embeddings, distributed-fact union or AI verifier were added. Exact source/displayed membership and deterministic support checks continue to fail closed. Verbatim passage selection does not simplify a difficult PDF into B1 English or guarantee model question quality.

## 14. Safety invariants and exact changed files

Exactly five objective questions, four distinct options, integer keys 0–3, B1 blueprint, CEFR authority, duplicates, quantity/entity/polarity checks, answer-key isolation, material/Active-profile authorization, private PDF reads, three-call maximum, Migration 006 transactional persistence, immutable evaluation and R-01 through R-13 remain covered by passing suites.

Production files changed in this turn:

- `backend/app/services/reading_passage.py` (new): deterministic contiguous selection and local evidence resolution.
- `backend/app/services/openai_service.py`: fixed Reading prompts/catalog and integration; optional internal action/material context.
- `backend/app/services/evidence_units.py`: configurable bounded unit cap for complete server-side window scanning; existing default remains 120.
- `backend/app/services/exercise_design.py`: optional server-owned Reading selection integration and resolved private-evidence hook.
- `backend/app/routes/ai.py`: forward validated action/material IDs.
- `backend/app/core/generation_diagnostics.py`: bounded server-selection metadata.
- `backend/app/core/deep_generation_diagnostics.py`: gated resolved-excerpt capture.

Tests added/updated:

- `backend/tests/test_reading_server_passage.py` (new, 17 methods).
- `backend/tests/test_reading_contract_fix.py`, `test_reading_mixed_repair.py`, `test_evidence_reference_investigation.py`: adapt Reading expectations to server authority; preserve legacy helper/Listening coverage.
- `backend/tests/test_phase16f1_generation.py`: assert action/material forwarding alongside profile-authoritative CEFR and safe persistence.

Documentation/evidence uses this report and `docs/reading-server-passage-*`. Frontend, SQL, authentication, Storage policies and grounding implementation were not changed.

## 15. Final verification

| Check | Result |
|---|---|
| New server-passage suite | 17 passed |
| Full backend, refreshed after last added tests | 286 passed, zero failures |
| Full frontend | 256 passed across 20 files, zero failures |
| Isolated SQL | 49 passed, zero failures, one skipped |
| TypeScript | PASS |
| Python compilation | PASS |
| Production build | PASS |
| `git diff --check` | PASS |

Tests include separate Python processes with different `PYTHONHASHSEED` values, new-action region variation, exact contiguous membership/length, passage-local prompts, selector/replacement immunity, per-row reference fuzzing, fixed top-ups, adjacent/distant evidence, number/entity/polarity controls, private capture and metadata privacy. Existing Reading/Listening, Writing/Speaking, diagnostics, calibration, mixed repair, authorization, persistence and reliability suites pass.

The SQL skip remains real simultaneous multi-connection contention: PGlite is single-connection. Row-locking/competing finalizations are covered, but multi-process concurrency is not. The production build retains the existing non-blocking large-chunk warning. Backend/compile were refreshed after final tests; unaffected frontend/SQL/TypeScript/build checks were not unnecessarily repeated.

## 16. Instructions for ONE future deep-diagnostic acceptance

Do not perform this procedure automatically. One controlled **HTTP generation request** may use up to three paid provider calls under the unchanged budget.

1. Keep the same test Student, Daily Testing material, B1 authority and existing history. Do not reset or delete anything. Use the intended Start Practice action once, preserving its action ID for any later explicitly authorized investigation. Do not press Retry automatically.
2. Stop the current backend with Ctrl+C. In its PowerShell terminal, from the repository's `backend` directory, set temporary process environment variables and start the backend:

   ```powershell
   $env:APP_ENV = "development"
   $env:GENERATION_DIAGNOSTICS = "true"
   $env:GENERATION_DEEP_DIAGNOSTICS = "true"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

   Use a development backend only. These are temporary shell variables; do not edit `.env` or enable deep capture in production. Keep other exercise requests stopped while this request runs. If a stale capture lock exists, investigate it locally before the request rather than deleting an active lock.
3. Submit exactly one Reading Start Practice request. Allow its bounded attempts to finish. Do not submit another skill or repeat the request. Retain only the HTTP status/error code and `X-ULex-Request-ID` for sharing.
4. Immediately after the response, stop this backend with Ctrl+C. Then disable deep capture and restart normal development:

   ```powershell
   $env:GENERATION_DEEP_DIAGNOSTICS = "false"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

   Changing a parent shell variable alone does not update an already running backend; the restart is required. Normal metadata can remain enabled locally. Do not leave the deep-enabled process running.
5. Normal metadata is in `backend/.diagnostics/generation.jsonl`. The private capture, if written, is `backend/.diagnostics/private/<request-id>.json`; it remains local and ignored. Inspect it locally only. Never paste/upload its text, quotations, questions, options, answer keys, identities or secrets. Do not share credentials or recovery links.
6. Check server-selection true, provider-selection false, bounded passage/catalog, no shared-selector failure, row-level reference counts, actual grounding rejections and persistence outcome. The private resolved excerpts can adjudicate any residual grounding failures from this same request. An empty rejected-candidate capture can be legitimate when all candidates validate. Lock conflicts, truncation or missing capture must be reported rather than triggering another paid request automatically.

The next request is justified for these two goals: confirm removal of provider-selected passage inconsistency and obtain private local evidence for residual grounding. This turn did not execute it. Stop here; no Phase 16F.3 work is authorized.
