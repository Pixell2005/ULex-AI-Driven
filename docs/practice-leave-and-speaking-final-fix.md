# Practice leave behavior and Speaking source/task viability

## Baseline and boundaries

Branch: `backup/reading-phase16f-stable`. HEAD: `258e73b`. Substantial earlier uncommitted stabilization work was present and preserved. No reset, real provider request, live database read/write, migration, commit, push or deployment was performed in this task.

Before production edits, SHA-256 hashes for 173 production files were recorded in `practice-leave-baseline.json`. The explicit allowlist is `practice-leave-allowlist.json`. Its initial nine paths were recorded before editing. The AppShell path was added before its edit after discovering that sign-out clears Auth before a router blocker can intervene. The exact allowed production paths are:

1. `frontend/src/pages/student/Exercise.tsx`
2. `frontend/src/pages/student/GeneratePractice.tsx`
3. `frontend/src/lib/speaking-pending.ts`
4. `frontend/src/components/PracticeLeaveGuard.tsx` (new)
5. `frontend/src/components/layout/AppShell.tsx` (only import and pre-sign-out leave gate)
6. `backend/app/routes/speaking_pending.py`
7. `backend/app/services/speaking_lifecycle.py`
8. `backend/app/services/speaking_source.py`
9. `backend/app/services/speaking_generation.py`
10. `backend/app/services/speaking_viability.py` (new)

Eight existing production files changed and two were added. `practice-leave-preservation.json` records the comparison: **zero unexpected production changes; all 165 baseline files outside the allowlist unchanged**. Earlier uncommitted production modifications outside this task's scope retain their exact task-start hashes.

Frozen Reading backend modules: `reading_contract.py`, `reading_passage.py`, `reading_reason_contract.py`, `reading_reference_contract.py`, `reading_semantics.py`, `reading_suitability.py`, `reading_variety.py`. All shared backend modules outside the allowlist also remain byte-for-byte unchanged, including `openai_service.py`, `exercise_design.py`, `routes/ai.py`, `routes/evaluate.py`, `learning_review.py`, authorization, persistence and scoring. The Reading rendering/answer/submit block and `ReadingWorkspace.tsx`/CSS remain unchanged; only the shared outer leave guard applies.

Frozen Listening modules: `listening_audio.py`, `listening_delivery.py`, `listening_generation.py`, `listening_mp3.py`, `listening_narration.py`, `listening_quality.py`, `listening_semantics.py`, `listening_source.py`, and both Listening diagnostics modules. The existing frontend player and `lib/listening-audio.ts` remain unchanged. No script/source/TTS/voice/playback/scoring contract was changed.

Auth verification, Admin/Teacher workflows, Result, History, Progress, Speaking STT/media, saved-review/evaluation/score/feedback contracts, strict semantic verifier, temporary runtime identity and every Supabase file are frozen. Migrations 001-009 remain unchanged; Migration 010 was not created. AppShell's Auth operation itself is unchanged and begins only after the Exercise leave gate allows it.

## Final no-Resume product rule

An incomplete exercise stays local to its current mounted practice. Completed evaluation still navigates to Result and contributes to completed History/Progress. A Student leaving an incomplete practice sees:

> Leave this practice?
>
> Your current progress will be lost and will not be saved.

Buttons: **Stay** and **Leave Practice**.

The Exercise-scoped reusable guard uses the existing data router's blocker; the router configuration and global navigation behavior were not rewritten. Back (including browser POP), Dashboard, Practice, History, Profile, same-route exercise replacement and Try Another navigation are intercepted. Sign-out is gated before Auth is cleared, through one narrow AppShell integration. The modal has keyboard Stay/Escape, initial focus and Tab containment. Unrelated screens have no active leave policy.

Stay dismisses the dialog without unmounting or resetting answers, the Listening player, recording or transcript. Leave for Reading/Listening/Writing navigates without changing their backend behavior. Speaking waits for its authenticated abandonment acknowledgement before navigating. A safe error keeps the Student in the current Exercise on failure. A ref plus disabled controls prevents duplicate Leave calls. In-flight evaluation is allowed to finish before leaving; an attempt to leave during submission safely remains on the exercise. In-flight STT is protected by the existing backend lifecycle/STT CAS; confirmed navigation aborts the browser request and ignores late responses.

A `beforeunload` listener warns while incomplete, performs no network operation, and is disabled synchronously on successful evaluation before Result navigation. Browser warnings use browser-controlled text and require normal browser eligibility/user interaction. No asynchronous cleanup is attempted on unload.

