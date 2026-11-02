# Speaking bounded anchor compaction

## 1. Baseline

Branch `backup/reading-phase16f-stable`; checkpoint `258e73b` (recover Speaking task context safely). Tracked working tree was clean at entry. Historical untracked evidence was retained. No commit, push or deployment.

## 2–3. Confirmed real failure

The metadata-only local record for `8680bca2-7c53-405b-975f-2a60f846d5e1` confirms both reported attempts. Both OPINION/CONTEXT_GROUNDED candidates selected four exact known, unique, primary-including ordered anchors with gaps. Both passed envelope/JSON/evidence preparation and entered task preparation. Neither was auto-promoted. Attempt 1 had no antecedent expansion; attempt 2 had expansion. Both final context buckets were OVER_LIMIT and rejected with CONTEXT_TOO_LONG at CONTEXT_BUILD before semantic verification.

Two generation calls, zero verifier calls and no persistence are confirmed. Observed HTTP 422 generation_invalid is the supplied response. The source of failure is the oversized exact first-to-last context, including applicable expansion, rather than anchor adjacency. No private candidate, source, expected-answer or provider body was read. Safe metadata is retained in `speaking-visible-compaction-safe-metadata.json`.

## 4. The 1200 limit remains

`MAX_CONTEXT=1200` is unchanged, as is version-2 snapshot validation's use of that bound. Speaking context remains a concise oral stimulus. Recovery selects a smaller exact source range; it never raises the limit, summarizes material or cuts text mid-span.

## 5. Compaction algorithm

1. Validate the original anchor list exactly as before: list, 1–4 exact known IDs, unique, primary included and strictly increasing catalog/source order. Invalid order is rejected, not sorted. Gaps remain allowed.
2. Build and validate the full source range first using the shared pure builder, including existing antecedent expansion.
3. If it is safe and bounded, return it unchanged without search.
4. Only if the full range's sole failure is excess length, and it has more than one selected anchor, enumerate every consecutive slice of the **provider-selected list** that contains primary.
5. Build each eligible slice with that same exact builder. The already-tested full range is reused as a known failure; it is not rebuilt. Discard unsafe/oversized candidates without emitting an intermediate rejection.
6. Choose the best valid result using the ranking below. If none is valid, retain CONTEXT_TOO_LONG. No verifier call occurs for an unrecoverable structural failure.

The maximum four-anchor input has at most six primary-containing slices, including the full range. There are at most six builds. Search uses no provider, random choice, new source anchor or semantic inference.

## 6. Exact deterministic ranking

For each structurally valid candidate the key is:

`(-retained_anchor_count, final_context_length, radius_around_primary, final_source_start)`

Radius is `max(primary_start - context_start, context_end - primary_end)` in source characters, **after antecedent expansion**. Thus the order is most anchors, shortest final context, smallest maximum extent around the primary, then earliest actual source start. Exact key ties retain deterministic enumeration order: left endpoint ascending, then right endpoint ascending. No raw offsets are logged.

The attachment's numeric example lists two valid three-anchor contexts, 1100 and 1050 characters, but initially names the longer one. The implementation follows its explicit numbered rule and subsequent shortest-context clarification: the 1050-character three-anchor option wins when both fit. Tests separately prove three anchors beat a shorter two-anchor option, shortest wins among equal counts, and radius/earliest-start resolve length ties.

## 7–8. Primary and exact source guarantees

Every eligible slice contains the original primary anchor. Slices do not skip an anchor inside the selected-list subsequence or introduce an unselected anchor. The returned text is one exact source substring from the retained first anchor to last anchor, plus existing preceding complete sentences where needed. All intervening characters remain; no disconnected quote concatenation, middle-line removal, fuzzy ID resolution, paraphrase or silent truncation is used.

Antecedent and intervening text can naturally include other source units. This does not add those units as selected anchors. Dropping an anchor does not necessarily remove every fact from its unit if that text remains visible through the contiguous span or antecedent expansion.

Question, instruction, mode, authoritative primary evidence, CEFR and prepared private expected-response value remain unchanged. The provider input dictionary is not mutated.

## 9. Semantic responsibility

