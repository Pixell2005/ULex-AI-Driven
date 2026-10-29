# Admin Class Management fix — 29 October 2026

Worktree: D:/daniel/Semester 7/Skripsi 2/ULex-dynamic-chapters
Branch: feature/ulex-dynamic-chapters

## Root cause

Admin Classes queried class_students(count), but the Class detail had no membership/
profile query. It rendered only a sentence redirecting Student details to registration
approval. Add Student had a permanent disabled attribute and no click handler.
These were unfinished UI behavior, not demonstrated production enrollment/RLS failure.

## Minimal implementation

- New loadClassMembers helper reads actual class_students for the selected Class and
  actual Student profiles (id/name/email/role/status) through existing Admin JWT/RLS.
  Existing readAdminRows pagination prevents silent truncation beyond one result page.
  Missing member profiles or database errors produce an explicit error, not empty data.
- Class detail displays all enrolled Students, including inactive existing members,
  with name/email/status. Actual loaded membership count updates detail AND Class cards.
- Add Student opens a searchable, responsive selection dialog. Only existing Active
  Student accounts not already in this Class are eligible. Membership in another Class
  does not prevent addition: the existing schema supports multiple memberships.
- Confirm uses the existing authenticated backend PUT endpoint:
  /api/admin/accounts/student/{student_id}/classes/{class_id}
  No browser direct enrollment insert or service-role key.
- Backend retains Active Admin authorization and target role/Class checks and now
  rejects inactive Student targets. Existing class_students primary key prevents
  duplicates; existing migration 005 capacity trigger serializes enrollment using
  the Class row lock. No RLS weakening or new RPC/SQL migration is needed.
- Reload membership after confirmed enrollment; derive counts from that same data.
  Failed/ambiguous requests never show success and trigger read-only reconciliation
  before retry. Concurrent duplicate/full-Class conflicts remain controlled errors.
- Explicit loading, true empty, full Class, no eligible accounts, search, success,
  retry and error states. Pending mutation disables confirm/cancel and duplicate submit.
- Existing Class creation, Teacher assignment, Dynamic Chapters 010/011 and material/
  exercise/History/CEFR behavior remain unchanged.

Production source uses real Supabase queries. Mocks are test-only.

## Focused offline results

- 22 frontend tests PASS: 13 new Class UI/helper tests + 9 existing Admin data tests.
  Includes names/emails/status, eligible filtering, actual list/card count refresh,
  empty/full, RLS/database failure/retry, duplicate/capacity error, pending submit,
  missing profile, inactive existing member and 501-row pagination.
- 22 backend Admin account tests PASS, including newly added inactive-target and
  wrong-role enrollment negatives; existing anonymous/non-Admin guards, exact
  membership confirmation, class state and duplicate/capacity conflict tests.
- Backend runner blocked external transports; EXTERNAL_NETWORK_ATTEMPTS=0.
- TypeScript and Vite build PASS.
- No broad regression, paid call, live Supabase query/write or migration execution.

Logs: .local-tests/admin-class/.
Capacity concurrency is implemented by existing 005, not a new in-memory UI count.
These focused tests cover the UI/full-Class state and backend conflict contract;
they do not claim a new production write or independent deployed trigger attestation.

## Runtime and live boundary

Frontend Vite HMR serves the changes at http://localhost:8444/admin/classes.
Only the Dynamic backend listener on 8001 was provenance-checked against its
worktree observer and restarted to load the new Active Student validation.
The main ULex backend/frontend were not stopped/restarted.

No new migration is required. Existing Admin SELECT policies on profiles/classes/
class_students, class_students unique key and the existing 005 capacity trigger
must remain deployed; do not grant browser membership writes as a workaround.

Live enrollment was NOT executed by the agent. Manual procedure:
1. Login normally as an Active Admin on localhost:8444.
2. Open Classes and a Class that currently shows 1 Student; verify actual name,
   email/status and count. An empty Class must show No students enrolled yet.
3. Open Add Student; verify already-enrolled/inactive/non-Student accounts are absent.
   Search an existing eligible account and cancel first (no write).
4. Only with operator authorization to modify live membership, confirm one addition.
   Verify the member list, detail count and card count all update and persist on refresh.
5. Verify the added Student sees the Class/its Dynamic Chapters under normal login.
   No Generation/Evaluation is necessary.
6. Full Class must disable Add Student with Class is full. Duplicate/concurrent/full
   errors must show a failure and reconcile the member list, never pretend success.

## Exact files changed in this task

- frontend/src/pages/admin/Classes.tsx
- frontend/src/lib/admin-class-members.ts (new)
- frontend/tests/admin-class-members.test.tsx (new)
- backend/app/routes/admin.py
- backend/tests/test_admin_accounts.py
- docs/admin-class-enrollment-fix.md (this report)

All other uncommitted work, migrations 010/011, four exercise skills, original
worktree and Git branch/HEAD/index state are preserved. No commit/merge/push.

