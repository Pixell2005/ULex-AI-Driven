# ULex Reading passage variety/history

**READING PASSAGE VARIETY COMPLETE — READY FOR CONTROLLED REAL TEST**

## Scope and baseline

Branch: `development`. HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. Earlier uncommitted work is retained. This task adds backend-only passage history reads, deterministic lexical ranking and bounded action-choice snapshots. No migration, database write protocol change, frontend change, provider call, deployment, commit or push. Evaluation/result feedback is untouched.

## 1. Root cause

The previous Reading selection was suitability-aware but history-blind. It used deterministic action hashing among high-scoring windows, including overlapping suffixes from the same content run. A new action could therefore select identical or essentially identical content. Existing question history affected question wording, not passage selection.

The local Daily Testing PDF also has one dominant dialogue region. Other candidate regions have substantially lower structural scores. Novelty cannot justify moving into weak or instructional content.

## 2. Existing persisted history is sufficient

Migration 006 writes the same server-owned passage into `exercise_questions.reading_passage` for all five objective question rows. For Reading, the action ledger's `safe_response.passage` also holds the durable selected passage. The existing recovery RPC returns that response before PDF extraction or generation. These writes and RPCs are unchanged.

The new loader reuses the question-index-0 passage for each of the latest **eight completed Reading sessions** for the verified owner and material:

- `practice_sessions`: owner + material + Reading, `score IS NOT NULL`, ordered by `created_at DESC, id DESC`, limit 8.
- `exercise_questions`: only those session IDs, Reading, question index 0, non-null passage, limit 8; read only `session_id,reading_passage`.
- Reassemble passages in the session ordering, rather than trusting the question query ordering. Zero is a completed score. Missing older passage data is skipped.

Exact repetition uses persisted text; near repetition uses its lexical shingles. Recent-use order uses generation/session `created_at` with a deterministic ID tie-break, not a separate completion timestamp. Absolute source offsets were not persisted; they are unnecessary for this bounded lexical comparison. New selections retain source offsets internally for diagnostics/replay. Legacy history text is capped at 12,000 characters; current server-owned passages are capped at 3,000.

Incomplete practices and failed generations do not enter passage history. No history is reset or deleted. The existing question-history and recent-score queries are unchanged and remain separate from passage history.

## 3. Exact versus near-duplicate policy

Exact fingerprint: SHA-256 of whitespace-collapsed text. This ignores repeated spacing and line wrapping, retaining wording, punctuation and casing. No stemming or semantic normalization is used for exact matching.

Lexical comparison: bounded sets of five consecutive word tokens, case-folded for overlap comparison. Use the maximum of shingle Jaccard overlap and the fraction of the **candidate's** shingles already present in the older passage. Direction is deliberate: cropping an already-read passage is not fresh, while extending an older excerpt with substantial additional content can provide useful new detail.

| Match | Policy |
| --- | --- |
| Exact normalized fingerprint | Strongest penalty |
| Lexical overlap >= 0.85 | High-overlap reuse; prefer a less repetitive eligible candidate |
| Overlap >= 0.35 and < 0.85 | Moderate overlap; explicitly allowed |
| Overlap < 0.35 | Fresh |

No embedding, model, topic classifier, semantic similarity or provider request is introduced. The same topic, characters, grammar or meaning remains allowed when actual wording/content is sufficiently different. A test explicitly permits expansion with substantial new text while penalizing the reverse cropped excerpt.

## 4. Ranking and suitability priority

After the existing route's material authorization, Active profile/CEFR checks, durable recovery and private PDF extraction:

1. Enumerate the existing bounded source regions over at most 50,000 source characters.
2. Call the **unchanged** suitability scorer and instructional exclusion logic. Each region has at most 256 scored windows. Require an exact source span of at most 3,000 characters.
3. Keep windows within two score points of the best source-wide suitability score. A substantially weaker but fresh window never wins.
4. Prefer existing `STRONG` structural blueprint support within that quality band. The CEFR question blueprint and semantic validation remain unchanged.
5. Deduplicate identical absolute spans across overlapping regions; rank the remaining candidates by lexical novelty tier and a bounded recency penalty. More recent matches receive stronger weight.
6. Within comparable novelty penalties, prefer substantive length (within 95% of the longest winning-band candidate), then use a stable owner/material/level/action SHA-256 tie-break.

The scorer, section exclusions, old default passage selector and evidence resolver remain byte-for-byte unchanged. The new orchestrator selects the region and passage together; the generator receives that backend-selected `ReadingPassage` and does not reselect it. All five questions and any top-up still use that one passage/catalog.

## 5. Fallback

