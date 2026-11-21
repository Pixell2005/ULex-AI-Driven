# Speaking unfinished-practice lifecycle

## Baseline and scope

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. Existing uncommitted Speaking generation, STT, evaluation, strict verifier, saved review and temporary identity work is preserved. This task uses mocks/offline fixtures only. No real generation/evaluation/STT, live database change, migration, cleanup, commit, push or deployment.

## Problem and product flow

Previously Exercise automatically opened any valid transcribed pending Speaking session. Students could not intentionally replace it, and generated-but-unrecorded work was not recovered.

Practice selection now checks pending work before opening an exercise. If found, **Unfinished Speaking Practice** offers **Resume Practice** and **Start New Practice**. Start New first shows **Start a new practice?** and **Your unfinished practice will be abandoned and will not appear in History.** Cancel performs no lifecycle request. Confirmation must succeed on the backend before a new generation action is used. Direct exercise links without an explicit resume choice show the same card rather than silently opening old work.

## Model audit and lifecycle representation

The existing `practice_sessions` table has `score`, `writing_text`, `answers` JSONB, ownership/material/skill, and creation order. `practice_generation_actions` durably binds action, owner, material, skill, CEFR, session and saved task/source response through existing RPCs. Existing STT and review data use reserved JSON namespaces. Migration 002 grants browser clients session SELECT, not session writes; the generation action table and generation RPCs are service-role only. No new column, grant or migration is needed.

States:

| Concept | Durable definition / recovery |
| --- | --- |
| ACTIVE | No score and no abandoned lifecycle marker; resumable only with validated saved task/action/source and valid server CEFR |
| COMPLETED | Persisted score is non-null, including zero; never pending |
| ABANDONED | No score plus server-owned `answers._ulex_speaking_lifecycle_v1` marker; never pending and cannot be transcribed/evaluated |

Marker shape: `{"version":1,"state":"ABANDONED","replacement_action":"<UUID>"}`. ACTIVE is implicit for existing/new generated rows. The marker merges with existing answers, retaining transcript receipts and other metadata. No row, question, transcript or old generation action is deleted. Public recovery responses do not expose the lifecycle/STT envelopes, hashes, receipts or private source evidence.

## Pending discovery and recovery phases

`GET /api/ai/speaking/pending/{material_id}` remains read-only and provider-free. It checks Active Student, material authorization, owner/material/skill, score-null state, abandonment, task question, unique matching generation action, source snapshot and saved CEFR. It no longer requires a transcript in the database query.

The newest valid candidate is selected deterministically by `created_at DESC, id DESC`. GET never retires older legacy rows. Completed, abandoned, foreign, mismatched and invalid candidates are not returned. The existing 20-candidate discovery bound remains fail-closed when a full invalid window makes recovery inconclusive. Unsafe/corrupt lifecycle metadata can block creation rather than cause an automatic paid replacement.

| Phase | Restored UI | Automatic paid work |
| --- | --- | --- |
| GENERATED | Exact saved task/instruction/public context; recorder available; no invented transcript | None |
| TRANSCRIBED | Exact server transcript/task/context; evaluation available; no fake audio | None |
| EVALUATION_FAILED/PENDING | Same durable transcribed state with Retry Evaluation | None |
| COMPLETED / ABANDONED | Not offered as pending | None |

Evaluation failure is not a separate durable error record: after reload, a valid saved transcript is restored as evaluation pending with Retry Evaluation. The open exercise still shows its existing local EVALUATION_FAILED phase after a failed request. No private provider error is persisted to manufacture a phase distinction.

Explicit Resume carries the selected session ID in the exercise URL, then rechecks the server's current pending session. A stale/abandoned selection fails closed; it is not replaced by an unrelated session. Generated recovery may read the existing transcript-state endpoint, but never calls STT. Transcribed recovery uses the existing server-bound evaluation endpoint only after explicit submit/retry.

## Explicit Start New and repeated replacement

New endpoint: `POST /api/ai/speaking/start-new/{material_id}` with only `expected_session_id` (nullable) and `action_id` UUID. Extra owner/skill/state fields are rejected.

Under the per-owner/material process lock it:

1. Validates Active Student and authorized material.
2. Rechecks the chosen current recoverable candidate; rejects stale confirmations targeting another tab's newer practice.
3. Scans same-owner/material/Speaking unfinished rows, excluding already abandoned rows.
4. Rejects reuse of an already persisted generation action before changing rows.
5. Marks every such legacy unfinished row abandoned, oldest first, preserving its other answers. Each write checks owner/material/skill, null score, absent lifecycle state and unchanged STT receipt.
6. Confirms the returned marker/session and only then returns replacement authorization.