Writing inherits only the generic UI guard. Its generation/evaluation/storage behavior is unchanged.

## Speaking abandonment and fresh start

`POST /api/ai/speaking/abandon/{session_id}` validates the UUID, Active Student role, exact owned Speaking row and authorized material, then acquires the existing owner/material lock. The shared retirement function rereads and checks exact identity, owner, material, skill and null score. Its existing compare-and-set includes owner/material/skill, score null, no abandonment marker and the observed STT receipt. It merges the versioned ABANDONED marker into existing answers, preserves transcript/STT metadata, never deletes a row and never creates a score. Already abandoned rows return idempotently; completed rows, including score zero, cannot be retired. Failed or ambiguous writes never return a successful leave acknowledgement.

The Start New endpoint now accepts `fresh: true`. This is an explicit new-start intent, not an expected pending selection. The server discovers the newest unfinished row itself, retires all same-owner/material/Speaking unfinished legacy rows using the existing CAS path, and returns a canonical replacement action. No user-facing pending/task/transcript discovery is performed. Completed and foreign rows are preserved. Repeated preparation after confirmed retirement returns the canonical action without another retirement. A replay of an already persisted action validates its exact owner/material/skill and active session instead of retiring that action's own session. Existing generation authorization still runs before PDF/provider work.

GeneratePractice opens Exercise on Start Practice; the mounted Speaking Exercise prepares its fresh action once before normal generation. This avoids duplicate preparation at selection and Exercise. The mount-local promise is shared across StrictMode and ordinary generation retries. Failed preparation prevents generation. Failed generation can retry its same authorized action. A later mount or refresh creates a new start intent and cleans stale work, so old route state does not silently resume an unfinished session.

Stopped user-facing behavior: pending choice screen, Resume Practice, Resume/Start New confirmation screen, `resume` query consumption, direct-link pending restore, automatic transcript/receipt recovery from a later visit, and later retry of an abandoned session. Old query values are ignored. Existing backend recovery helpers/endpoints and the unused old choice component remain for compatibility; no active Student Exercise/GeneratePractice flow imports or displays the choice. The ordinary current-page recording -> STT receipt -> evaluation retry is preserved. Abandoned sessions remain excluded from pending recovery and rejected by existing evaluation/STT authorization. History/Progress continue their unchanged non-null-score filtering.

## Latest real generation failure

The supplied real request `b6425026-044a-4ae2-87be-bac74f0adb66` followed successful HTTP 200 lifecycle retirement. It exhausted generation at `SPEAKING_NO_VALID_CANDIDATE`: a 127-character SPEAKING_PRACTICE region with one catalog item/27-character evidence was paired with SCENARIO_ROLEPLAY/SELF_CONTAINED and CONTEXT_PERSONAL_COMPARISON/CONTEXT_GROUNDED. Both normal provider responses were semantically rejected as UNANSWERABLE, including answerability, Speaking suitability and visible-context sufficiency checks.

This is separate from the earlier fixed Start New Content-Type 422. It is a source/task-capability mismatch, not an HTTP body error or failed provider transport. The supplied structural evidence was used with synthetic reproductions; no private source, live session or real provider response was fetched. The verifier's rejection is retained as correct; no verifier rule, boolean, threshold, required anchor, 1200-character visible-context limit or accepted verdict was weakened.

## Local viability and task compatibility

New Speaking-only `speaking_viability.py` derives bounded structural signals from the existing exact catalog: usable character count, complete catalog sentence count, catalog item count, non-question/non-instruction statement count, labelled dialogue turn count, communicative instruction presence and a rich-context boolean (at least two structural statements or two dialogue turns). These are conservative local capability signals, not semantic truth claims. No AI/embedding/search model or extra source-selection query is used; the independent verifier remains final authority.

Self modes PERSONAL_DESCRIPTION, PERSONAL_REFLECTION and OPINION remain available for eligible material. A thin complete communicative activity can therefore support a material-derived personal task. Focused complete activities as short as four words are eligible when their instruction and English/provenance checks pass; ordinary factual evidence retains its existing minimum. Exact Teacher wording/offset provenance remains unchanged.

Factual/context-heavy modes CONTEXT_EXPLANATION, CONTEXT_PERSONAL_COMPARISON and ORAL_SUMMARY require rich source structure. SCENARIO_ROLEPLAY/PROBLEM_SOLVING require rich context, except a source explicitly directing an independent scenario may support SCENARIO_ROLEPLAY. DIALOGUE_RESPONSE requires at least two labelled turns. Grammar/vocabulary regions remain productive-use themes and retain the existing rule-recall exclusions. A one-item thin practice block is not assumed sufficient for a source-factual comparison.

