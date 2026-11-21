# Speaking material variety and required-context completeness

## 1. Working baseline

Branch `backup/reading-phase16f-stable`, HEAD `258e73b` (recover Speaking task context safely). This task began with the prior uncommitted anchor-compaction work: three production changes, associated tests and untracked evidence. Those changes were inspected and revised in place. The shared exact builder, privacy projection, diagnostics, promotion, canonical persistence and prior history/variety work were retained. Anchor-dropping search was removed because it conflicts with required evidence completeness. No commit, push, deployment or reset was performed.

## 2–3. Real acceptance and defect

The user confirms real generation, visible Speaking Context, recording, replay, accurate transcription and transcript persistence succeeded. Real evaluation still fails separately with 502. These are user-reported acceptance results; this task did not repeat them or inspect private audio/transcripts/provider bodies.

The accepted task requested morning, study, evening and weekday-versus-weekend facts, but its visible context stopped before the weekend information. The Teacher PDF contains that information. This is a confirmed Student-view completeness defect even though the model verifier accepted the task.

The prior compaction design can knowingly remove provider-selected anchors before semantic verification. Its structural tests proved that reduction, while semantic sufficiency depended entirely on a mocked/real verifier verdict. The real candidate's raw IDs and source text were not inspected here, so exact historical subset attribution cannot be independently reconstructed. The design risk is proven by code and synthetic tests; the real missing-fact defect is user-confirmed. The correction prevents that server-side reduction regardless of the unknown real IDs.

## 4–5. Source-selection audit

Previously the Speaking route used generic `select_source`: a 12,000-character overlapping window chosen by an owner/material/skill hash plus action UUID modulo window count. For a material below that size, the whole material is the sole window.

`speaking_source.usable_source` then split lines into eligible blocks, applied a 4000-character block cap and 12-word minimum, and chose `max(candidates,key=len)`. Thus **longest block wins; equal-length ties choose first occurrence**. It subsequently checked English markers. Generation cataloged only that selected block.

Recent owned/material/skill-scoped history affected preferred task modes and post-verification task ranking, not block selection. A long narrative was therefore structurally favored on every action in the same small PDF. There was no literal character-name preference. The reported 31 eligible blocks did not mean the generator considered 31 source alternatives: it received only one winning block. The real selected narrative is consistent with this deterministic length preference; no private PDF text was read to reconstruct exact competing lengths.

## 6. Material-wide strategy

Speaking now receives the authorized extracted PDF directly; its own bounded selector considers multiple communicative regions. Reading, Listening and Writing keep their existing selectors.

The selector scans at most 48,000 characters and retains at most 64 candidates, each at most 4000 characters. Natural blank-line/heading/artifact boundaries separate regions; PDF line wraps and source wording are preserved. General heading features and content features classify candidates:

| Internal class | Base priority |
|---|---:|
| SPEAKING_PRACTICE | 100 |
| DIALOGUE | 95 |
| NARRATIVE | 90 |
| GRAMMAR_COMMUNICATIVE | 85 |
| VOCABULARY_COMMUNICATIVE | 85 |
| OTHER_USABLE | 80 |

Productive task verbs identify practice even without a specific heading. Labelled conversation is validated through the existing exact catalog. Multiple natural sentences support narrative classification. Grammar/vocabulary regions require communicative examples, not raw rules/definitions. No real PDF name, character, location, page or exact wording is hard-coded.

Headings, page/copyright/URL/reference/teacher/model-answer artifacts and grammar-rule recall lines do not become evidence. English markers, the foreign-content guard, minimum readable-word count and exact catalog eligibility apply before ranking. Incomplete trailing fragments are excluded at complete-sentence boundaries. Complete introductory sentences are **retained even if the catalog does not assign them an anchor**, so later pronouns/people are not deprived of their introducers. Revalidation after boundary selection prevents unusable fragments from entering generation.

The legacy `usable_source` function remains unchanged for historical/internal compatibility; current Speaking generation uses `select_speaking_source`.

## 7. Bounded source-history preference

The existing history loader remains unchanged: up to eight sessions, up to 40 question texts and eight scores, scoped to verified owner/material/skill. No extra DB query, persisted source ID, migration, model call or unbounded cache was added.

Within the safe candidate pool, only candidates within 15 priority points of the best are considered. Each receives a bounded lexical history-use estimate from at most 40 question texts clipped to 1000 characters. General task/stop words are ignored; distinctive content/name overlap and sufficient token overlap identify likely reuse. Selection minimizes history hits, then prefers higher base priority, then earliest source position. This is a deterministic preference, not a semantic identity claim or novelty requirement.

Synthetic histories move selection from practice to dialogue to narrative rather than pinning every action to the longest narrative. Repeated named-narrative history favors another valid communicative region. A single safe source remains usable regardless of repetition. Quality eligibility precedes variety; arbitrary artifacts or unrelated low-quality content are not chosen to force novelty.

## 8–9. Required anchors and corrected compaction

