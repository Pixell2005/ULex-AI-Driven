# Account registration security — final offline review (2026-11-04)

Status: READY FOR SECURITY MIGRATION REVIEW; PUBLIC INTAKE ACTIVATION BLOCKED.
No production migration/deployment is authorized. Draft remains NONDEPLOYABLE.

## Confirmed production observations supplied by operator

Two existing receipt references have trusted origin and candidate Storage objects with
valid MIME/size. Bucket is private but uncapped. Pending3 has no provisioning/Auth
conflict; all three phones invalid, one email invalid and one receipt reference missing.
Registrations browser roles have TRUNCATE/TRIGGER/REFERENCES/MAINTAIN; Storage has
anonymous payment-proof DELETE; legacy direct registration INSERT remains allowed.
These are user-provided findings, not live queries made by this task.

## Minimum draft hardening

- Revoke registrations table AND column ACLs from PUBLIC/anon/authenticated. Retain
  authenticated SELECT and UPDATE(status,reject_reason) only, both constrained by
  restrictive Active-Admin policies. Existing Admin list/detail/rejection survives;
  approval transaction is SECURITY DEFINER, so its private completion remains intact.
  Direct browser contact/payment/Class overwrites, INSERT, DELETE and dangerous
  non-row privileges are removed. No new direct payment-confirmation feature.
- Strip TRUNCATE/REFERENCES/TRIGGER/MAINTAIN on Storage objects/buckets, plus column
  REFERENCES. Restrictive policies deny browser read/upload/update/delete of proof
  objects, even with an old permissive anonymous DELETE policy. Protect proof bucket
  configuration against browser INSERT/UPDATE/DELETE too; retain other-bucket flows.
  Keep the bucket private and cap future files at5MiB JPEG/PNG/WebP. Do not delete old
  policies blindly or rewrite existing receipt objects.
- Trusted server role explicitly retains only the newly needed registration SELECT/
  INSERT and Storage SELECT/INSERT/DELETE/schema usage. Existing direct role grants
  otherwise stay in place. The service key never enters frontend code. Server orphan
  cleanup and Admin signed URL route can still access private proof objects.
- Assert effective privileges after revokes, including inherited grants and unexpected
  role BYPASSRLS/superuser. Abort transaction if unsafe inherited access remains; do
  not silently strip an unrelated parent role's rights. Actual deployed owner/membership
  compatibility still needs review before execution.
- REGISTRATION_INTAKE_ENABLED must be literal true to open the new public endpoint.
  Default/missing/false fails503 before body processing, client creation or Storage.
  This is a maintenance gate, NOT rate limiting. No environment file was changed.

## Origin pin evidence

The draft now contains the origin resolved from the actual local backend Settings
object using its existing .env, with exact match to the existing frontend .env origin.
Only scheme://authority is pinned; no API key/password/JWT is inserted or printed.
Evidence stores SHA256 only in .local-tests/account-security-20261104/origin-configuration.json.
This proves local configured origin, not an active-worker attestation or deployed Edge
configuration. Before execution, operator must compare the deployed Edge/backend
SUPABASE_URL origin to this pin. The SQL NONDEPLOYABLE exception is still unconditional.
Offline SQL tests replace the real pin ONLY in an isolated execution copy with a fake
fixture origin. No real project URL is fetched or shown in test output.

## Abuse controls required BEFORE enabling public intake

The following is a concrete DESIGN, not an implemented limiter. No per-process counter
can establish protection across Edge workers. Initial candidate policy for operator
approval:5 admissions/IP per15minutes,100 global admissions/day,500MiB/day reserved
upload allowance,4 concurrent upload leases,20-second body deadline and30-second total
request deadline. These numbers are proposals, not institutional capacity guarantees;
shared-campus NAT false positives must be tested and limits adjusted explicitly.

1. Trusted ingress/WAF limits requests and connection/body time BEFORE multipart data
   reaches Edge. Prove how the real client identity is obtained and overwritten at
   ingress; never trust arbitrary X-Forwarded-For or client-supplied identity headers.
   CORS, Origin headers and publishable keys are not authorization/anti-abuse.
2. Verify an expiring, single-use human challenge server-side before upload. Bind it to
   this submission. No fake client checkbox. Replayed/expired/invalid challenges reject
   without a Storage write. Keep gateway protection even if challenge verification fails.
