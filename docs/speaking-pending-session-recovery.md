# Speaking pending-session recovery

## 1. Working baseline

Branch: `backup/reading-phase16f-stable`. HEAD: `258e73b` (`checkpoint: recover Speaking task context safely`). All pre-existing uncommitted Speaking generation, material-wide variety, complete visible context, semantic fallback, task/evaluation diagnostics and STT/media work were retained.

`speaking-pending-baseline.json` records production entry hashes. The new preservation test freezes every recorded file outside Exercise, GeneratePractice and evaluation-route registration. It additionally verifies that the entire prior evaluation route implementation, including instrumentation, remains unchanged before the appended router registration. The evaluation diagnostic module, feedback evaluator, generation/selectors, STT/media, Reading/Listening/Writing services, History, Result, PracticeDetail, Progress and migrations are unchanged from this task's entry state.

## 2. Real sequence and lifecycle audit

The user reports successful real Speaking generation, semantic fallback/acceptance, persistence, recording/replay, media validation and accurate persisted STT. Evaluation returned HTTP 422 in two real sessions. After refresh/navigation/backend restart, the pending practice could not be reached to capture evaluation diagnostics.

Existing code explains the loss of reachability:

- GeneratePractice creates a new client action UUID and navigates to Exercise.
- Exercise previously called `generateForAction` first. Its recovery was tied to that action, not to the material's existing transcribed session.
- Only AFTER generation/action recovery did it call `getSpeakingTranscript(session_id)`.
- The transcript endpoint can recover an owned session when its UUID is already known, but there was no owner/material pending lookup to discover that UUID.
- Losing/replacing navigation action identity could therefore start generation instead of finding the already-transcribed session. The persisted DB session/transcript need not have been lost.
- History intentionally filters `score IS NOT NULL`; a transcribed session with no score is correctly absent.
- Result retrieves the persisted completed review by session query parameter; PracticeDetail and Progress serve completed practice data.

No live session was inspected or mutated in this task. Database existence of the real sessions is based on the user's reported successful persistence, not a new live assertion. The implementation and tests exercise the actual DB contracts with synthetic rows.

## 3. History semantics

History and Progress continue to query scored sessions only, including score zero. Their files and Result/PracticeDetail were not changed. Pending recovery belongs solely to Practice/Exercise. A successful evaluation updates the SAME session, then uses the existing Result navigation and saved-review flow. It does not insert a new history/score row.

## 4. Resumable definition and backend design

Added authenticated `GET /api/ai/speaking/pending/{material_id}`. It returns `{success:true,pending:null}` or one intentional public pending payload.

Requirements enforced:

1. Authenticated Active Student profile; JWT subject supplies owner identity.
2. Valid material UUID and current material authorization, including cleanup/deletion availability.
3. Query binds Student owner, requested material, Speaking skill, null score and non-null transcript.
4. Each returned row is defensively rechecked for owner/material/skill/uncompleted state and a valid session UUID.
5. Session CEFR must be one of A1–C2; no guessed B1 fallback in discovery.
6. Existing S1 state validates provider/version metadata, transcript presence/hash, receipt/request identifiers and audio hash structure. `authoritative` is called with the SERVER receipt.
7. Stored question zero must exist and be nonempty.
8. Exactly one generation action must match owner, session, material, skill and CEFR. Its safe_response must also match session/material/skill/task/level.
9. Source decode validates the exact persisted v1/v2 snapshot, provenance and mode/context invariants. An absent legacy snapshot/action is not resumable.

The query orders by `created_at DESC,id DESC` and examines at most 20 transcribed candidates. Invalid candidates are skipped in favor of the most recent valid advanced candidate. Generated-but-untranscribed work is not eligible. If a full 20-row window is exhausted without a valid candidate, recovery returns 409 instead of silently generating a paid replacement that might conceal older valid work. DB failures return 502, never `pending:null`.

