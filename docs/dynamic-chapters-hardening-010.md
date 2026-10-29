# Migration 010 final hardening — 29 October 2026

**Verdict: READY for a separately authorized, controlled manual deployment.**
010 has NOT been executed on Supabase. This is not a live/E2E PASS.
This addendum supersedes the security details of the earlier draft reports.

## Evidence and scope

Operator preflight: schema/constraints/indexes match; no blocking dependencies
within the inspected scope; 2 Classes, 6 Chapters, 3 Materials, 3 Class–Chapter
pairs, 1 shared Chapter; integrity/order conflicts zero. Class Test associations
are confirmed. Exact ACL/RLS grids were not provided. The revision checks effective
security atomically rather than claiming every production grant is known.
Unexpected inherited grants abort; unrelated parent-role memberships are untouched.

## Changes and reasons

- Revoke ALL table privileges on Chapters/mappings from PUBLIC, anon, authenticated;
  grant authenticated SELECT only. This removes TRUNCATE, REFERENCES, TRIGGER and
  MAINTAIN where supported. Existing column grants are revoked separately.
  Trusted backend service-role access remains.
- Final assertions reject inherited dangerous privileges, column mutation/reference
  grants, SELECT grant options, browser superuser/BYPASSRLS, ability to assume table
  ownership, anonymous reads/RPC execution and browser CREATE in the helper schema.
  No CASCADE or changes to unrelated role memberships.
- Explicit Chapter RLS plus a restrictive SELECT guard prevents a remaining
  permissive global policy widening scope. Fresh mappings have a Class access policy.
- Access helper moves to ulex_chapter_private. PUBLIC/anon access is revoked;
  authenticated gets only USAGE and helper EXECUTE for RLS. Do NOT expose this
  schema through the Data API. Browser CREATE is denied.
- All three routines use empty search_path and qualified application objects.
  Public frontend RPCs retain their exact signatures, parameters and results:
  list_class_chapters(p_class_id uuid DEFAULT NULL);
  create_class_chapter(p_class_id uuid,p_title text).
- Teacher profile is locked FOR SHARE and assigned Class FOR UPDATE during create:
  Active status/role and Teacher assignment stay stable through commit.
- Migration uses transaction-local lock_timeout 5s and statement_timeout 60s.
  A SHARE lock prevents legacy material writes racing the mapping/FK validation.
  Timeout or security assertion means rollback, not an automatic retry.