Compaction is structural recovery, not proof that the task is answerable. After bounded context and v2 validation, the unchanged strict verifier still requires all ten checks, including visible_context_sufficient. If a required distant fact was omitted, the verifier must reject normally. Tests exercise that rejection, every other mandatory check and no persistence when both alternatives fail.

For grounded tasks, the verifier projection now uses the **canonical visible context** instead of the private source window. The private expected-response outline and private offsets are withheld. The primary quote remains because it is validated as contained in the visible context. Prompt/instruction, mode and CEFR remain. No dropped source-window facts are forwarded privately to supply missing Student information. Snapshot persistence retains its original private values; only verifier input projection changes.

The verifier implementation, strict verdict schema/checks and call budget are unchanged. Mocked semantic verdicts prove control flow and enforcement, not real-model accuracy.

## 10–11. Canonical persistence and evaluation

The existing version-2 snapshot saves the exact selected bounded public context with the original mode and canonical context form. No raw anchor IDs or compaction flags are added to the snapshot/public response. Private expected-response data remains private and unmodified by compaction.

Mocked HTTP tests decode the persisted instruction, recover the same action with zero generation/verifier calls and compare the public response. Saved review and owner-bound grading load the same saved context; they do not rerun selection. Existing v2 grading supplies prompt/instruction/public context, server CEFR and the authoritative transcript path, and does not grade against invisible discarded facts. Evaluation and STT production code are unchanged. The real evaluation 502 remains outside this task.

## 12. Diagnostics and safety

Added strictly normalized metadata:

- context_compaction_attempted / context_compaction_succeeded: booleans.
- provider_anchor_count / canonical_anchor_count: bounded 1–4 integers when available.
- anchors_dropped_count: bounded 0–3 integer when available.
- full_context_length_bucket: WITHIN_LIMIT / OVER_LIMIT.
- canonical_context_length_bucket: WITHIN_LIMIT / OVER_LIMIT / NONE; NONE when no safe canonical result exists.
- Fixed task substage CONTEXT_COMPACTION.

Existing ID facts describe original validated anchors. Separate canonical counts describe the chosen subset. Context length/expansion/artifact facts describe the chosen visible result after successful search; the full length bucket retains the original oversized result. No raw IDs, text, names, offsets or exception bodies are recorded. Missing counts on structural failure are not represented as a valid zero-anchor context.

Pure builder failures carry only a fixed internal category and safe facts. Search does not set rejection_category or increment candidate rejection counts. A successful compacted candidate therefore reaches TASK_VALID/verifier without a misleading CONTEXT_TOO_LONG rejection. If search fails, that category remains the final structural reason.

The full range's artifact and ending checks run even when it is long. This prevents a length failure from masking a second safety failure and allowing compaction around unsafe full material. Artifact/invalid-boundary failures never trigger search. This strengthens failure classification relative to the former length-first short circuit; it does not weaken a gate. Subsets are validated identically, including newly introduced antecedent text.

Disabled diagnostics, normalization failure and throwing sink/emitter tests preserve candidate results, exact mock provider requests, HTTP responses and RPC counts. Private sentinels in text, IDs, outline, context and exception facts do not appear in safe traces.

## 13–14. Provider instructions and budgets

The provider still returns the same seven-field contract. Instructions encourage the smallest sufficient range, usually fewer anchors and avoidance of unnecessary widely separated anchors. They explicitly explain deterministic compaction while preserving primary evidence, and retain the 1200-character final bound including antecedents. The provider must not author public context or invent missing facts.

At most two generation candidates and at most one semantic verifier per structurally valid candidate remain. SDK retries are zero. No repair model, semantic-search call or additional retry loop is introduced. A structurally recovered candidate can now reach its existing verifier call; that is within the original budget. Variety ranking/history behavior is unchanged, and communicative modes are not relabeled by compaction.

## 15. Exact production scope

1. `backend/app/services/speaking_task.py`: shared pure builder, bounded primary-containing subset enumeration/ranking and compaction flow.
2. `backend/app/services/speaking_generation.py`: compaction provider instructions and grounded verifier input projection.
3. `backend/app/core/generation_diagnostics.py`: safe compaction metadata/substage.

No changes to speaking_source.py, speaking_semantics.py, evaluation, media/STT, auth, Reading, Listening, Writing, frontend production or SQL. Preservation tests freeze every tracked backend/app, frontend/src and supabase path outside the three permitted files against `258e73b`.