No arbitrary session list or other Student's pending metadata is exposed. No migration, persistence flag, browser database query or new DB write is required. The generation-action table in existing Migration 006 contains the required material binding and persisted private snapshot.

## 5. Recovery payload and privacy

Only these fields are returned inside `pending`:

`session_id`, `material_id`, `skill`, `level`, `question`, human `instruction`, optional exact `speaking_context:{text}`, authoritative `transcript`, `evaluation_state:"pending"`.

Receipt, raw answers, transcript/audio hashes, provider/version internals, action envelope, private quote/window, expected-response context, evidence IDs/offsets, semantic reasons and diagnostic internals are excluded. The frontend helper explicitly projects the same intentional fields and drops unknown injected metadata.

v2 SELF_CONTAINED has no Context card. v2 CONTEXT_GROUNDED uses the exact saved public context. v1 recovery retains the existing prompt/instruction and shows no private context.

## 6. Frontend recovery and state machine

Speaking Exercise now awaits the pending lookup BEFORE generation:

- Valid pending payload: render that SAME session/task/transcript; no generation call, legacy receipt-recovery call, STT call or automatic evaluation.
- Explicit successful `pending:null`: continue the unchanged fresh generation/action flow.
- Lookup failure: show the existing safe error/retry view; do not generate.
- Effect invalidated by navigation/unmount: ignore the response and do not begin fallback generation from that response.

New Speaking navigation adds `?skill=speaking` so an address-bar reload can retain skill without React navigation state. Normal selection/navigation still carries existing titles and action ID. A bare old Exercise URL with no state and no skill query retains the historical Reading default; select Speaking again through Practice to recover its material-bound pending session.

Explicit local phases:

`NEW → GENERATED → TRANSCRIBED → EVALUATION_FAILED → COMPLETED`

Discovery can enter TRANSCRIBED directly, with Retry Evaluation visible. The DB does not persist an evaluation-failed flag, so restored work is truthfully labelled **Evaluation pending**; a newly failed retry is labelled **Evaluation failed**. The saved transcript remains visible in both cases. The saved session CEFR is used for the recovered exercise, even if the current profile level differs. Discovery can run before a missing current profile level prevents fresh generation; session CEFR itself must be valid.

## 7. Audio and Record Again

Audio blobs remain local and are not reconstructed or stored by recovery. With no local blob, there is no player or fabricated recording duration. The page states: “Transcript generated from your previous recording. Recording audio is unavailable after reload.”

Record Again is hidden on resumed sessions: the recovery payload deliberately excludes the replacement receipt, so displaying that control would suggest an unsupported replacement flow. Existing fresh/local Record Again and its receipt-based S1 replacement flow are preserved; recorder, media validation, WebM handling, provider and transcription logic were not changed.

## 8. Explicit evaluation retry wiring

Added authenticated `POST /api/ai/evaluate/speaking-resume/{session_id}`. The browser sends no transcript, receipt, hash or answer metadata.

The endpoint binds lookup to session UUID + JWT owner + Speaking, checks exact returned session identity, Active Student, material access and the same STT/task/action/snapshot validity. It loads the receipt internally and delegates to the existing `_evaluate_session` using an internal EvaluateRequest. The existing evaluator rereads under its lock, validates that receipt against server transcript state, loads exact task/CEFR/source, evaluates, and performs the unchanged receipt/owner/null-score CAS.

Already-completed matching state is allowed only on this explicit retry endpoint so lost acknowledgements can recover the saved result without another provider call. GET discovery still excludes completed sessions. A transcription change between the internal snapshot read and the evaluator's locked read rejects the stale receipt; the endpoint does not bypass S1.

Evaluation instrumentation is unchanged; the new endpoint uses its trace decorator. Real retry diagnostics will be emitted for the new URL while exercising the same evaluation core and 422 gates. The rubric, deterministic score, feedback validation, bounded provider attempts and semantic verifier are untouched. The current real 422 cause remains UNKNOWN and is a separate investigation.