Example: A active -> explicit Start New retires A -> B generated. Later Start New retires B -> C generated. A and B remain stored with no score and cannot reappear. Multiple older legacy rows are all retired by the explicit action, including unfinished records not suitable for recovery. Foreign owners/materials/skills and completed rows are untouched.

When no pending row exists, the endpoint prepares the normal fresh flow without abandoning anything. If a prior Start New committed but generation did not, its replacement action is recovered from the newest abandoned marker. Concurrent/replayed confirmations return that same canonical action ID; they do not authorize independent replacements. After a replacement is completed, the next normal practice can use a new action.

Retirement is a sequence of CAS writes, **not a multi-row database transaction**. If a write fails or its acknowledgement is ambiguous, no replacement is authorized. Some older rows may already be retired; retry safely finishes the remaining transition or recovers the canonical authorization. Scans are paginated and bounded at 2,000 unfinished rows; exceeding the bound fails before retirement/authorization rather than risking incomplete supersession.

## Generation and concurrency

Student Speaking generation is serialized through the full existing recovery/generation/atomic-persistence operation using the same owner/material lock. The guard normalizes material UUIDs, rejects new generation while any unfinished unretired row exists, refuses abandoned action recovery, and checks the canonical replacement action when relevant. Repeating the committed action uses existing durable RPC recovery with no second provider call. Teacher/Admin preview behavior and other skills remain unchanged.

The process lock works across event loops/threads, has bounded keys/waiters and a 30-second waiter timeout; a busy waiter fails safely. It does not block a worker thread while waiting. STT and evaluation additionally reject abandoned rows and use lifecycle-state CAS filters; an already in-flight provider call cannot save a score/transcript after abandonment. Transcript writes merge reserved metadata rather than erasing the lifecycle marker.

**Cross-worker limitation:** no database unique constraint/global advisory lock is added. Different backend processes can still race between the no-active check and generation persistence. Absolute multi-process uniqueness is not claimed. Use a single backend worker for controlled acceptance. A future database-level serialization/constraint would be needed before claiming perfect cross-worker uniqueness. Existing pre-policy duplicates also remain until an explicit Start New, since GET cannot mutate them.

## History, Progress, navigation and provider costs

History and Progress retain their existing `.not("score", "is", null)` queries and completed result rendering. Abandonment never writes a score. Result's completed Try Another Practice still returns to Practice normally. Pending/failed Exercise's Try Another Practice opens the same Resume/Start New choice and confirmation; it no longer silently leaves that practice behind to generate another.

Back, refresh, closing the browser and Cancel never abandon work. Explicit resume URLs restore the chosen active practice; direct links without a choice show the decision. If a new task was not yet persisted and browser navigation state is lost, returning through Practice recovers the canonical generation action rather than inventing a replacement.

Choice/discovery, Resume and lifecycle operations perform zero evaluation, STT or verifier calls. Only after confirmed authorization does the existing normal generation flow run, including its existing bounded generation/task-verification budget. A failed retirement cannot trigger replacement generation. No automatic evaluation occurs on resume. A provider request already started before a competing explicit abandonment may finish, but its stale CAS write is refused.

## Production files changed

Existing files:

1. `backend/app/routes/ai.py` — Speaking generation lock/guard plumbing.
2. `backend/app/routes/speaking_pending.py` — generated recovery and explicit Start New endpoint.
3. `backend/app/routes/evaluate.py` — Speaking completion lifecycle CAS filter only.
4. `backend/app/routes/transcribe.py` — preserve answers metadata and add lifecycle CAS filter.
5. `backend/app/services/speaking_state.py` — reject abandoned owned unfinished sessions.
6. `frontend/src/lib/speaking-pending.ts` — generated projection and Start New API.
7. `frontend/src/pages/student/GeneratePractice.tsx` — earlier choice/check and authorized navigation.
8. `frontend/src/pages/student/Exercise.tsx` — explicit recovery/direct-link choice and unified pending Try Another behavior.

New files:

9. `backend/app/services/speaking_lifecycle.py` — private marker, locking, bounded discovery, canonical authorization and supersession.
10. `frontend/src/components/SpeakingPracticeChoice.tsx` — choice and confirmation card using existing visual style.

All other existing production files, frontend result/history/progress, AI semantics/contracts/selectors, identity modules and migrations are frozen against `speaking-lifecycle-baseline.json`. Exact comparison: `speaking-lifecycle-preservation.json`.

## Tests and evidence