History is a preference, never a generation blocker. If no fresher window survives the quality/blueprint gate, reuse remains valid:

fresh suitable → moderate-overlap suitable → high-overlap/exact suitable reuse.

If every source window is unsuitable, the existing `READING_PASSAGE_NOT_SUITABLE` failure remains. Instructional content cannot win through novelty. A source-content change for an existing cached action fails safely instead of silently rotating its passage.

`ONLY_SUITABLE_CONTENT_REUSED` means the **eligible quality/blueprint band** contains no fresh or moderate-overlap alternative; it does not claim the PDF literally contains only one scored window.

## 6. Same-action safety and accepted limitation

Committed action recovery remains durable through RPC 006 and bypasses history, PDF extraction and provider work. The existing atomic persistence, ownership checks and safe-response recovery are unchanged.

Before commit, the first selected passage is retained in a **128-entry, process-local LRU snapshot**, scoped by verified owner/material/level/action. A retry with the same context and unchanged source uses that choice even if completed history changes. Concurrent calls in one process use the first stored choice. Network reads and scoring occur outside the short snapshot lock.

**User-approved limitation:** restart, another worker or LRU eviction can recompute an action that has not committed. The snapshot does not claim durable cross-worker retry stability. A committed action still recovers identically across these events. No new database snapshot/migration was introduced because the user explicitly accepted this process-local boundary.

Snapshots are not completed history and never become novelty penalties for another action. They contain source/selection only, with no answer key. New actions query current completed passage history. Existing provider limits remain: at most two generation pools plus one semantic-verifier call, SDK retries disabled. No fourth call or passage-selection call was added.

## 7. Safe diagnostics

A separate allow-listed `passage_variety` record emits only:

- `recent_passage_count` (0–8)
- `passage_variety_checked`
- `exact_recent_match_count`
- `near_duplicate_candidate_count`
- `selected_passage_reused`
- `selected_passage_novelty_bucket`: `FRESH`, `MODERATE_OVERLAP`, `HIGH_OVERLAP_REUSE`
- `selection_reason`: `FRESH_SUITABLE_CONTENT`, `BEST_AVAILABLE_SIMILAR_CONTENT`, `ONLY_SUITABLE_CONTENT_REUSED`

Match counts describe candidates in the eligible quality/blueprint band, not every raw window. A high-overlap candidate is classified as reuse even if its fingerprint differs. Missing legacy passage data reduces `recent_passage_count`. Existing aggregate suitability diagnostics remain. No passage wording, question/option text, fingerprints, source contents or credentials are added to normal diagnostics. Tests reject arbitrary text fields/enums and ensure metadata failures remain harmless.

## 8. Offline Daily Testing replay

Used the existing local five-page PDF only: 9,455 extracted characters, 180 candidate windows, 116 suitable windows. No OpenAI, live Supabase access or private text export.

| Scenario | Actual result |
| --- | --- |
| A: first action under new selection | Exact dialogue span [6046,7112), 1,066 characters / 30 units; HIGH suitability, STRONG structural support, no instruction density |
| B: new action with A in invented completed history | Span [6003,7112), 1,109 characters / 31 units. Exact fingerprint differs, but overlap is HIGH: **reported as reuse**, not meaningful fresh content |
| C: same topic/characters with different wording | Two invented, equally suitable passages are allowed; the new action selects the alternative |
| D: shifted/cropped A | Classified `HIGH_OVERLAP_REUSE`; fresh/moderate eligible windows outrank it |
| E: only A supplied as suitable source | Reuse succeeds without choosing instructional content |
| F: same action after history changes | Same cached passage object/text; no second passage-history read |

Additional replay against the previously accepted offline selector's **765-character** passage: a new action chooses span [6046,7112), **1,066 characters**, classified `MODERATE_OVERLAP` / `BEST_AVAILABLE_SIMILAR_CONTENT`. This supplies additional source content without requiring a new topic. The aggregate replay artifact also records the fraction of new candidate shingles.

The two Daily Testing results are intentionally distinguished. A 765-character older excerpt can have a meaningful larger alternative; a history passage already covering nearly the full dominant dialogue may exhaust similarly suitable alternatives. The implementation preserves suitability rather than claiming every new exercise must have a fresh passage. Structural support is a proxy; no new real-provider question set or semantic accuracy claim is made here.

## 9. Regression results

| Check | Final result |
| --- | --- |
| New passage-variety tests | 24 PASS, including three route integration tests |
| Full backend | **393 PASS**, 0 failures |
| Frontend | **268 PASS**, 21 files, 0 failures |
| Isolated SQL/PGlite, existing 001–007 plus history checks | **52 PASS**, 0 failures, **1 SKIPPED** |
| Existing offline reliability audit observations | **91 PASS**, 0 failures |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| `git diff --check` | PASS |