Every provider-selected grounded anchor is now required evidence. List/type/count/known/unique/primary/order checks remain; non-adjacent ordered anchors remain valid. The server builds exactly the first-to-last required span with existing antecedent expansion, safety checks and the unchanged 1200-character bound.

It **does not discard selected anchors**, truncate sentences, remove middle text, summarize source or raise the limit. If that full required span is oversized, the candidate fails structurally with CONTEXT_TOO_LONG. There is no subset search.

After construction the server locally verifies every required anchor's integer offsets lie within the final public span and its quote exactly matches the authorized source slice. False coverage is CONTEXT_CONSTRUCTION_FAILED. This proves selected evidence preservation, not semantic completeness of a question that omitted a necessary anchor.

Prior compaction flags remain as backward-compatible safe telemetry but are always false in this flow. Valid ranges record provider/canonical counts equal and zero dropped anchors. The pure builder, final safety checks, canonical v2 snapshot, source-only verifier projection and safe diagnostics from the uncommitted work remain.

## 10. Failure-informed alternative

`_reject` attaches only its fixed local category to the ValueError. Generation reads that fixed category rather than private error text or diagnostic state. If attempt 1 fails CONTEXT_TOO_LONG, the existing second generation gets the allowlisted hint NARROW_SOURCE_REQUIREMENT and a fixed request for a narrower sufficient task/range. No question, raw IDs, source excerpt or exception message is inserted into the hint.

Attempt 2 is independently generated and fully validated against the same selected source/catalog. It may choose a narrower required range or an independently answerable self task. Two generation attempts and at most one semantic verifier each remain the maximum; SDK retries stay zero. No third attempt, repair model or semantic search is introduced. Disabled/broken diagnostics do not control hints or acceptance.

## 11–12. Sufficiency and task breadth

The existing ten-check strict verifier is retained. Its task instructions now explicitly inspect **every source-specific clause and follow-up** in public prompt/instruction. Every required fact and both comparison sides must be supported by `student_view.speaking_context`; `context` remains an identical compatibility alias.

The weekday-versus-weekend counterexample explicitly requires visible_context_sufficient=false/UNANSWERABLE if weekend information is absent. Hidden outline/window/quote, discarded evidence, provider knowledge or an unseen continuation cannot fill the gap. Grounded verifier input still contains only canonical visible source information, not the private answer outline/window.

B1 guidance limits breadth to one main communicative question with at most one closely related follow-up. A distant-fact checklist fails speaking_suitable. This is enforced through provider instructions and the existing verifier, not brittle punctuation counting. Semantic meaning remains model-judged; a real false-positive possibility is not claimed eliminated by offline mocks.

## 13. Provider contract and product behavior

The exact seven fields, task-mode/form enums, required-context modes, server CEFR and 1200 limit remain. Instructions now treat all chosen anchors as required, forbid dropping to fit and encourage a focused objective. Teacher Speaking-practice prompts indicate activity intent; the provider should adapt rather than copy every task. Grammar/vocabulary guide natural communication and must not become rule recall or mandatory keyword scoring.

The PDF remains the topic boundary. Independent personal description/reflection/opinion/scenario tasks retain SELF_CONTAINED and no Context card. Hidden dependency promotion remains unchanged for otherwise valid self candidates. Specific dialogue/narrative facts still require sufficient intentional public context. Task-mode ranking/history limits and grading/transcript authority remain unchanged.

## 14. Diagnostics and privacy

Added safe source-selection class, bounded candidate count (≤64) and history count (≤40), fixed alternative_hint=NARROW_SOURCE_REQUIREMENT, and boolean required_anchor_coverage_valid. Intermediate catalog eligibility scans suppress observation so rejected source candidates do not contaminate the selected candidate's trace.

No source text, names, title, raw IDs, offsets, private expected response, ranking score/token sets, provider body or verifier reasons/checks enter the public response. Source classes and history estimates remain internal. Sentinel/disabled/broken-sink tests preserve privacy and behavior. Public content stays prompt, instruction, intentional context and existing safe exercise metadata.

## 15. Production files

Changed six production files relative to `258e73b`, including revised uncommitted work:

1. `backend/app/services/speaking_source.py`: bounded exact material-wide candidates and history preference; observation-free catalog eligibility scans.
2. `backend/app/services/speaking_generation.py`: selector integration, focused required-evidence contract, safe second-attempt hint and Student-view alias.
3. `backend/app/services/speaking_task.py`: removed anchor-dropping search, retained exact builder/promotion, added all-required-anchor provenance coverage and fixed error category attribute.
4. `backend/app/services/speaking_semantics.py`: task-only per-clause visibility/breadth instructions; verdict checks/schema and feedback/evaluation behavior unchanged.
5. `backend/app/core/generation_diagnostics.py`: fixed safe selection/hint/coverage metadata.
6. `backend/app/routes/ai.py`: Speaking-specific full-extracted-material handoff. This additional route change is necessary because the generic window would hide other material regions; authorization/profile checks remain before extraction/generation.

No frontend production, media/STT, evaluation, Auth core, Reading/Listening/Writing selector, SQL or migration changes.