## 9. Provider-call safety

GET recovery performs database reads and local validation only:

- zero generation calls;
- zero task-verifier calls;
- zero STT calls;
- zero evaluation calls;
- zero writes.

Neither mounting a recovered page nor repeatedly refreshing it submits evaluation. Only the explicit Retry Evaluation click invokes the POST endpoint. A lookup error never becomes a fresh-generation permission.

## 10. Production scope

Added:

- `backend/app/routes/speaking_pending.py` — bounded owner/material lookup, safe projection and explicit server-receipt evaluation adapter.
- `frontend/src/lib/speaking-pending.ts` — authenticated lookup/retry helpers, runtime validation and public-field projection.

Modified:

- `backend/app/routes/evaluate.py` — only appended registration of the pending router. All previously implemented evaluation logic/instrumentation is preserved.
- `frontend/src/pages/student/Exercise.tsx` — Speaking-first recovery, phase/resume state, safe retry wiring, disclosure and resumed Record Again gating.
- `frontend/src/pages/student/GeneratePractice.tsx` — Speaking-only skill query in Exercise navigation.

Tests added:

- `backend/tests/test_speaking_pending.py`.
- `frontend/tests/speaking-pending.test.tsx`.
- `frontend/tests/speaking-pending-api.test.tsx`.

Test support changes for this task:

- `backend/tests/speaking_visible_test_support.py` — explicit historical allowances for the two Speaking recovery UI files.
- `backend/tests/test_speaking_evaluation_422.py` — permits those two subsequent UI changes in its historical baseline; evaluation diagnostics remain frozen by the new current baseline.
- Eight existing Exercise test modules get a default `pending:null` mock so they keep testing their original generation/recorder/cross-skill behaviors: account-missing-level, phase16e1-audit, phase16e2b-generation, phase16e2c-practice, phase16f1-exercise, speaking-s1, speaking-s2-flow and speaking-visible-context.

New offline evidence helpers and artifacts use the `speaking-pending-` prefix: baseline, backend runner, frontend evidence redirect, targeted/focused/full logs and suite audit evidence. Previous evidence is retained. All changes remain uncommitted; pre-existing modifications were not discarded.

## 11. Tests and final regression

Synthetic cases cover valid pending state, repeated refresh/same ID/no calls, score zero/completed exclusion, wrong owner/material/skill, missing/corrupt STT, absent/duplicate action, identity mismatch, absent/broken task/snapshot, missing CEFR, deterministic newest advanced selection, full-window fail-closed behavior, Active-role/material access, safe error handling and public-field privacy. Explicit POST tests prove server transcript/receipt use and completed duplicate recovery without a second evaluator call.

Frontend cases cover saved prompt/instruction/transcript, no generation/receipt/STT/evaluation on open, conditional exact Context, no audio/Record Again without a supported resumed flow, explicit identifier-only retry, retained failed state, fresh fallback only after none, lookup failure, query-only reload, repeated route opening, payload projection and authenticated retry response validation. Existing scored-result, History and Progress tests remain unchanged.

| Check | Final result | Evidence |
|---|---|---|
| New backend pending recovery | 18 passed, 0 failed | `speaking-pending-targeted-run.txt` |
| Targeted frontend recovery + existing S1/S2/visible-context | 30 passed across 5 files | `speaking-pending-targeted-frontend-run.txt` |
| Complete focused Speaking | 352 passed, 0 failed | `speaking-pending-focused-run.txt` |
| Full backend | 944 passed, 0 failed | `speaking-pending-backend-run.txt` |
| Full frontend | 410 passed across 32 files | `speaking-pending-frontend-run.txt` |
| TypeScript | PASS, exit 0 | `speaking-pending-typescript-run.txt` |
| Python compile | PASS, exit 0 | `speaking-pending-compile-run.txt` |
| Vite production build | PASS | `speaking-pending-build-run.txt` |
| Git diff whitespace check | PASS | Final `git diff --check` |

