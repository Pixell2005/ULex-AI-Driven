# Speaking server-authoritative task/context recovery

## 1. Baseline

Branch `backup/reading-phase16f-stable`; checkpoint `0126a3c` (add Speaking task gate diagnostics). Tracked tree was clean at entry. Historical untracked artifacts were retained. No commit, push or deployment.

## 2–3. Confirmed real findings

The metadata-only local record for request `136e95b5-f855-4f56-89fd-eed11286ed6d` was inspected without recovering private candidate/source text. It confirms the supplied observations:

| Attempt | Provider form/mode | Confirmed gate | Semantic reached |
|---|---|---|---|
| 1 | OPINION / SELF_CONTAINED, zero context IDs | SELF_CONTAINED_DEPENDENCY_INVALID at SELF_DEPENDENCY | No |
| 2 | PERSONAL_REFLECTION / CONTEXT_GROUNDED, four known/unique/primary-including ordered IDs, not adjacent | CONTEXT_IDS_NON_ADJACENT at CONTEXT_IDS | No |

Both generation responses succeeded and passed envelope, JSON and evidence preparation. Both reached task preparation but failed before task-valid. The observed HTTP result was 422 generation_invalid; two generation calls, no verifier calls or practice persistence. The exact private questions remain unknown. This implementation targets the proven gate shapes, not an invented reconstruction of those questions.

Safe historical metadata is retained in `speaking-visible-recovery-safe-metadata.json`. Historical category names in that artifact are unchanged.

## 4. Self-contained promotion

The existing dependency heuristic is retained exactly. Only its consequence changes: for an otherwise valid optional mode, SELF_CONTAINED with exactly [], and authoritative primary evidence, a detected dependency attempts canonical CONTEXT_GROUNDED construction from **one primary anchor**. The same existing context builder supplies antecedent expansion where needed.

Question, instruction, expected private outline and communicative mode are unchanged. Provider data is not mutated. No fuzzy matching, rewriting, paraphrasing, topic substitution or invented facts are introduced. Independent personal tasks continue to have no public context. Required-context modes still reject SELF_CONTAINED before promotion, and nonempty/malformed self IDs still reject.

## 5–6. Ordered source anchors and exact contiguous span

Grounded IDs now identify source anchors rather than a list that must include every intervening catalog entry. They still must be a list of 1–4 exact known, unique IDs, include primary evidence and appear in strictly increasing catalog/source order. The server validates that order; it does not sort or repair provider IDs.

The context is one exact source slice from the first anchor's start to the last anchor's end, followed by existing bounded antecedent expansion when applicable. Every intervening source character is retained, including unselected catalog items and omitted units between catalog entries. Selected anchors are never concatenated into disconnected quotes. A gap does not itself reject a candidate.

For promotion, this same builder starts with the primary anchor only. This is the minimum selected anchor set; the inherited heuristic may add up to two preceding complete sentences. It is not a semantic search for additional missing facts.

## 7. Preserved safety gates

Final context remains subject to the exact existing 1200-character limit, artifact/URL/copyright and teacher/model-answer filtering, complete-ending check, antecedent rules and snapshot invariants. Unsafe middle content is rejected, not removed. Oversized context is rejected, not truncated. English/source eligibility and productive-task validation run through the unchanged source pipeline; the strict verifier still checks English and all other semantic requirements.

Unknown IDs, duplicates, missing primary, wrong type, empty/over-four grounded arrays and out-of-order anchors remain candidate-local structural failures with no verifier call. Failed promotion reports the actual builder failure: CONTEXT_TOO_LONG, CONTEXT_SOURCE_ARTIFACT or CONTEXT_CONSTRUCTION_FAILED. Unexpected local failures retain the existing safe task fallback. Only adjacency as an acceptance requirement and dependency-detection's immediate-rejection consequence changed.

## 8. Canonical persistence, recovery and grading

After successful promotion the existing version-2 snapshot contains `context_requirement=CONTEXT_GROUNDED` and the exact saved `public_context`, retaining the original mode/task/instruction. That canonical snapshot flows through existing private instruction encoding, transactional practice persistence and public projection. No snapshot schema extension is needed.

Mocked HTTP tests capture the persisted instruction, decode it, recover the same action with zero generation/verifier calls, and compare the public response byte-for-byte as JSON values. Saved review exposes the same intentional context. Owner/session-bound source loading supplies grading with the saved public context and prompt, omitting private quote/window/expected-response data. Server CEFR and transcript authority remain unchanged.