## 16. Tests

New `backend/tests/test_speaking_anchor_compaction.py`: 20 tests covering both real diagnostic shapes, full-range preference, primary-only fallback, exact antecedents, no fitting subset, unchanged single-anchor promotion, semantic insufficiency/all ten checks, all structural negatives, artifact/boundary no-search behavior, unsafe subset expansion, private verifier-window/outline exclusion, privacy/bounds, harmless observers, bounded search, ranking, HTTP persistence/recovery/review/grading.

Ranking tests use invented prevalidated builder results to isolate the ordering rule. Real-source tests independently verify exact substring construction. Defensive boundary tests use an injected exact internal catalog because genuine catalog endpoints already have punctuation.

Updated `test_speaking_task_recovery.py` replaces its formerly unrecoverable oversized multi-anchor expectation with exact primary compaction; single-anchor oversized promotion remains rejected. Updated `test_speaking_task_diagnostics.py` pins unchanged behavior/scope comparisons to `258e73b`. No arbitrary preservation skip or unrelated assertion relaxation was added.

## 17. Regression results

| Check | Result |
|---|---|
| Targeted compaction/recovery/diagnostics/visible-context | PASS — 77 tests |
| Complete focused Speaking | PASS — 318 tests |
| Full backend | PASS — 910 tests |
| Full frontend | PASS — 397 tests, 30 files |
| TypeScript | PASS |
| Python compile | PASS |
| Vite production build | PASS — existing non-blocking chunk-size warning |
| git diff --check | PASS |

All tests use synthetic/mock provider and database boundaries. Backend runner isolates documented Listening delivery defaults in its own process; it does not alter `.env` or production settings. Task-specific evidence/logs use the `speaking-visible-compaction-` prefix. No real generation/verifier/TTS/STT/evaluation request, recording or live Supabase mutation occurred.

## 18. Migration conclusion

No SQL/schema change or migration is necessary. Existing v2 snapshots and action persistence already store the canonical context. Migrations 001–009 remain untouched. No commit, push or deployment.

## 19. Limitations

The best structural subset may omit required facts; semantic rejection remains correct. Some primary-only contexts still exceed the cap after antecedent expansion or contain unsafe source text, and cannot recover. Full-range artifacts/boundary failures never compact. The inherited antecedent heuristic and self-contained dependency detection remain unchanged.

The real candidate text and exact anchor identities were not recovered. Offline success does not prove the real questions will pass semantic verification. Earlier real diagnostics prioritized length and cannot exclude additional masked safety failures; the new builder checks those before search. Existing real evaluation 502 remains uninvestigated/out of scope.

## 20–21. Readiness and manual acceptance

All final checks pass. Exactly one controlled fresh manual Speaking generation is authorized by the requested readiness criterion. This implementation executed no real generation, verifier, STT or evaluation request, and no live Supabase mutation. No migration, commit, push or deployment occurred. Authorization covers the one generation acceptance step below.

Once ready:

1. Ensure the local backend loaded this code and metadata-only development diagnostics are enabled; no private/deep capture is needed.
2. Sign in as the authorized test Student, select the same authorized Teacher material and B1 Speaking, and click Generate **once for one fresh action**. Existing bounded candidate/verifier pairs may run within that action.
3. If an oversized range is recovered, expect full bucket OVER_LIMIT, compaction attempted/succeeded true, canonical count smaller than provider count, canonical bucket WITHIN_LIMIT, task/snapshot valid and semantic entry. Context must be one coherent exact bounded source span.
4. A full already-bounded range should not compact. A primary-only oversized promotion should still fail CONTEXT_TOO_LONG without adding anchors.
5. If accepted, confirm normal persistence and refresh/recovery returns the identical context without regenerating. If rejected, capture only request ID, HTTP code and fixed safe categories/stages/counts/booleans/buckets. Semantic insufficient-context rejection is a valid outcome, not permission to waive visibility.
6. Stop after this generation step. Do not Retry, record/transcribe audio, evaluate, paste private source/provider content or initiate another generation during this controlled test.

SPEAKING VISIBLE ANCHOR COMPACTION COMPLETE — ONE CONTROLLED GENERATION AUTHORIZED