## 16. Tests and preservation

Added `test_speaking_material_variety.py`: 17 invented-material tests covering four communicative source kinds, history rotation/repetition, single-source fallback, finite bounds, CRLF/exact spans, content after the former window, artifacts/foreign language/raw recall exclusions, missing-weekend rejection, complete comparison acceptance, broad-to-narrow second-attempt persistence, self/no-card, dialogue context, semantic breadth rejection, defensive required-anchor offset validation and privacy.

Revised the prior uncommitted anchor-compaction tests to eight corrected required-anchor tests. Obsolete subset-ranking acceptance tests were removed with the obsolete algorithm; independent budget, privacy, structural-negative, canonical persistence/recovery/grading and semantic-insufficiency checks remain. Existing recovery/diagnostics tests now assert oversized full required spans reject; artifact and malformed-catalog guard tests explicitly isolate the context builder because new source eligibility excludes those regions earlier.

The explicit current-phase preservation allowlist contains these six production files. All other tracked backend/app, frontend/src and supabase paths are frozen against `258e73b`; historical baseline handling remains explicit. No arbitrary file skip was introduced.

## 17. Regression results

| Check | Final result |
|---|---|
| Targeted selection/required-context/recovery/diagnostics/visible-context run | PASS — 82 tests before the final complete-introducer refinement |
| Complete focused Speaking, final code | PASS — 323 tests |
| Full backend, final code | PASS — 915 tests |
| Full frontend | PASS — 397 tests, 30 files |
| TypeScript | PASS |
| Python compile | PASS |
| Vite production build | PASS — existing non-blocking chunk-size warning |
| git diff --check | PASS |

Initial tests exposed two fixture assumptions that artifacts would survive source selection, then a complete-introducer loss and defensive boundary fixtures bypassed by the new selector. The introducer handling was fixed; guard tests were isolated without weakening assertions. Final backend/focused suites have zero failures/errors. The initial full-backend log is retained. Test totals differ from the previous 910 because obsolete dropping/ranking tests were replaced and 17 new tests added.

All provider/database boundaries are mocked/synthetic. The backend runner isolates documented Listening delivery defaults within its test process; no `.env` or live configuration changes. Output/evidence files use the `speaking-material-variety-` prefix.

## 18. Migration and operations

No SQL or migration is needed; the existing private action snapshot and v2 context/prompt representation remain. Migrations 001–009 are untouched. No real generation, STT, recording, evaluation request, live Supabase mutation, commit, push or deployment occurred. In particular, the real evaluation 502 was neither diagnosed nor retried.

## 19. Remaining limitations

Source classification/history matching is deterministic lexical/structural inference, not semantic identity detection. It is bounded to the scanned prefix and candidate cap; very large materials may contain unconsidered later regions. Short, malformed or noncommunicative material can legitimately have no usable source. Selected material may not support a desired distant comparison within 1200; the proper result is rejection/narrow alternative.

All selected anchors being visible cannot prove that the provider selected every fact implied by the question. The strengthened model verifier and human controlled acceptance remain necessary. No real-provider accuracy claim is made. Before persistence, changing material/history can re-rank a retry; after persistence, existing action recovery returns the exact saved snapshot without reselection. No new durable selection metadata was introduced.

The user's successful media/transcription results are preserved but were not retested live. Evaluation 502 remains the separate next investigation after generation/context acceptance stabilizes.

## 20–21. Readiness and manual test

All final checks pass. One fresh controlled manual Speaking generation is authorized by the requested readiness criterion. This task executed no real generation, STT or evaluation request, no live Supabase mutation, and no migration, commit, push or deployment. Human Student-view completeness acceptance remains mandatory for that one generation step.

Once ready:

1. Ensure the local backend loaded these changes and metadata-only generation diagnostics are enabled. Keep the existing authorized test Student/server CEFR; select the same Teacher material.
2. Start **one fresh Speaking generation action**, clicking Generate once. The existing bounded second attempt may run if required.
3. Check material-derived variety. A personal task should be independently answerable with no Context card. A specific narrative/dialogue task should have every requested source-specific clause/comparison supported in visible context.
4. If the question mentions weekdays and weekends, locate both facts in the visible context. Treat a missing side as failed acceptance even if the model accepted it.
5. Inspect only safe diagnostics: selected source class/count, required coverage flag, no dropped anchors/compaction, any CONTEXT_TOO_LONG → NARROW_SOURCE_REQUIREMENT transition, at most two generations/one verifier per valid candidate, and normal persistence if accepted. Refresh/recovery should reproduce the same context without another generation.
6. Stop after this one generation check. Do not Retry, record/STT, Retry Evaluation or initiate another generation as part of this step. Retain only safe request ID/status/fixed metadata; do not paste credentials, provider/source text or private bodies. Report the actual human completeness result before the separate evaluation-502 task.

SPEAKING MATERIAL VARIETY AND CONTEXT COMPLETE — ONE CONTROLLED GENERATION AUTHORIZED
