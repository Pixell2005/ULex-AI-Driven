# ULex focused Admin Account Management

Implemented on `development`, 2026-10-06. Changes are uncommitted and undeployed. No Phase 16F.3 or Phase 17 work was started.

## Baseline and scope

HEAD remains `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. The working tree already contained the uncommitted Phase 16F.2 implementation at the start of this request; those changes were preserved. This report lists this request's changes separately from that inherited work. No commit, push, merge, live account mutation, invitation or reset email was performed.

## Audit and requested outcomes

1. **Previous gaps:** Students/StudentDetail displayed real profiles, classes and completed-session statistics, but StudentDetail's Edit and Deactivate controls were disabled. Teachers listed real accounts and already supported trusted create-and-invite, but lacked subsequent account-management controls. Admin Profile remains read-only. Classes already supported class creation/name editing/Teacher assignment, but offered no individual Student membership management. Levels were informational. Registration approval already used the trusted Edge workflow with begin/complete reconciliation and paginated Auth lookup; Recommendations already used the atomic backend/SQL review flow. These working flows were preserved.

2. **Exact files changed:** listed below. Existing Phase 16F.2 changes are not presented as new account-management work.

3. **Student fields:** name, NIM (`nim`) and optional phone. Name is required and trimmed, max 120 characters; supplied NIM must be nonempty and at most 50 characters; phone is optional, at most 40 characters and restricted to normal phone characters. PostgreSQL's existing unique NIM constraint remains authoritative, including races, and conflicts return 409. No columns were invented.

4. **Teacher fields:** name and optional phone only. Supplying NIM for a Teacher is rejected. Taught classes are available in the Teacher account panel; this panel does not reassign ownership. Existing Teacher creation/invitation remains unchanged.

5. **Initial CEFR:** StudentDetail offers Set Initial Level only when cefr_level is NULL. The Admin explicitly chooses A1/A2/B1/B2/C1/C2 and confirms. The backend checks Active Admin, valid UUID, existing Student target and NULL current level. One PostgREST PATCH filters `id`, `role=student` and `cefr_level=is.null`, and confirms exactly one returned matching profile. A concurrent or stale assignment returning no row fails with 409. No two-write level operation or migration is required.

6. **Existing-level protection:** initial assignment rejects any already assigned CEFR. Ordinary profile editing forbids cefr_level and other unknown properties. Existing level changes remain in Recommendation review. Tests show NULL → B1, refreshed UI displaying B1, subsequent B2 assignment rejected, invalid levels rejected and Teacher/Admin targets rejected.

7. **Class management:** StudentDetail shows all existing memberships. The composite class_students key permits multiple memberships; the UI preserves that model. Admin can assign an Active class or explicitly remove an individual enrollment, with confirmations. Each action is one database statement and validates the Student target. Duplicates are rejected by the existing composite key; full/unavailable classes fail safely. Adding a class never automatically removes an existing membership. Removing enrollment preserves the account, sessions, registrations and analytics, while removing authorization to that class's materials. There is no compound “move” transaction: to change membership safely, assign the destination first, then explicitly remove the old membership after confirmation. A failed destination assignment retains all old memberships.

8. **Student status:** Deactivate uses the actual supported value `Needs Attention`; Activate uses `Active`. No unsupported `Inactive` value or schema change was added. The UI displays the real status. Conditional status updates detect a stale status. Existing Active-profile checks reject protected use while deactivated and permit it when Active again. History is never deleted.

9. **Teacher status:** the same soft status transitions and authorization checks apply. Existing taught-class ownership and materials remain untouched. Existing JWTs are not forcibly revoked; protected operations recheck Active profile/RLS. Cached UI data is not retroactively erased.

10. **Password reset:** Send Password Reset requires confirmation and an Active Admin backend request. The backend loads the role-validated target and fetches its canonical Auth identity by ID. Profile/Auth emails must match, otherwise no reset is requested. It calls provider-managed `/auth/v1/recover` with the canonical email and the configured, allowed frontend origin's `/reset-password` URL. No password, recovery URL, token, password hash or Auth metadata is returned. Success is neutral: “Password reset requested. If eligible, the account holder will receive recovery instructions.” No real delivery was needed for automated acceptance.

11. **Email/Auth consistency:** email is read-only. Profile editing never updates profiles.email or Auth email independently. Normal display names remain profile-owned. Reset requests refuse a divergent profile/Auth identity rather than sending to an unverified address. No new identity synchronization workflow was introduced.

12. **Role escalation:** no role selector and no role-change endpoint. Payloads forbid role, status, email, cefr_level and unknown properties in ordinary profile edits. Only Student/Teacher route roles are accepted; target role must match. Student → Teacher/Admin and Teacher → Student/Admin transitions are outside this feature.

13. **Authorization:** all writes reuse existing `require_admin`, which validates Supabase JWT through get_current_user and checks the canonical Active profile before accepting Admin role. Student, Teacher, anonymous and inactive Admin requests fail. Writes use server-only credentials after the gate; profiles RLS/grants are unchanged. Target checks precede privileged operations. Database/provider error bodies are not exposed by the new transport helper; ambiguous writes report “not confirmed” and require reloading rather than automatic retries.

14. **Missing-level Student UX:** Exercise no longer invents a B1 frontend fallback. A known missing level blocks generation and shows: “Your English level has not been assigned yet. Please contact your administrator before starting practice.” Back to Practice returns to the practice page. The exact existing missing-CEFR backend 409 is mapped to this message for stale frontend state. Unrelated 409 failures are left intact. The backend's authoritative missing-level rejection is unchanged.

15. **Recommendation regression:** PASS. Profile editing cannot change CEFR; initial-level assignment cannot overwrite a set level. Existing Pending → Admin approval → atomic CEFR update remains covered by the full frontend/backend suites and isolated PostgreSQL checks, including stale-level and second-write rollback protection.

16. **Class capacity regression:** PASS. The Phase 16E.2B capacity trigger remains unchanged and executes for the new server-side inserts. Real isolated PostgreSQL tests cover valid enrollment, duplicate-key denial, full-class rejection, explicit removal and successful addition after a slot is freed. Existing memberships are retained when a new enrollment fails.

17. **Frontend:** 198 PASS, 0 FAIL, 0 SKIPPED across 17 files. This request adds 22 cases: 13 account component/page tests, three missing-level cases and six authenticated account-client cases. Tests cover profile payloads, Student/Teacher views, initial level and reload, status confirmation, provider-reset UI, failed actions and preserving enrollments. Existing Phase 16E/16F, Edge workflow and StrictMode tests still pass.

18. **Backend:** 132 PASS, 0 FAIL, 0 SKIPPED, including 20 new account-management cases. Tests cover valid edits, forbidden payloads, role mismatch/missing targets, atomic filters, stale writes, status/Active guards, every account write's role gate, anonymous rejection, reset identity consistency, reset transport and class constraints. Isolated PostgreSQL: 32 PASS, 0 FAIL, 1 SKIPPED. The three new SQL cases verify NULL-only level assignment, NIM uniqueness and individual enrollment constraints against real migrations 001–005. The SQL skip is true simultaneous multi-connection contention; PGlite is single-connection. Conditional no-match behavior is tested, but no parallel live requests were issued.

19. **TypeScript/build:** PASS (`npm exec tsc -- --noEmit`, `npm run build`). Python compile PASS (`compileall -q app tests`). `git diff --check` PASS. Existing Vite native-config compatibility and large-bundle warnings remain non-blocking.

20. **Schema/migrations/security:** no database changes or migrations. Migrations 001–005, RLS, Storage policies, JWT/Active-role helpers, route guards, private extraction, password-recovery pages, registration approval and Teacher creation are unchanged. Fresh isolated SQL checks retain all-five answer-key denial and direct browser material/payment-proof denial. This is offline regression evidence, not a new live-project security audit.

21. **Remaining limitations:** actual provider email delivery and live account mutations were SKIPPED. Password recovery still depends on the frontend recovery URL being in Supabase's redirect allow-list and the application origin being in backend CORS configuration. No hard-delete, role editing, email editing, Auth-user banning, forced sign-out or compound class-move operation was added. Deactivation uses `Needs Attention` because that is the existing schema-supported non-Active status. Admin self-profile editing remains outside this Student/Teacher account feature. Existing Teacher/Class pages' unrelated functionality was not redesigned.

## API surface

All routes are under the existing `/api/admin` router:

| Method | Route | Purpose |
|---|---|---|
| PATCH | `/accounts/{student\|teacher}/{id}` | Allowed profile fields only |
| POST | `/accounts/student/{id}/initial-level` | NULL-only initial CEFR |
| POST | `/accounts/{student\|teacher}/{id}/status` | Active / Needs Attention |
| POST | `/accounts/{student\|teacher}/{id}/password-reset` | Canonical provider recovery |
| PUT | `/accounts/student/{id}/classes/{class_id}` | Individual membership addition |
| DELETE | `/accounts/student/{id}/classes/{class_id}` | Individual membership removal |

IDs are used internally for authorized requests; UI account details do not display Auth UUIDs or internal security metadata.

## Exact files changed for this request

Modified (some also contain inherited Phase 16F.2 edits):

- `backend/app/routes/admin.py`
- `frontend/src/lib/backend.ts` — adds account client helpers alongside the preserved review helpers
- `frontend/src/pages/admin/StudentDetail.tsx`
- `frontend/src/pages/admin/Teachers.tsx`
- `frontend/src/pages/student/Exercise.tsx` — missing-level UX alongside preserved Phase 16F.2 submission changes
- `frontend/tests/backend-client.test.tsx` — six additional account API cases

Added:

- `backend/app/services/account_management.py`
- `backend/tests/test_admin_accounts.py`
- `backend/tests/admin_accounts_sql.mjs`
- `frontend/src/components/admin/AccountManagement.tsx`
- `frontend/tests/admin-accounts.test.tsx`
- `frontend/tests/account-missing-level.test.tsx`
- `docs/admin-accounts-sql-evidence.json`
- `docs/admin-account-management-report.md`

## Reproduce and manually review

Frontend directory: `npm test -- --maxWorkers=2`, `npm exec tsc -- --noEmit`, `npm run build`.

Backend directory: `.venv/Scripts/python.exe -m unittest discover -s tests`, `.venv/Scripts/python.exe -m compileall -q app tests`.

Repository root: `node backend/tests/admin_accounts_sql.mjs`, `git diff --check`. SQL uses the already available isolated PGlite runtime and does not apply anything to Supabase.

For later manual acceptance with disposable accounts: StudentDetail → Edit Profile; choose and confirm initial CEFR; verify refresh and absence of overwrite controls; confirm status transitions; add a class before explicitly removing any old membership; Teachers → select the Teacher → inspect taught classes and manage profile/status. Request a provider reset only when actual delivery is intended. No manual live test was executed in this turn.

The focused implementation is complete with all automated checks passing. Changes remain for manual review; work stops here.