The server sends only locally compatible allowed_modes/preferences and whether context-grounded tasks are supported before generation. Normal schema, productive-language, evidence and context validation still run. An unsupported provider-selected source/task pairing then fails locally before task verification. A provider that ignores the bounded contract cannot force acceptance.

## Bounded source and attempt-two fallback

Source candidates still scan at most 48,000 characters, retain at most 64 complete regions, and use existing catalog/context bounds. Ranking first excludes regions incompatible with a requested mode, then applies bounded history variety and source-class priority. No longest-narrative ranking was introduced. SPEAKING_PRACTICE, DIALOGUE, NARRATIVE, GRAMMAR_COMMUNICATIVE, VOCABULARY_COMMUNICATIVE and OTHER_USABLE remain eligible when usable and compatible.

After a semantic rejection, the second attempt can switch to the next locally rich compatible candidate; otherwise it simplifies on the same source. The replacement packet prefers self-contained personal forms. Fixed hints are `USE_SIMPLER_SELF_CONTAINED_TASK` or `USE_RICHER_SOURCE_REGION`; the existing `NARROW_SOURCE_REQUIREMENT` hint remains for oversized required context. Hints contain no rejected question, source/evidence IDs, verifier explanation, exception text or private evidence. The normal new source packet necessarily supplies the selected Teacher source as untrusted input data; private data is not interpolated into failure hints.

At most **two generation calls and two task-verifier calls** remain. Invalid local candidates can consume fewer verifier calls. No third attempt, repair model, semantic search or unverified candidate acceptance exists. A structurally unsuitable material fails safely before client/provider setup. Valid fallback candidates must still pass all original local checks and the independent verifier.

## Tests and preservation evidence

| Check | Result |
| --- | --- |
| New backend lifecycle/viability/preservation tests | 27 passed |
| Speaking focused, including new tests | 480 passed |
| Reading focused | 179 passed |
| Listening focused, including local audio/MP3/TTS regressions | 156 passed |
| Writing-named regression subset | 6 passed; shared generation/review cases also run in full suite |
| New shared leave UI tests | 23 passed as part of full frontend suite |
| Fresh-start/no-Resume UI policy tests | 10 passed as part of full frontend suite |
| Full backend | 1,072 passed |
| Full frontend | 438 passed across 35 files |
| TypeScript | Passed |
| Python compile (app and tests) | Passed |
| Vite production build | Passed; existing large-chunk warning only |
| git diff --check | Passed; existing line-ending conversion warnings only |
| Production preservation | Passed: 165 frozen unchanged, zero unexpected changes |
| Live final acceptance | Not run; authorized manual plan below |


New backend tests cover fresh legacy/generated cleanup, exact-current-session leave, duplicate leave, completed/foreign protection, material/role denial, CAS/ambiguous failure, transcript preservation, fresh canonical replay, used-action context rejection, thin instruction capability, rich dialogue/narrative forms, grammar/vocabulary use, viability over history/priority, second-source fallback, exact two-pair maximum, and no-source/no-provider setup. The new preservation test checks every production path against the task-start baseline and allowlist.

New UI tests cover the leave matrix for Reading/Listening/Speaking, Back and menu destinations, Stay retaining exact state/player, successful/failed/double leave, evaluation-failed Speaking Stay/Leave, beforeunload/completion, Writing's shared guard, browser POP, sign-out gating and Escape. Older Resume UX tests were deliberately replaced by the requested no-Resume policy tests; current-page receipt and DOM-tampering tests still validate backend-only scoring authority. Existing recorder/navigation and Listening resource-release tests now confirm Leave before asserting unmount/abort/release. Reading/Listening scoring, rendering, source, TTS and result expectations were not relaxed.

Older historical preservation tests explicitly allow the newly authorized Speaking source files. Their narrow AppShell adapter strips only the two new gate lines and verifies the pre-task hash; arbitrary Auth changes still fail. The current task independently freezes every unrelated production file. No failed functional assertion was merely changed to green: initial failures were traced to intentionally removed Resume expectations, navigation now requiring confirmation, test fixture issues, or historical scope assertions. The original source/task validation order was restored so established diagnostics retain their meaning.

Test files added: `backend/tests/test_practice_leave.py` and `frontend/tests/practice-leave.test.tsx`.

Existing backend tests adjusted only for explicit preservation allowances: `test_speaking_evaluation_422.py`, `test_speaking_feedback_contract.py`, `test_speaking_feedback_schema.py`, `test_speaking_feedback_verifier.py`, `test_speaking_pending.py`, `test_speaking_score_contract.py`, and `speaking_visible_test_support.py`.

