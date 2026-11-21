# Generate Practice Back button

## Baseline and scope

Branch: `backup/reading-phase16f-stable`; HEAD: `258e73b`. The working tree already contained substantial uncommitted stabilization, recovery and diagnostic work. That work was preserved; no reset, commit, push, deployment, database operation, migration or real provider call was performed.

Before editing, hashes of 176 production files were recorded in `generate-back-baseline.json`, with the exact previous GeneratePractice source saved separately. The final comparison in `generate-back-preservation.json` confirms exactly one production file changed, no added/removed production files and zero unexpected production changes.

## Production change

Only `frontend/src/pages/student/GeneratePractice.tsx` changed: import `ArrowLeft` and add a simple text-style `Back` button immediately above the existing card. It uses `type="button"` and `navigate(-1)`, matching the existing Exercise control style. The destination is the actual previous history entry, normally the material/skill selection page. A direct entry has ordinary browser-history semantics; no invented fallback route was added.

The card and Start Practice control are unchanged. Generation functions, action creation, effects, dependencies, request deduplication and cancellation are unchanged. Existing mount-time UUID allocation is preserved; clicking Back creates no additional UUID/action.

## Passive navigation evidence

`frontend/tests/generate-practice-back.test.tsx` adds eight checks: Back and Start Practice for Reading, Listening, Speaking and Writing, all under StrictMode. Back returns to the prior selection entry with zero fetch, generation, lifecycle, pending, abandonment, TTS or STT calls and no additional UUID. Start Practice preserves its destination, Speaking query parameter and action/state payload. The destination is stubbed in these focused tests; existing real Exercise/navigation tests separately cover downstream behavior.

An older test in `frontend/tests/phase16e2c-practice.test.tsx` selected the first button positionally. Its initial failure was caused by the newly added Back control; the test now selects Start Practice by its visible label. Its original navigation/action assertions remain intact.

## Preservation

Reading, Listening and Speaking production files are byte-for-byte unchanged from this task's baseline. Exercise, PracticeLeaveGuard, router blocking, beforeunload and Speaking abandonment are unchanged. Backend and Supabase production hashes are unchanged, including migrations 001–009. No Migration010 was created.

Historical preservation tests were updated only through test code: `backend/tests/generate_back_test_support.py`, `backend/tests/outbound_test_support.py` and `backend/tests/test_outbound_transport.py`. They accept this exact Back button/import only after reversing those additions and comparing the complete source with the saved baseline. Other source changes still fail these checks. Existing baselines were not rewritten.

## Verification

All execution was offline. Backend runners reject real HTTP transports; focused UI APIs/fetch are mocked. Backend TTS configuration uses test-only defaults in the runner. Task-specific runners/logs preserve earlier evidence.

| Check | Result |
| --- | --- |
| GeneratePractice focused | 8 passed |
| Combined navigation, recovery, lifecycle and Back | 50 passed across 5 files |
| Practice leave/navigation (included above) | 23 passed |
| Sequential recovery (included above) | 9 passed |
| Speaking lifecycle/pending (included above) | 10 passed |
| Reading backend focused | 179 passed |
| Listening backend focused | 156 passed |
| Speaking backend focused | 480 passed |
| Full backend | 1,100 passed |
| Full frontend final rerun | 455 passed across 37 files |
| TypeScript | Passed |
| Python compile | Passed |
| Production build | Passed; existing large-chunk warning |
| git diff --check | Passed |
| Production hash preservation | 176 files checked; only GeneratePractice changed |

Focused counts overlap full suites and must not be summed. The initial full frontend run had 454 passes and one positional-selector failure described above; the complete rerun passed after that test-only correction. No final failures or skips were reported.

Evidence: `generate-back-focused-frontend-run.txt`, `generate-back-reading-run.txt`, `generate-back-listening-run.txt`, `generate-back-speaking-run.txt`, `generate-back-backend-run.txt`, `generate-back-frontend-final-run.txt`, `generate-back-typescript-run.txt`, `generate-back-compile-run.txt`, `generate-back-build-run.txt`, `generate-back-diff-run.txt`, and `generate-back-preservation.json`.

Manual UI check remains: select a material/skill, inspect Back above Ready to start, then click it to return to selection. No Start Practice/provider action is needed for that check.

GENERATE PRACTICE BACK BUTTON COMPLETE — SAFE FOR MANUAL UI CHECK