New backend tests in `backend/tests/test_speaking_lifecycle.py` use owned in-memory rows and mocked database/provider boundaries. They cover generated/transcribed recovery, zero-cost read-only refresh, normal no-pending authorization, preservation of STT metadata, repeated Start New, retiring multiple legacy rows (including malformed older transcript metadata), foreign/stale/completed states, abandoned session rejection, failed CAS, Active Student checks, material serialization, the actual generation route refusing a second active action, durable action recovery, and concurrent canonical authorization across two request threads.

New frontend tests in `frontend/tests/speaking-lifecycle.test.tsx` cover the early choice, Resume, confirmation, Cancel, confirmed abandonment before generation, failed abandonment, generated recovery, direct refresh, no-pending flow and double-click suppression. `speaking-pending-api.test.tsx` adds generated null-transcript and canonical-action validation. Existing recovery tests now use explicit resume choice rather than expecting silent resume. Existing historical preservation adapters remove only the intentional lifecycle plumbing; prior AI/STT assertions remain. The full suite's external HTTP transports are blocked, so a missing mock cannot reach live services.

| Check | Final result |
| --- | --- |
| New backend lifecycle tests | PASS: 14 |
| New frontend lifecycle/API cases | PASS: 11, included in full frontend |
| Focused Speaking | PASS: 441; also included in final full backend |
| Full backend | PASS: 1,033 |
| Full frontend | PASS: 421 tests / 33 files |
| TypeScript | PASS |
| Python compile | PASS |
| Vite production build | PASS; existing >500 kB chunk warning |
| `git diff --check` | PASS; Git line-ending notices only |
| Production preservation comparison | PASS: eight changed existing paths and two new paths listed above |

Totals are not additive. Backend coverage includes pending recovery, strict feedback schema, score contract/runtime, feedback contract, verifier diagnostics, S1/S2/S3/S4, material-wide generation, context completeness, evaluation and temporary identity tests. Task logs/helpers/evidence use the `speaking-lifecycle-` prefix.

Initial regression failures were old fixtures missing lifecycle reads and older exact CAS/AST expectations; these were updated to include the stricter boundary, not to bypass lifecycle-specific tests. The first full frontend run also caught a real projection defect that labelled a generated recovery as pending; the projection now preserves the validated server phase, and all 421 cases passed on rerun. The final full backend run includes the defensive legacy-metadata retirement check.

## Migration and temporary identity

No migration is required or created. Migrations 001–009 are unchanged; no Migration 010, SQL application, RLS change, rotation or deployment. The temporary live-worker identity endpoint remains unchanged, with the same score-path signature. It does not fingerprint this lifecycle code, so restart from the explicit current checkout before real acceptance; do not use an unchanged score-only signature as lifecycle proof. No live identity request was made in this task.

## Exact real manual acceptance

Offline checks passed. Controlled real acceptance is authorized on a single-worker local backend:

1. Stop the current backend cleanly, confirm port 8000 is free (identify an owner first if occupied), then restart from this checkout's `backend` directory with its `.venv`, explicit `--app-dir` and `--reload-dir backend/app` as documented in `speaking-live-worker-identity.md`. Do not blindly kill Python processes.
2. Sign in as the test Student and select the material that has the old unfinished task, then Speaking -> Start Practice. Expect the choice before any exercise generation. No task text or identity is hard-coded for this case.
3. Resume: verify exact saved task/context/transcript, no generation/STT/evaluation request merely from resuming, and no fake recovered audio. Navigate back/refresh and confirm it remains unfinished.
4. Choose Start New, inspect confirmation, then Cancel. Verify no lifecycle POST/generation and old work still resumable.
5. Confirm Start New once. Verify lifecycle POST succeeds before one normal generation action, old rows remain stored with null scores and abandoned markers, and only the replacement is offered later. Do not submit/evaluate merely to test lifecycle.
6. Leave the replacement unrecorded and reopen selection. Resume must restore the generated task with recorder available, without another generation.
7. Explicitly choose Start New again only if the additional normal generation cost is accepted. Verify A/B never reappear and only C is offered. Repeated/double-clicked confirmation must not create another active replacement.
8. With two tabs, confirm the same old session: expect a shared canonical action or a stale/busy conflict; never silently abandon a newer tab's practice. This test does not establish multi-worker uniqueness.
9. After a separately authorized recording/STT/evaluation acceptance, verify completed Result/History/saved feedback still work and abandoned work contributes nothing to History/Progress. Failed evaluation should retain its existing transcript and offer Retry Evaluation or the explicit choice via Try Another Practice.

No real acceptance action, paid provider call or live lifecycle write has been performed here. **Final Speaking cleanup/commit is not authorized by this task.** Keep the temporary identity tooling until real acceptance passes and the user explicitly requests cleanup/commit.

SPEAKING UNFINISHED PRACTICE LIFECYCLE COMPLETE — REAL ACCEPTANCE AUTHORIZED