Only intentional `speaking_context.text` is exposed. Private outline, quote/window, catalog IDs, offsets, verifier results, diagnostic flags and encoded snapshot stay out of the public response. No new frontend fields or UI changes were needed.

## 9. Semantic verifier remains final authority

Structural recovery sets task-valid only after context and v2 snapshot validation. It then enters the existing verifier with the canonical Student-visible view. A valid context span is not automatic semantic acceptance. All ten strict task checks, including visible_context_sufficient, mode compatibility, grounding, CEFR, English, productivity and unsupported facts, remain mandatory.

Synthetic negative verdicts for insufficient context reject both recovered forms with normal SEMANTIC_REJECTED diagnostics, bounded alternative generation, HTTP 422 and no practice persistence. Each of the ten checks is individually exercised negatively. These are explicit mocked verdicts; they do not claim real-model semantic accuracy or prove that the unknown real questions will now succeed.

## 10. Diagnostics

- Added boolean `context_auto_promoted`. It records attempted form canonicalization; task-valid/snapshot-valid distinguish a completed safe representation from a failed attempt.
- Added informational boolean `context_anchor_gap_present`.
- Retained `context_ids_adjacent` as information only; gaps no longer emit a rejection.
- Replaced the active Speaking order rejection category with `CONTEXT_IDS_OUT_OF_ORDER`. The misleading NON_ADJACENT category is removed from the current Speaking task-category allowlist.
- Existing counts, known/unique/primary/order booleans, context buckets and preparation/snapshot stages remain.

After promotion, form and anchor facts describe the canonical grounded form and its one server-selected anchor. Original provider SELF_CONTAINED intent is indicated by auto-promoted=true; no raw provider IDs or strings are retained. Legacy SELF_CONTAINED_DEPENDENCY_INVALID remains an allowlisted historical category, but the current dependency branch attempts safe promotion rather than emitting it as an immediate rejection.

New booleans are normalized strictly. Unknown objects/strings, private text, IDs, offsets, exception bodies and provider/verifier bodies are not serialized. Disabled diagnostics, normalization failure and throwing emitter/sink tests preserve results, exact mock requests, HTTP responses and persistence counts for both recovery paths.

## 11. Provider contract

Seven exact fields and mode/form enums remain unchanged. Required-context modes still must use CONTEXT_GROUNDED. The prompt now says grounded IDs are exact known ordered unique anchors including primary, need not be consecutive, and the server builds the exact continuous range retaining intervening text. It requests the smallest sufficient anchor range and preserves the 1200-character limit including antecedent expansion.

SELF_CONTAINED still requires []. The provider should prefer tasks answerable without unseen material and is told the server may promote a hidden dependency without rewriting task/instruction/mode. It still must not author public context or quotes.

## 12. Budget and variety

Recovery is local deterministic work. No repair provider, additional verifier, retry escalation or new request loop was added. The maximum remains two generation candidates plus at most one task-verifier call each, SDK retries zero. Mock tests exercise two-call acceptance and four-call semantic rejection/alternative paths.

History limits, ranking, inferred modes, similarity checks and accepted fallback preference remain unchanged. A checkpoint comparison independently confirms variety inference and ranking outputs. Promoted OPINION remains OPINION; promotion does not relabel it as explanation.

## 13. Production scope

Changed exactly three production files:

1. `backend/app/services/speaking_task.py`: dependency promotion, ordered anchor validation and informational gap facts.
2. `backend/app/services/speaking_generation.py`: anchor/promotion provider instructions.
3. `backend/app/core/generation_diagnostics.py`: promotion/gap booleans and the clear order category.

`speaking_source.py`, semantic verifier implementation, evaluation, recording/media/STT, auth, Reading, Listening, Writing, frontend and SQL are unchanged. Preservation tests compare all tracked backend/app, frontend/src and supabase files outside the three allowed files against `0126a3c`.

## 14. Tests

Added `backend/tests/test_speaking_task_recovery.py` with 23 synthetic tests covering:

- Both confirmed incident shapes; unchanged task/instruction/mode and exact primary/range context.
- Full HTTP persistence, same-action recovery without provider calls, saved review, owner-bound grading and public/private boundaries.
- All negative anchor conditions; oversized/artifact spans; failed promotion and defensive construction boundaries.
- Pronoun and labelled-dialogue antecedents; all optional modes; required modes and independent self tasks.
- Mandatory semantic checks and bounded rejection/alternative budgets.
- Provider contract, privacy, harmless diagnostics and variety preservation.

Updated `test_speaking_task_diagnostics.py` and `test_speaking_visible_context.py` only where assertions represented the two deliberately changed behaviors or the clearer order category. Existing independent safety gates retain their assertions. Unaffected snapshot/validation cases are compared against `0126a3c`. The historical preservation harness remains baseline-aware with explicit scope; no arbitrary file skip was added.

The defensive incomplete-boundary tests use a mechanically exact injected internal catalog, since genuine catalog endpoints already have sentence punctuation. Artifact spanning tests additionally call the local builder directly where earlier source selection would otherwise exclude that material. No real provider or live DB boundary is involved.

## 15. Regression results

| Check | Result |
|---|---|
| Initial recovery/diagnostics/visible-context targeted run | PASS — 56 tests; before the additional dialogue test |
| Full focused Speaking | PASS — 298 tests, including all 23 recovery tests |
| Full backend | PASS — 890 tests |
| Full frontend | PASS — 397 tests, 30 files |
| TypeScript | PASS |
| Python compile | PASS |
| Vite production build | PASS — existing non-blocking chunk-size warning |
| git diff --check | PASS |

Backend test runner isolates documented Listening delivery defaults within its own process, as in the prior checkpoint; it does not edit production settings or `.env`. The first concurrent full-backend attempt ended with Windows native access-violation exit code -1073741819 and a Git stream error, without a suite verdict. Its log is retained as interrupted evidence. The full serialized rerun completed with zero failures/errors; no production or assertion change was made to obtain that result.

Evidence files use the `speaking-visible-recovery-` prefix. Frontend tests use one worker. No real provider request, STT, recording, evaluation request or live database mutation was performed.

## 16. Migration

No SQL, database schema or migration is necessary. The existing canonical version-2 snapshot, private action persistence and public projection already support both recovered representations. Migrations 001–009 remain untouched.

## 17. Remaining limitations

Primary-only promotion can omit facts needed by the question. The verifier must reject that case; the server does not guess additional evidence or invent information. The inherited dependency heuristic may also trigger on independently introduced names or reference phrases; it now supplies safe exact context for semantic assessment rather than deleting the heuristic. Antecedent expansion remains the existing conservative up-to-two-sentence heuristic and can still exceed the bound or include an artifact, resulting in specific rejection.

Long or artifact-containing anchor ranges still fail by design. The exact real candidate text was never recovered, and live success remains unverified. The existing real evaluate 502 remains outside this task and was not diagnosed or fixed. This readiness verdict concerns one generation test.

## 18–19. Controlled generation and manual test

All final checks pass. Exactly one controlled fresh manual Speaking generation is authorized by the requested readiness criterion. This implementation task executed no real generation, verifier, STT or evaluation request, and no live Supabase mutation. No migration, commit, push or deployment occurred. The authorization covers one generation acceptance step only.

Once ready:

1. Ensure the local backend loaded this code and metadata-only development diagnostics are enabled. No deep/private capture is needed.
2. Sign in as the authorized test Student, choose the same authorized Teacher material and B1 Speaking, and start **one fresh action**. Click Generate once. One frontend action can use the existing bounded candidate/verifier pairs.
3. If promotion occurs, verify safe metadata shows auto-promoted=true, canonical CONTEXT_GROUNDED, successful task/snapshot preparation and semantic entry. The prompt and instruction should remain as generated.
4. For an ordered anchor gap, adjacent=false/gap=true may accompany successful context preparation; there must be no NON_ADJACENT rejection merely for the gap. Successful public context should be one coherent exact span.
5. If successful, verify normal persistence and refresh/recovery shows the same context without another generation. If it fails, retain only request ID, HTTP code and fixed safe stages/categories/counts/booleans/buckets.
6. Stop after this controlled generation. Do not Retry, record/transcribe audio, evaluate, paste private source/provider bodies or initiate another generation as part of this acceptance step.

SPEAKING VISIBLE TASK RECOVERY COMPLETE — ONE CONTROLLED GENERATION AUTHORIZED