3. Use one shared atomic admission service/database RPC accessible to the server only.
   Lock quota rows in fixed order; reserve worst-case5MiB and an upload lease BEFORE
   Storage write. Check per-client window and global day/bytes/concurrency in the same
   transaction. HMAC the trusted client key with a server secret and short retention;
   do not store/log raw IP, contact fields or proof content. Client cannot select keys.
4. Count failed, duplicate, cancelled and timed-out admissions conservatively. Do not
   refund an ambiguous write; a bounded expired lease frees concurrency but not consumed
   daily allowance. Orphan bytes still count until confirmed deletion. Monitor total
   bucket footprint separately and close the gate at the approved ceiling.
5. Apply a stable server-owned idempotency/admission ID with unique constraints, payload
   binding and TTL; replay never uploads twice. Never return somebody else's registration
   or adopt another Auth identity. Existing SQL email/NIM duplicate guards remain.
6. Admission/challenge/deadline service unavailable =>503 closed, quotas exceeded=>429
   with bounded Retry-After. No local fallback, automatic retries or public direct-upload
   escape hatch. Stream/body cap and MIME/header validation remain after admission.
7. Test parallel multi-worker requests, NAT sharing, spoofed headers, global/day boundary,
   lease expiry, cancellation, replay, provider outage and confirmed/ambiguous cleanup
   before enabling. Implement the chosen controls in a separately reviewed patch or
   provide verified gateway equivalents; this review does NOT claim those tests PASS.

Current source still lacks that shared limiter, challenge, read deadline and durable
idempotency. Therefore leave the gate OFF. No new limiter database migration or secrets
were installed by this task.

## Pending compatibility / approval

None of the three old registrations is repaired, rejected or approved automatically.
Keep the recommended verified-contact / explicit reject-with-reason / applicant
resubmit workflow. Zero current Auth/provisioning conflicts supports that plan but is
only a point-in-time observation: the rejection trigger prevents abandoning a journal
created concurrently. Future Auth conflicts still require reconciliation. Do not erase
nonces or overwrite somebody else's receipt. Preserve old records/files and all
Approved+payment Pending records. Approval with NULL Class still creates no enrollment;
Class-selected capacity/authorization and nonce checks remain. Payment status is not
set to Confirmed automatically.

## Ordered deployment proposal — requires separate authorization

1. Review actual role/column memberships, policies, trigger/RPC owners and the origin
   pin; snapshot original ACL/policy metadata and test backup recovery. Confirm Storage
   service behavior in a controlled environment; disposable SQL is not live API proof.
2. Enter a communicated registration/approval maintenance window. New intake gate OFF;
   do not leave a public service-backed endpoint live while old browser upload policies
   are still permissive. Old cached forms must show unavailable/refresh, not fall back.
3. Apply the separately approved SQL security migration atomically (not this guarded
   draft): ACLs, restrictive Storage/bucket policies, caps, private origin pin and
   reviewed nullable journal/approval/rejection functions. Abort on inherited privilege
   assertion failure. No bulk updates of Student applications or History.
4. Deploy reviewed Edge functions, privileged JWT checks intact; only public intake
   uses public gateway mode, with gate still OFF. Publish matching frontend. Verify
   read-only Admin list/proof signing, RPC metadata and non-Admin denial.
5. Install/verify shared abuse controls, configure gate consciously, then authorize a
   synthetic registration/write/invite smoke separately. Observe storage/quotas and
   safe diagnostics. Handle the three legacy applicants manually afterwards.

## Rollback proposal

Turn intake OFF and freeze approval first. Preserve newly created applications, proofs,
nonce journals, no-Class Students and History. Roll back frontend/Edge functionality
only to a compatible maintenance view. DO NOT regrant anonymous proof DELETE, public
uploads or TRUNCATE/trigger privileges as a functional rollback. Keep security policies
in place and registration unavailable while fixing forward. Never restore journal
NOT NULL while NULL-Class journals exist or restore Class-required code with new
nullable workers. Bucket caps may need reviewed adjustment for verified legacy files,
but do not remove private-read/delete protections. Any restoration of ACL/policy must
be a separately reviewed least-privilege patch, not a raw replay of unsafe old grants.
