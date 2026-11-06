# Account validation and optional-Class approval

Status: **READY FOR MIGRATION REVIEW; NOT READY FOR LIVE EXECUTION**, not deployed. See the latest follow-up below. Scope: Registration, Admin approval,
Teacher creation and the existing Admin profile editor. AI validators unchanged.

## Contracts

- NIM is intentionally flexible per operator clarification: required text,
  maximum 50 characters, contains a letter/number, no control characters.
  `4413` is accepted; no invented institutional length or prefix.
- Name: trim for storage, letters required, mononyms allowed, maximum 120.
- Email: ordinary email syntax, any valid domain, canonical lowercase on creation.
  Quoted/internationalized local parts are not supported by this pragmatic form.
- Indonesian phone: plausible mobile/geographic shape, local `0` or `+62`, optional
  presentation separators. Remove separators only; retain the submitted prefix.
  Required on new Student registration; optional on Teacher/profile edits according
  to the existing nullable contract. This does not verify phone ownership.
- Payment proof: JPEG/PNG/WebP, 1 byte–5 MiB, matching header at intake. The Admin
  must see the loaded receipt and explicitly confirm reviewing amount/date/recipient.
  File headers are not a full image decoder and do not establish payment authenticity.

## Why server/SQL work is necessary

The previous public form wrote Storage and registrations directly, and Continue
ignored validity. Field restrictions in React alone could be bypassed. The new
`submit-registration` public Edge Function accepts only Pending registration fields,
streams a bounded multipart body and creates its service client only after validation.
The service key remains server-side; the browser imports only pure validation code.

Existing migration 005 makes provisioning.assigned_class_id NOT NULL and its RPCs
require a Class. The draft permits NULL through both RPCs without fake enrollment;
existing Class capacity, Admin authorization, stable nonce, reconciliation and atomic
profile/enrollment/status completion remain. A no-Class Student receives no enrollment;
existing membership authorization remains in force.

Teacher input is validated before invitation, including duplicate profile/Auth checks.
Invalid input does not send an invitation. A later database/network failure after a
valid invitation still cannot recall mail; the existing cleanup/reconciliation behavior
is preserved, not represented as cross-service atomicity.

## Deployment prerequisites — no deployment authorized by this document

1. Review `docs/proposals/account-registration-validation.draft.sql`. It has an
   unconditional NONDEPLOYABLE guard. Do not paste it directly into production.
2. Read-only deployed review must confirm actual 005 RPC bodies, grants/owner,
   table columns, current triggers/policies, payment Storage metadata, and aggregate
   historical duplicate/invalid identity counts. Do not dump personal records.
   Local PostgreSQL tests use PG18 / UTF8 / C; production locale/Unicode behavior
   and actual deployed bodies are not certified by those tests.
3. Approve a separately numbered migration after review. No historical migration
   was edited. Existing rows are not backfilled, deleted or reassigned. Invalid
   pending legacy contact/proof data may need explicit Admin reconciliation before
   invitation; do not silently rewrite it. Duplicate legacy identities may also
   block contact edits under the proposed trigger and need a reviewed policy.
4. Deploy new public `submit-registration` with gateway JWT verification disabled
   **only for that public Pending-only function**. Keep normal JWT verification and
   active Admin authorization on create-teacher/approve-registration. Retain server
   secrets; no service key in browser code. No .env change is required by this patch.
5. Coordinate SQL, Edge Functions and frontend rollout in a maintenance window.
   New frontend depends on the new intake endpoint. New nullable approval depends
   on reviewed SQL. Old browsers' direct insert/upload will be denied after the
   restrictive policies take effect; require page refresh and clear communication.
6. Test synthetic accounts only after separate write/invitation authorization. Verify
   registration Pending, manual payment review, both Class choices, and no-Class
   Student denial for Class materials until explicit enrollment.

Rollback must retain completed no-Class Students and History. Do not restore NOT NULL
while NULL journal rows exist, or blindly restore old Class-required RPCs while new
UI/Edge workers remain. Stop new intake/approval during coordinated rollback; preserve
journal nonces and uploaded proofs. Review any new profiles under legacy rules first.
A public intake can still be abused for spam; gateway rate limits/abuse controls and
orphan-proof cleanup need operational review. This patch does not claim CAPTCHA,
malware scanning, payment verification, or invitation exactly-once semantics.

Offline evidence and exact changed-file list:
`.local-tests/account-validation-20261103/report.md`.


## Follow-up production compatibility review — 2026-11-03

Current verdict: **BLOCKED for final migration**, pending the focused items below.
This supersedes the earlier broad READY FOR REVIEW label for deployment preparation.

Operator-provided production evidence confirms nullable registrations Class with
ON DELETE SET NULL, NOT NULL journal Class with ON DELETE RESTRICT, and Class-required
SECURITY DEFINER / empty-search_path approval functions. Status enums match local005.
Three Approved+payment Pending records, three Pending without Class, and one Rejected
all with payment Pending are reported. The bucket has no MIME/size caps yet. These
are user-provided live observations; no Supabase connection was made in this review.