References: [PostgreSQL REVOKE](https://www.postgresql.org/docs/18/sql-revoke.html),
[Row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html).

## Shared UUID and preservation

A shared UUID is one canonical Chapter row. A Student may see it through their
own enrolled Class, but cannot see the foreign Class mapping, class_id, material
count or materials. Foreign-only Chapter UUIDs remain hidden.

Mapping still uses exactly the 3 existing material-backed Class/Chapter pairs,
including the shared ID. No old Chapter/Material/session/question/History row,
Storage object or locator is updated, recreated, moved or deleted. DDL/ACL changes
and new mapping inserts are the only migration effects on existing structures.

## Focused offline results

- **51 real PostgreSQL checks PASS** on isolated PostgreSQL 18.3: actual local
  001/002/004/005/006/007 plus synthetic Storage catalog, then hardened 010.
  This does not certify unrelated 003/008/009 or deployed parity.
- Hostile PUBLIC/browser/default ALL grants (including MAINTAIN), column grants,
  inherited TRUNCATE atomic abort, extra global policy, shared/foreign UUIDs,
  private helper, hostile search_path/temp objects, all 3 original pairs,
  8 concurrent sessions, Teacher profile-lock race and authorization negatives.
- Actual 004 browser material-write denial and backend service-role composite FK
  are included. Before/after full-row equality and prepared fingerprints match
  for old Chapters/Materials/sessions/questions and synthetic Storage metadata.
  Prepared postmigration SELECT-only SQL also executes successfully offline.
- **18 frontend Chapter tests PASS**, covering existing RPC contract/navigation.
  No application/frontend source change in this task; no broad regression rerun.
- Only fresh fixture clusters were started/stopped; no existing server restarted.
  Logs: .local-tests/hardening-010/ and .local-tests/postgres-result.json.

## Operator deployment/postcheck sequence — not executed or authorized here

1. Retain secure, restorable schema/data backups and exact original ACL/policy
   definitions. Fingerprints are equality checks, not backups.
2. Read-only new-name check: SELECT to_regnamespace('ulex_chapter_private') IS NULL
   AS new_schema_available; expected true. If it exists, STOP, do not reuse/drop.
   Verify Data API Exposed Schemas excludes ulex_chapter_private.
3. Coordinate an idle window, no concurrent Chapter/Material/exercise writes.
   Save DB-owner results from dynamic-chapters-preservation-fingerprints.sql.
4. Only after separate authorization, run reviewed 010 once as trusted migration
   owner, atomically. No statement splitting, CASCADE, assertion removal or retry.
5. Immediately repeat fingerprints BEFORE any manual functional writes: all
   existing counts/digests must match. Run sections of
   dynamic-chapters-postmigration-check.sql separately: initially 3 mappings,
   3 material-backed pairs, 1 shared Chapter, zero missing pairs/order mismatch.
   Authenticated SELECT only, anon none, dangerous privileges false; RLS, scope
   guard, pinned routines and validated composite FK must match expectations.
6. Owner SQL Editor counts do not prove Student RLS. With separately authorized
   legitimate sessions and matching runtime, check own/shared/foreign Class scope.
   A future create/upload test is a separate write authorization. No Generation
   or Evaluation is required. Old global-catalog UI is not the matching runtime.

## Realistic rollback plan

**Before COMMIT or on error:** PostgreSQL rolls back DDL, ACLs and mapping inserts
together. Inherited-ACL failure was tested offline: no partial new schema/table
and original data stayed identical. If connection is lost near COMMIT, inspect
catalogs before doing anything; never rerun blindly.

**After COMMIT, preferred containment:** separately authorize revoking effective
EXECUTE on public.create_class_chapter(uuid,text) from authenticated, verify it,
keep read RPCs/schema/data intact and prepare a forward fix. This is a plan, not
an executed action. Existing sessions and History do not need modification.
Do not blindly roll the frontend back to the global-catalog version.

**Full schema reversal is conditional, not an automatic DOWN migration:**

- Only before any new Chapter, empty mapping, association or material change,
  with exact baseline fingerprints and mapping comparison, is reversal potentially
  safe. Both old global uniqueness rules must still hold.
- Once unrelated Classes create their own Chapter 1, restoring global unique
  constraints may be impossible. Never delete, renumber, merge or reparent to force it.
- A separately reviewed/authorized inverse would remove only 010's FK/new policies/
  RPCs/mapping/helper/schema in dependency order, without CASCADE, restore both
  original unique constraints, and restore exact reviewed ACL/policy state from
  backup. Reintroducing old broad privileges/global reads needs explicit security
  review; it is not a default rollback step.
- If those prerequisites cannot be proved, retain the mapping/data and forward-fix.
  A full old-backup restore can discard new work and is not an automatic remedy.
  No destructive rollback script is supplied because deployed state determines safety.

## Exact changes in this task

- supabase/migrations/010_dynamic_class_chapters.sql
- backend/tests/dynamic_chapters_postgres.py
- docs/dynamic-chapters-postmigration-check.sql (new, SELECT-only)
- docs/dynamic-chapters-preservation-fingerprints.sql (new, SELECT-only)
- docs/dynamic-chapters-hardening-010.md (this addendum)

All earlier implementation, preflight documents, frontend source/tests and other
uncommitted work are preserved. Branch/HEAD/staging unchanged. Original worktree
untouched. No live query/write/migration, paid API, existing-server restart,
commit, merge or push.

