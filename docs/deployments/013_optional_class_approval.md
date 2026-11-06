# Migration 013 — previously applied deployment record

Status: **APPLIED on 4 November 2026**. This file records an earlier authorized
deployment; it is not an instruction to execute SQL or deploy an Edge Function.

The execution source is
`supabase/migrations/013_optional_class_approval.sql`. It was applied once through
a targeted Management API SQL query, not a broad database push. The observed
production database had no `supabase_migrations.schema_migrations` table at that
time. Git checkpointing does not create or backfill production migration history.
Do not apply this migration again or remove its schema/body/owner guards to force
reexecution.

The historical execution file SHA-256, including CRLF line endings, was:

`a5baee01194eaf122a0f6e03a3d3a691acdcb3198bde7c5ba53eeadbfc4974a9`

Its LF-normalized Git blob SHA-256 is:

`2910492b1ef7a236bfb8c337615f4f899e78f4d90fd83f35c40360289c4f427a`

Git checkout line-ending settings may change the byte-level file hash; the
normalized content matches the reviewed execution copy. The working execution
file was not rewritten during the 6 November checkpoint.

## Recorded scope and verification

- `registration_provisioning.assigned_class_id` became nullable; its foreign key
  remained in place.
- `begin_registration_approval` and `complete_registration_approval` accepted a
  NULL Class while retaining Admin authorization, nonce/recovery, validation and
  capacity checks for a selected Class.
- Seven required private validation helpers and the trusted Storage origin pin
  were installed. Private helpers were not made browser-callable or exposed
  through the Data API.
- `approve-registration` alone was deployed as **v7, ACTIVE, verify_jwt=true**.
  Its downloaded five-source dependency bundle matched the reviewed candidate.
- Existing registrations, profiles, enrollment, payment statuses, practice
  sessions and proof objects were unchanged in before/after read-only checks.
  Three invalid Pending registrations remained blocked without new journals.
- Backend health and the immutable frontend demo returned HTTP 200. An existing
  Admin session opened registrations, a detail and its payment proof. No actual
  approval, rejection, invitation or account creation was performed in that rollout.

These statements reuse the preserved 4 November deployment evidence; no Supabase
connection or fresh deployment was performed during this Git checkpoint. They do
not establish a successful production invitation or approval end to end.

## Source and demo boundary

The reviewed demo outside this repository always sends Class NULL and has no
Class selector. The main repository's `RegistrationDetail.tsx` still has optional
Class selection and is preserved as WIP. The checkpoint does not silently replace
the main frontend with the demo. See
[`../checkpoint-before-exercise-feedback.md`](../checkpoint-before-exercise-feedback.md).

The original `docs/proposals/optional-class-approval.minimum.draft.sql` and
rollback draft retain their NONDEPLOYABLE exceptions. Their README is an earlier
review snapshot; the deployment status above supersedes its pre-execution status
for the minimum migration only. The larger account/public-registration security
drafts were not deployed by this operation.

## Recovery limits

Preserve journal identities, account data and History. The reviewed SQL rollback
retains validation and refuses NOT NULL restoration if any NULL-Class journal
exists. Never delete journals, fabricate enrollment or restore unvalidated old
RPCs to force a rollback. An Edge v6 fallback reintroduces Class-required behavior
and is not a working substitute for the NULL-only demo. Any further SQL, Edge or
real approval operation requires separate authorization and current-state review.

Operational bundles, pre-deployment function definitions, private configuration
and diagnostics stay local; they are intentionally not included in this record.