The focused suite includes the evaluation-422 diagnostics, material-wide variety, visible context, task recovery/diagnostics, S1/S2/S3/S4, verifier diagnostics and transcription regressions. New frontend coverage adds 13 tests. Full backend checks use the prior test runner's seven Listening settings isolated to documented defaults in the test process; `.env` and production settings are not edited. Initial historical preservation assertions for GeneratePractice were updated through the narrow existing adapter; the new current preservation test checks the actual task scope. An initial TypeScript nullability error in the legacy receipt submission branch was corrected without changing its receipt guard. Final suites pass. Real paid provider acceptance is not included in these totals.

## 12. Migration conclusion and limitations

No migration is necessary or created. Existing `practice_sessions`, `exercise_questions`, generation actions and STT metadata are sufficient. Migrations 001–009 are unchanged.

Limitations:

- Real existing pending rows and recovery UI have not been exercised live in this task.
- The real evaluation 422 remains unproven; recovery does not claim to fix grading.
- Audio cannot be replayed after reload unless an actual local blob still exists.
- A broken/missing action or legacy session without a validated snapshot is not recovered.
- Discovery is bounded to 20 transcribed candidates; an inconclusive full window fails closed for manual investigation.
- Recovery requires current authorized material access; a revoked enrollment or pending material cleanup blocks it.
- Same-material reopening prefers the valid pending practice. Try Another Practice still returns to material selection; there is no new abandonment/delete/reset feature.
- Cross-skill pending recovery is out of scope.
- Existing Vite large-chunk warning is non-blocking.
- Provider failures may have incurred spend before failing. One explicit HTTP retry retains the evaluator's existing bounded internal evaluation/verifier attempts; it is not necessarily one provider call.

## 13. Controlled real retry authorization and exact procedure

After the passing offline checks below, **exactly ONE manually initiated Retry Evaluation on the already-transcribed owned real session is authorized** to capture the unresolved gate. This authorization supersedes the previous diagnostic-only report's “retry not yet authorized.” Codex has NOT executed it. No new generation, recording, STT or live-data repair is authorized.

1. Use the test Student who owns the existing failed session. Keep the backend in development with `GENERATION_DIAGNOSTICS=True`; do not print credentials or settings secrets.
2. Before opening Exercise, temporarily use browser DevTools request blocking for `*/api/ai/exercise` and the POST transcription URL `*/api/ai/transcribe`. This prevents accidental fresh provider flow if real discovery finds none. Keep evaluation unblocked. This is a test safeguard, not a code/configuration change.
3. From Practice, choose the SAME material and Speaking, then Start Practice. This should issue the safe pending GET first and display the previous task/instruction/transcript with Evaluation pending and Retry Evaluation. Context appears only when saved publicly. No generation POST or transcription POST should succeed, and there should be no fake audio player.
4. Confirm the recovered session is the intended existing session and the transcript is the already accepted one. If lookup is empty/errors, the wrong session appears, or generation is attempted, STOP without evaluation. Do not manufacture/repair rows or regenerate.
5. Click Retry Evaluation ONCE. Expected request: `POST /api/ai/evaluate/speaking-resume/<existing-session-uuid>` with no transcript/receipt body. Do not double-click or retry again.
6. If it fails, stop and review only the safe evaluation stage/category/provider/persistence/HTTP metadata in `backend/.diagnostics/evaluation.jsonl`. Do not share transcript, prompt/context, provider bodies, hashes, tokens or private snapshot content.
7. If it succeeds, verify persisted Result, reloaded review, completed History and Progress. Reopening Result/review should not call evaluation again. Do not start another exercise as part of this check.

SPEAKING PENDING SESSION RECOVERY COMPLETE — ONE CONTROLLED RETRY EVALUATION AUTHORIZED
