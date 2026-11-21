# Legacy Pending registration remediation — review plan

This is a manual operator workflow proposal, not permission to change production.
No registration is automatically corrected, rejected, re-created or approved.

## What the current page can and cannot do

RegistrationDetail reads registrations, displays a private signed proof, approves via
Edge plus SQL transactions, and rejects only a matched Pending record. Its account
editor operates on profiles, not registrations. Editing a profile does not fix a
Pending application. There is no audited in-place registration/proof editor today.

The page now lists invalid contact fields and missing proof before approval. Draft SQL
returns allowlisted EMAIL_INVALID / PHONE_INVALID / PROOF_* categories before creating
a provisioning attempt, with matching safe Edge/UI messages. Unknown SQL details are
never forwarded as user text. A newly drafted rejection trigger prevents rejection
once any provisioning journal exists. Both begin and rejection serialize on the same
registration row. Its UI error requests reconciliation, not deletion of the journal.

## Minimum recommended handling of the three old Pending records

1. Keep them Pending now. All three phone values require confirmation, one email is
   invalid, and one receipt reference is absent. Counts do not reveal which defects
   overlap; inspect individually using the authorized Admin page. Never guess values.
2. Contact each applicant over a verified channel. Ask all three for a valid phone;
   confirm the faulty email and obtain the missing receipt. Check the other two proof
   objects' origin/existence/MIME/size. A present reference does not prove valid payment.
3. Before requesting a new application, check privately for provisioning journal and
   Auth account/invitation conflicts. Zero profile conflicts does not establish that
   Auth has no orphan invite. With any existing attempt/account, stop for explicit
   reconciliation; preserve nonce/identity. Do not erase the journal or change email
   on an already invited identity to force another invite.
4. If there is no conflicting attempt/account, the Admin may, AFTER separate write
   approval, explicitly reject that old Pending application with a clear reason asking
   for corrected resubmission. The proposed database trigger atomically refuses a
   rejection if a concurrent approval has created a journal. Old contact/proof contents
   stay in that rejected application. No deletes, file overwrite or auto-correction.
5. The applicant submits the corrected data and their own receipt through the new
   validated public intake. Rejected applications do not reserve email/NIM under the
   proposed policy; Pending/Approved applications and existing profiles still do.
   All such duplicate handling is server-side, not just a disabled browser button.
6. Admin reviews the new receipt and approves with a real Class or without a Class.
   Without Class, Active Student has no enrollment or Class material access. Account
   approval does not update payment_status. No old Approved+Pending row is backfilled.

This uses the existing lifecycle and avoids a new editing feature just for three old
applications. If preserving the SAME registration ID is a product requirement, use a
separate reviewed Active-Admin-only correction RPC plus fresh-proof upload endpoint:
row lock, Pending condition, expected previous snapshot, no provisioning journal,
whitelisted contact fields, all validations, protected before/after audit with reason,
no status/payment/Class/Auth/profile change, new random proof path, retain old file.
A generic browser registrations.update or SQL UPDATE without those safeguards is not
recommended. That in-place editor/RPC is not implemented by this task.

## Remaining read-only checks before execution

Only SELECT metadata/aggregate checks below. Do not return names, emails, phone values,
proof URLs, Auth metadata/nonce, JWTs, or receipt contents.

### Pending provisioning and Auth conflict counts

```sql
WITH pending AS (
 SELECT id, lower(btrim(email)) AS email FROM public.registrations WHERE status='Pending'
)
SELECT count(*) AS pending,
 count(*) FILTER (WHERE EXISTS (
   SELECT 1 FROM public.registration_provisioning rp WHERE rp.registration_id=p.id
 )) AS with_provisioning,
 count(*) FILTER (WHERE EXISTS (
   SELECT 1 FROM auth.users u WHERE lower(btrim(u.email))=p.email
   OR EXISTS (SELECT 1 FROM public.registration_provisioning rp
              WHERE rp.registration_id=p.id AND rp.auth_user_id=u.id)
 )) AS with_auth_identity
FROM pending p;
```

Nonzero requires individual private reconciliation; aggregate zero is only a point-in-
time check. The new rejection trigger provides the journal race protection afterwards.

### Table privileges and policies

```sql
SELECT r.rolname, t.object_name,
 has_table_privilege(r.rolname,t.object_name,'SELECT') AS can_select,
 has_table_privilege(r.rolname,t.object_name,'INSERT') AS can_insert,
 has_table_privilege(r.rolname,t.object_name,'UPDATE') AS can_update,
 has_table_privilege(r.rolname,t.object_name,'DELETE') AS can_delete,
 has_table_privilege(r.rolname,t.object_name,'TRUNCATE') AS can_truncate,
 has_table_privilege(r.rolname,t.object_name,'REFERENCES') AS can_reference,
 has_table_privilege(r.rolname,t.object_name,'TRIGGER') AS can_trigger,
 has_table_privilege(r.rolname,t.object_name,'MAINTAIN') AS can_maintain
FROM pg_roles r CROSS JOIN (VALUES
 ('public.registrations'),('public.registration_provisioning'),
 ('storage.objects'),('storage.buckets')) t(object_name)
WHERE r.rolname IN ('anon','authenticated');

SELECT schemaname,tablename,policyname,roles,cmd,permissive,qual,with_check
FROM pg_policies
WHERE (schemaname='public' AND tablename IN ('registrations','registration_provisioning'))
   OR (schemaname='storage' AND tablename IN ('objects','buckets'));
```

Check effective inherited/PUBLIC grants too, table RLS enabled, Active Admin-only read/
update, no anon/auth Storage SELECT/UPDATE/DELETE or inappropriate non-row privileges,
and preserved approval signatures/owner/ACL/security/search_path. INSERT restrictive
policies alone do not constrain UPDATE/DELETE/TRUNCATE. New private origin schema must
stay outside Data API exposure with no browser grants. Check new helper/trigger names
for collisions. Do not remove historical policies/grants blindly.

### Proof and public intake

Obtain aggregate trusted-origin, object existence, MIME and size eligibility for the
two present Pending references. Use the verified backend scheme://authority; do not
accept a foreign origin merely because a matching object name exists locally. Do not
export locators. Keep valid old same-origin URL forms, including encoded safe paths.

```sql
SELECT id,public,file_size_limit,allowed_mime_types
FROM storage.buckets WHERE id='payment-proofs';
```

The bucket is currently uncapped; draft caps future JPEG/PNG/WebP uploads at5MiB and
does not rewrite existing objects. Review existing incompatible files explicitly.
Header/MIME/size checks are not full decoding or proof of payment. A receipt must be
visible and manually matched to payment information. Only separately authorized
payment confirmation may change payment_status.

The public Edge endpoint has a bounded request body and a strict whitelist, but no
source-enforced rate limiter, CAPTCHA, read deadline or durable intake idempotency.
Confirm effective gateway/application request-rate, concurrency/time and Storage usage
controls before making that endpoint public. A publishable key/CORS is not anti-abuse.
Do not disable JWT checks on the privileged Admin Edge Functions.

## Status

READY FOR MIGRATION REVIEW of the corrected NONDEPLOYABLE draft; NOT READY FOR LIVE
EXECUTION. Final migration needs an explicitly verified private origin pin, current
ACL/RLS/proof metadata review, an abuse-control plan and approval of the above manual
workflow. No automatic grandfathering of invalid contacts or payment confirmation.