Existing frontend tests updated for the shared helper wiring and explicitly changed product behavior: `account-missing-level.test.tsx`, `phase16e1-audit.test.tsx`, `phase16e2b-generation.test.tsx`, `phase16e2c-practice.test.tsx`, `phase16f1-exercise.test.tsx`, `speaking-s1.test.tsx`, `speaking-s2-flow.test.tsx`, `speaking-visible-context.test.tsx`, `speaking-lifecycle.test.tsx`, and `speaking-pending.test.tsx`. The latter two replace old Resume acceptance assertions with fresh-start/no-Resume assertions. No existing backend functional test expectation was weakened.

Evidence files use the `practice-leave-` prefix. Focused totals are subsets of the full totals and must not be added. Mocks plus blocked HTTP transports protect backend tests; no live mutation or paid flow was used to obtain a pass.

## Remaining limits and migration conclusion

No migration is needed. Process-local owner/material serialization, bounded legacy scanning, cross-worker concurrency limits and possible partial retirement after an ambiguous database acknowledgement remain the existing architectural limits. CAS prevents silent success; no transaction-wide rollback is claimed. A safe failure can leave retirement partially applied and requires retry/reconciliation of the same action, never blind row deletion.

Structural richness cannot prove semantic sufficiency. The real provider can still reject a future task correctly; local compatibility reduces the confirmed impossible pairing without guaranteeing every provider output. Real refreshed/closed-browser cleanup and device-native warnings require manual acceptance. No live final acceptance has been performed by the agent.

Browser-native unload warning behavior depends on user activation and browser policy. Forced authentication expiry is still governed by the existing Auth protection; the guard cannot promise a safe async write after credentials have expired. Sign-out initiated through the app is explicitly gated before Auth is cleared.

The production build's existing large-chunk warning is non-blocking. Temporary runtime identity tooling remains unchanged and does not fingerprint every newly modified source file; restart the explicit checkout to load the finished code.

## Exact controlled manual acceptance plan

Final real manual acceptance is authorized after the offline checks below pass. It is not executed by this task. Do not combine this with deployment or another phase.

1. Restart the backend from this checkout and its .venv using the explicit procedure in `speaking-live-worker-identity.md`, with one worker. Refresh the frontend. Keep temporary local identity/diagnostics available; do not share credentials, tokens, transcripts or Teacher source text.
2. As the test Student, use a Reading exercise to verify Back -> Stay retains selected answers; then Back -> Leave navigates. Use Listening to verify menu -> Stay retains the same player/answers and menu -> Leave releases it. Complete a normal Reading/Listening practice when available and verify Result/History/Progress navigation has no leave dialog. These are manual live checks, not claims of new real acceptance.
3. On Speaking Start Practice, confirm there is no Resume/unfinished choice. Observe one fresh lifecycle preparation followed by one normal generation action. Stale rows are retired server-side first; the fresh task must use a compatible material region/form. Record only safe statuses/categories. Each generation action retains the two-generation/two-task-verifier maximum; if it fails, stop and report metadata rather than repeatedly spending on retries.
4. On this incomplete Speaking exercise, Back -> Stay must retain the prompt/recording. Back -> Leave must issue one abandonment POST and navigate only after success. Verify no new History/Progress entry appears. A failure must stay on Exercise with a safe error.
5. Start Speaking again once. It must create a fresh exercise rather than restore the prior task/transcript. Record/replay once, transcribe once, and evaluate once. Confirm the authoritative transcript, strict scoring/feedback, saved Result, History and Progress still work. Do not retry failed paid operations automatically. This plan normally needs two manual Speaking generation actions, one STT and one evaluation flow; additional paid attempts require a separate decision.
6. For a deliberately observed evaluation error in the same mounted exercise (only if it naturally occurs), Stay must retain Retry Evaluation; Leave must abandon the unfinished session. Do not manufacture a provider failure or manipulate live rows to test it.
7. On an incomplete practice, initiate refresh/close only far enough to observe the native warning and cancel it. Automated offline tests cover the no-unload-network rule. An actual confirmed close/refresh should later go through fresh Speaking preparation; perform an additional paid generation only when explicitly intended.
8. Confirm completed practice navigation and sign-out work without the practice warning. Do not rotate files, apply SQL, deploy, commit or push as part of acceptance. Keep diagnostics until separate cleanup authorization.

PRACTICE LEAVE + SPEAKING FINAL FIX COMPLETE — REAL ACCEPTANCE AUTHORIZED