The full backend includes suitability, server passage, Reading generation/provider, semantic verifier/reason/reference contracts, diagnostics, action/idempotency, security and reliability regressions. Tests exercise two generation pools plus one verifier with the same selected passage and enforce the three-call budget. Route tests cover failed-provider retry with changed history, new-action freshness, durable recovery, history-read failure, and authorization before history access. SQL checks prove score-zero inclusion, eight-session ordering/scope, one representative despite five stored question rows, and no failed-transaction history.

The existing R-01–R-13 regression coverage remains green: identity-bound result state, finite-source fallback, immutable completion, atomic persistence/recovery, source coverage, provider/grounding contracts, TTS validation, transcript handling, material-delete reconciliation, review shape, transport deadlines and safe errors. This is offline regression evidence, not a new live acceptance audit.

The SQL skip is true simultaneous multi-connection PostgreSQL lock contention: PGlite has one connection. Existing row-lock/competing-finalization checks and the new process-local concurrent snapshot test pass. Real provider/live mutation checks were **not run**, as requested. The build retains the existing >500 kB bundle warning, which is outside this task.

## 10. Preservation and files

Baseline hash verification preserves 17 protected files, including suitability/section logic, passage resolver/default selector, semantic verifier, reason/reference contracts, question history/blueprint, atomic persistence service, all migrations and adaptive Reading UI. All other existing OpenAI-service functions are unchanged; only the generation entry accepts the already-selected backend passage. No public request/response or frontend contract changed.

Production files:

- **New:** `backend/app/services/reading_variety.py`
- `backend/app/routes/ai.py` — integrate authorized private selection before generation.
- `backend/app/services/openai_service.py` — accept the server-selected passage; preserve the existing fallback for direct internal callers.
- `backend/app/core/generation_diagnostics.py` — safe aggregate variety metadata.

Tests:

- **New:** `backend/tests/test_reading_passage_variety.py`
- `backend/tests/test_critical_reliability.py`
- `backend/tests/test_generation_diagnostics.py`
- `backend/tests/test_phase16e2a_security.py`
- `backend/tests/test_phase16f1_generation.py`
- `backend/tests/test_reliability_audit.py`
- `backend/tests/test_reading_reference_cardinality.py`
- `backend/tests/test_reading_verifier_observability.py`

Existing route fixtures now mock the new history read and isolate snapshots. Historical AST-preservation checks exclude only the intentionally changed generation entry; the new preservation test checks all remaining functions and protected files.

Report/evidence files are named `docs/reading-passage-variety-*`: baseline, checks, preservation script, local replay script/JSON/log, backend runner/log/redirected audit evidence, frontend redirection/log/evidence, isolated SQL runner/log/evidence/catalog, TypeScript/compile/build/diff logs, plus this report. Previous evidence files are preserved.

## 11. ONE controlled real test — not executed

1. Restart the local backend with the current code in development. Enable normal aggregate generation diagnostics locally; leave private deep capture off unless separately authorized. Keep the existing Student history intact.
2. Use a test Student with an already **completed** Reading practice for Daily Testing. A generated-but-unfinished practice intentionally does not count. Confirm the same material is being used.
3. After explicitly authorizing paid acceptance, press Start Practice **once** for a genuinely new Reading action. One logical request may make up to three provider calls. Do not Retry, refresh into another action, regenerate or test another skill.
4. Check the aggregate `recent_passage_count`, novelty bucket, reuse flag and selection reason. Expect FRESH/MODERATE when an eligible alternative exists. HIGH reuse is acceptable only with the documented quality-band fallback; an offset shift alone is not proof of fresh content.
5. Verify the displayed passage is an unchanged source slice, one passage serves all five questions, B1 types/four options remain intact, generation completes, and the action has one durable session with browser-hidden keys. Normal public response text must contain no answer key.
6. If the request fails, preserve only safe request/stage/category/count evidence and stop; do not Retry. A same-action recovery test is separate from this one authorized request.
7. Do not submit/evaluate, modify result feedback, delete history, commit, push or deploy as part of this controlled generation check. Disable temporary diagnostics afterward and report aggregate outcomes only.

## 12. Decision

**READING PASSAGE VARIETY COMPLETE — READY FOR CONTROLLED REAL TEST**

No migration is needed. The accepted pre-commit snapshot boundary and finite-material reuse are explicit limitations. Real-provider acceptance remains unperformed. Evaluation/result feedback work has not begun.
