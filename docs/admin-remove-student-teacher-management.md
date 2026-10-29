# Admin remove membership and visible Teacher management — 29 October 2026

## Findings and change

Class detail had Add Student/listing but no Remove control. Existing Admin backend
DELETE already removes one exact (student_id,class_id) membership with authorization.
Added Remove from Class on each row with a named confirmation explaining loss of
Class/material access and preservation of the account, other memberships and History.
Cancel makes no request. Pending removal prevents repeat submit/cancel; failures
never show false success and reconcile membership with read-only reload.
Successful removal refreshes the member list, detail/card counts and eligible accounts.
Inactive enrolled Students can also be removed without deleting/changing their account.

Teacher edit/deactivate already existed behind clicking the Teacher name, which was
not sufficiently discoverable in the table. Added an explicit desktop Actions/Manage
button; mobile Manage remains available. Existing Teacher account dialog provides
Edit Profile, Deactivate Teacher and Activate Teacher with confirmation.
A visible note explains assigned Classes/materials/History remain, and Classes
can be reassigned separately. Hard deletion is not added because existing ownership
and historical references must be preserved.

No new SQL/RPC/backend change is needed. Existing authenticated Admin endpoints
are reused; no browser direct write or service-role exposure. Teacher deactivation
uses the existing supported Needs Attention status and Active-account checks.
Other statuses/schema/authorization are unchanged.

## Offline checks

- 37 frontend tests PASS: Class member UI + Admin account management.
  New tests cover removal confirm/cancel, exact membership, count reload, other
  memberships preserved, error/pending states, inactive target removal, visible
  Teacher Manage and confirmed status refresh without account deletion.
- 22 existing backend tests PASS, including unauthorized/non-Admin guards,
  exact enrollment removal, profile edits/status and safe conflict handling.
- TypeScript and Vite build PASS.
- No live removal, account edit/deactivation, Supabase write, paid API or migration.
  No server restart, commit/merge/push or original-worktree modification.

## Manual use after refresh

- Admin Classes -> open Class -> Remove from Class on the intended Student ->
  review name/Class and impact -> Confirm Removal only when the operator authorizes
  that live membership change.
- Admin Teachers -> Manage on the intended Teacher -> Edit Profile or Deactivate
  Teacher -> review confirmation. Deactivation prevents Teacher access but retains
  existing Class assignments, materials and History. Reassign Classes separately
  if another Teacher should manage them. Activate is available for restoration.
- Account deletion is intentionally not used for either flow.
- Frontend: http://localhost:8444/admin/classes and /admin/teachers.
  Existing Vite HMR serves changes; no migration or backend restart required.

## Files changed by this task

- frontend/src/pages/admin/Classes.tsx
- frontend/src/pages/admin/Teachers.tsx
- frontend/tests/admin-class-members.test.tsx
- frontend/tests/admin-accounts.test.tsx
- docs/admin-remove-student-teacher-management.md (new report)

All other uncommitted work, backend source, migration 010/011 and skill implementations
are preserved.