- Corrected draft: completion preserves payment_status. Manual receipt review in the
  UI/Edge is not a database payment confirmation event. Existing Approved+Pending
  records must stay unchanged; no backfill or standalone payment update was added.
- Approval keeps auth.uid()/Active Admin checks in both RPCs, row locks, stable nonce,
  identity/Class checks and guarded repeat completion. NULL Class skips only Class
  selection/enrollment, not authorization or profile validation. Changing Class on an
  existing journal attempt still requires reconciliation. The journal FK is retained;
  only its NOT NULL is proposed for removal.
- Proof locator mismatch: SQL strips a Storage prefix from ANY HTTP(S) origin, while
  the backend only accepts configured Supabase origin. SQL metadata lookup is local
  and does not fetch the supplied URL, so this is not demonstrated SSRF. It still is
  an inconsistent reference contract. Final SQL needs a reviewed trusted-origin rule
  plus aggregate legacy locator/MIME/size compatibility checks. Do not reject all old
  URLs or hardcode an unverified project URL to force compatibility.
- Contact/identity triggers add restrictions beyond nullable-Class approval. Approval
  revalidates old Pending phone/proof data although these were historically nullable.
  Existing Pending validity and actual Storage metadata are not supplied. Confirm
  aggregate compatibility before final migration; never silently rewrite old records.
- Browser registration/upload RLS policies are restrictive INSERT checks, not grants.
  Verify actual deployed table ACLs and UPDATE/DELETE policies before deployment;
  existing broad grants cannot be assumed safe from the supplied schema evidence.
  Public intake uses server service_role, new random proof path, bounded multipart,
  size/MIME/header checks and Pending-only whitelist. It is not rate-limited in source
  and has no CAPTCHA, input deadline or durable public idempotency. A 5 MiB per-request
  bound does not bound request frequency, slow uploads or total Storage usage. Confirm
  gateway/application abuse controls before exposing it with JWT verification disabled.
- SQL name/NIM POSIX classification depends on locale, whereas browser/Edge use Unicode
  classes. PG18 C tests do not establish production Unicode parity. Confirm deployed
  locale behavior for legitimate non-ASCII names. No AI validator changes are involved.

Actual deployed full function definitions/ACL/owners/triggers/policies were not supplied
in this follow-up; comparisons use local005 plus the confirmed production properties.
Do not claim byte-for-byte deployed equivalence or a completed RLS/ACL production audit.

Focused evidence: `.local-tests/account-approval-review-20261103/report.md`.


## Latest Pending remediation review — 2026-11-03

This section supersedes the preceding unresolved origin/Unicode review findings.
Operator production evidence now establishes name/NIM3of3, email2of3, phone0of3 valid
(all three non-empty but malformed), one missing proof reference, zero profile identity
conflicts. Production accepts 李明, Élodie and Niña. These examples resolve the earlier
C-locale-only concern; no ASCII restriction or change to the name policy was needed.
They do not prove all Unicode codepoint/whitespace behavior equivalent across locales.

The origin defect is corrected in draft: a private, single verified backend origin pin
controls URL acceptance; raw safe paths and legitimate same-origin old URL forms remain.
URL paths decode once, then validate the same safe path contract as the backend; no
stored reference is rewritten. Missing pin fails closed and the draft requires explicit
configuration before any real execution, in addition to the NONDEPLOYABLE exception.
The private origin configuration is not supplied by a client, JWT or request headers.
Only MIME/size/object existence determines proof eligibility after safe path resolution;
there is no artificial UUID filename requirement on legitimate legacy proof objects.

The Admin page now gives field-specific corrections and only displays allowlisted SQL
issue codes via Edge. Invalid contact/proof blocks before nonce creation/invitation.
A new rejection trigger prevents abandoning any started provisioning journal and the
UI explains reconciliation. Approval still does not change payment_status.

For these three records, use verified contact plus explicit reject/resubmit AFTER
separate authorization and Auth/provisioning checks. Do not guess phone/email, silently
change old applications, reuse somebody else's receipt, or clear a nonce. No in-place
editor is claimed. Details and SELECT-only checks:
`docs/proposals/pending-registration-remediation.README.md`.

Current decision: READY FOR MIGRATION REVIEW, not permission to deploy. Before execution,
verify the exact origin pin, current ACL/RLS/owner, the two existing proof objects'
metadata, Auth/provisioning counts and public intake abuse controls. Retain historical
Approved+Pending and all old records. Test evidence:
`.local-tests/account-pending-remediation-20261103/report.md`.


## Security follow-up — 2026-11-04

See `docs/proposals/account-registration-security.README.md` for the current review.
Confirmed excessive registration ACL and anonymous proof DELETE are addressed in the
NONDEPLOYABLE draft with table/column revokes and restrictive row/bucket policies.
The origin pin now matches actual local backend/frontend configuration, not a fixture.
The new public intake has a default-OFF gate. Shared rate limiting/quotas/challenge/
deadline/idempotency remain a deployment prerequisite DESIGN, not an implemented
security claim. Existing applicants/Approved rows are not rewritten. Keep rollout in
maintenance and never roll back to unsafe anonymous permissions.
