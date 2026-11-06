# Optional-Class approval: standalone precheck release (2026-11-04)

Decision: **READY for explicit approval of the guarded draft**, not permission to execute.
One forward SQL file: `optional-class-approval.minimum.draft.sql`, still NONDEPLOYABLE.
No public intake/security migration or activation is needed.

## Resolved blocker

Both public RPCs validate stored contact/proof eligibility in SQL. begin locks the
registration, inspects any existing journal without writing, then validates BEFORE
Class checks and INSERT. Invalid new attempts raise23514 with allowlisted correction
codes, create no journal/profile/Auth user and never reach Edge Auth lookup/invitation.
Existing invalid journals raise reconciliation codes and retain their nonce/identity.
Complete repeats validation before profile/enrollment writes for Pending attempts;
completed idempotent recovery is checked first and remains compatible with old records.

The one forward draft contains only:
- Existing journal Class nullability change; FK RESTRICT retained.
- Two NULL-safe approval RPCs, same signatures/owner/ACL/SECURITY DEFINER/empty search_path.
- Approval-private text/proof validation helpers and a single trusted origin pin.
  No public validator helper, global contact trigger, upload/delete policy, account data
  edit, new registration endpoint, rate limiter or payment-status change.

Private helpers copy the previously reviewed contact/proof policy used by the large
proposal but do not depend on that proposal's schema/functions. NIM remains required
basic text max50;4413 and multiple formats accepted. Unicode names retained. Phone and
email rules match existing shared validators on the tested valid/invalid fixtures.
SQL uses database locale classes; ICU English tests are not universal Unicode parity.
No new lexical gates or silent contact normalization/storage rewrite.

Proof eligibility means trusted-origin/safe path, object existence, JPEG/PNG/WebP MIME
and non-empty size metadata (1 byte–5 MiB). It does not establish genuine payment or decode image bytes. UI still
requires visible image/manual review and Edge payment_reviewed=true. payment_status is
never automatically Confirmed. Known anonymous deletion can still remove a proof AFTER
begin; complete then fails closed/reconciles. Those separately known ACL/Storage risks
are not represented as solved by this approval-only release.

## Production baseline and owner guard

Archived read-only `docs/phase16e2b-live-catalog-evidence.json` records both deployed RPC
bodies matching005, with hashes, argument names/types, definer/search_path and execute
ACL. Local005 normalized body hashes independently match those recorded values. The
same metadata is recorded in phase16e3 live catalog evidence. Recent user observations
still confirm Class-required RPCs; no new live query was made.

The forward draft aborts BEFORE DDL on source/signature/execute/security drift. It also
requires migration current_user == existing function owner, usable Storage metadata
SELECT/schema access and provable owner/BYPASSRLS capability. It does not guess an owner
name, reassign ownership or grant browser access to metadata. The archived JSON does
not record the owner NAME, and is not a fresh production attestation. If deployed owner,
body or ACL differs, STOP and review actual definitions; do not remove the guard to force
execution. Extra/custom RLS access configurations may need explicit owner review.

The pin matches existing LOCAL backend Settings configuration (hash evidence only), not
a fixture hostname. Verify deployed backend/project origin before execution; current
runtime configuration is not attested. New private schema must stay outside Data API
exposure and have no browser/service-role direct grants. Its creator must own both RPCs.

## Frontend/Edge deployment closure

The current approval page/Edge use the same RPC arguments and safe correction issue
codes, including PROVISIONING_RECONCILIATION_REQUIRED. Only these component paths are
needed (fresh hashes in .local-tests/approval-precheck-20261104/component-manifest.json):
- frontend/src/pages/admin/RegistrationDetail.tsx
- frontend/src/lib/account-validation.ts
- supabase/functions/approve-registration/index.ts
- supabase/functions/_shared/registration-approval.ts
- supabase/functions/_shared/registration-issues.ts
- supabase/functions/_shared/account-validation.ts
- supabase/functions/_shared/auth-users.ts

No submit-registration deployment or REGISTRATION_INTAKE_ENABLED change. Do not deploy
unrelated Register/Teacher/profile files from the current uncommitted tree. Build these
approval changes over an identified deployed frontend baseline; local HEAD is not proof
of that release. The backend proof signed-URL route already exists and must remain
available to active Admin. Native deployed Edge/browser versions remain unverified.

Old UI lacks the manual-review flag and will fail against current Edge. New Edge/UI
against old SQL still fails NULL Class before invitation. SQL must land first during
an approval/rejection maintenance window, then matching Edge/UI and browser refresh.

## Three invalid Pending

They remain blocked by design: three bad phones, one bad email, one missing receipt.
No new journals or automatic repair, rejection, invitation or approval. Confirm contact
and proof with applicants; handle explicit correction/resubmission separately. Existing
journals must reconcile rather than be erased. No invalid-data exception is introduced.
This precheck closes the direct-RPC nonce side effect reported in the prior review.

## Deployment review order

1. Save actual deployed functions/metadata and compare archived baseline/guard; confirm
   migration role/owner, Storage metadata capability, origin pin and schema-name absence.
2. Freeze approval/rejection/invitation activity. Keep public intake gate closed and
   do not apply the large registration/security draft as an implicit dependency.
3. After separate authorization, finalize the numbered forward migration from this
   guarded draft, retaining drift/owner guards. No backfill or existing application edit.
4. Deploy matching approval Edge/shared modules and approval-only frontend; refresh
   Admin. Verify read-only list/proof access, function metadata and non-Admin denial.
5. Only after explicit write/invitation approval, test one VERIFIED VALID application
   without Class; verify Active profile, zero enrollment and material denial. The three
   currently invalid applications are not candidates. No paid AI operation is needed.

## Rollback

`optional-class-approval.rollback.draft.sql` remains NONDEPLOYABLE. It disables NULL-Class
behavior but RETAINS the new validation/private helpers. With zero NULL journals, it
restores Class-required guarded RPCs and NOT NULL atomically. It deliberately does not
restore unvalidated005 bodies. Forward initial-baseline guard prevents blind reapply;
re-enable via a separately reviewed forward patch on the validated current bodies.

Any NULL journal (pending or completed) => rollback aborts BEFORE function replacement.
Keep NULL-aware SQL and records; use compatible UI maintenance rollback/fix forward.
Never delete a journal, fabricate Class membership, change transcript/History or remove
validation to fit old code. A sent invitation cannot be recalled by database rollback.
Private helpers are not dropped by rollback.

Focused evidence: .local-tests/approval-precheck-20261104/report.md.


## Final cleanup review

One duplicate account_phone_valid definition was removed; the remaining body is
unchanged. Every function signature is now defined once. Pre-DDL RPC/owner/ACL/
search_path/Storage capability guards and NONDEPLOYABLE remain intact. The origin pin
is compared offline to the local backend Settings before approval; SQL cannot attest
a remote worker's environment. Confirm the production origin during pre-execution
review, not after DDL. No claim of a fresh production runtime check.
Latest evidence: `.local-tests/approval-final-cleanup-20261104/report.md`.
