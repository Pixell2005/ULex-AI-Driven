# Migration 010 — focused deployed preflight review

29 October 2026. Verdict: **NOT VERIFIED**. No deployed preflight results have been supplied for Dynamic Chapters. Earlier Reading validator evidence does not verify Chapter schema, RLS, grants or dependencies. No Supabase connection was made.

## Local findings

Migration 010 uses:

- `chapters`: UUID `id`, text `number/title/description`, integer `sort_order`; insertion also needs a working UUID default and defaults/nullability for any other required columns.
- `classes`: UUID `id/teacher_id`; `profiles`: UUID `id`, text `role/status`; `class_students`: UUID `class_id/student_id`.
- `materials`: UUID `id/class_id/chapter_id`, text `deletion_state` from 007. Legacy count checks additionally use existing Class/material names solely as filters, returning counts.
- `auth.uid()`, UUID generation and database roles `anon`, `authenticated`, `service_role`.

010 creates `class_chapters`, with primary key `(class_id, chapter_id)`, unique `(class_id, sort_order)`, restrictive-delete references to Classes/Chapters, and a composite materials FK to that mapping. Existing single-column material FKs remain.

It populates only distinct Class/Chapter associations already present in materials. It does not update existing chapters, materials, PDF paths, sessions, scores or History. Shared legacy chapter IDs remain shared. Unused global chapters receive no Class association; their original intent cannot be inferred from the existing schema.

It drops exactly `chapters_number_unique`, `chapters_sort_order_unique` and `chapters_select_authenticated`; these names and definitions must match deployed objects. This is a schema extension plus replacement of old global rules, not a purely additive change. There is no CASCADE. Dependencies or name drift should cause transaction failure, not be removed automatically.

New RPCs: `can_access_chapter_class(uuid)` (read helper), `list_class_chapters(uuid)` (invoker), `create_class_chapter(uuid,text)` (definer). Create requires Active assigned Teacher and serializes ordering by locking the Class row. New mapping SELECT and Chapter SELECT are Class-scoped. Direct browser Chapter/mapping writes are revoked; RPC execution is restricted to authenticated. PUBLIC/default/inherited grants and unknown policies still require deployed review.

Local historical effects relevant to review:

- 001 defines the global Chapter constraints and existing material/class/enrollment FKs.
- 002 permits global authenticated Chapter reads and defines Class/enrollment/material read policies.
- 004 denies browser material writes; production uploads must continue through the authorized backend. The earlier 28-check fixture used 001/002 plus the 007 column, not the complete deployed security stack; its direct Teacher material inserts do not prove production browser write access, nor should that access be enabled.
- 005 adds the enrollment capacity trigger, which also locks Class rows. No automatic Chapter seeding was found locally.
- 007 adds material deletion-state guards and pending-material visibility; list/count requires that column. 010 does not replace these guards.
- 003/006/008/009 do not establish deployed Dynamic Chapters compatibility. Existing generation/history contracts are outside this change and must remain intact.

## Risks to resolve with deployed evidence

1. Missing/different columns, UUID defaults, extra required Chapter columns, or different constraint/policy names can prevent application.
2. Inbound FKs/dependencies on either removed unique index/constraint can block the DROP. Additional unique indexes can still prevent repeated numbering across Classes.
3. Extra permissive Chapter SELECT/ALL policies can preserve global access. PUBLIC/parent-role grants can survive a direct role REVOKE. RLS enabled/forced settings, effective privileges and actual definer owner privileges must be reviewed.
4. Existing `class_chapters`, target RPC names/overloads or target policy/constraint names can collide. 010 is a one-time transactional migration, not an idempotent repair script.
5. Null/orphan associations, duplicate per-Class orders, unexpected deletion states, or mismatched display numbers versus sort order require review. A legacy number/order mismatch can make a future RPC-assigned display number collide; the original schema does not enforce numeric alignment. This is a conditional data risk, not a demonstrated production defect.
6. The mapping covers material-backed associations only. Review unused legacy Chapter intent; do not assign global placeholders to every Class.
7. DDL/FK validation takes locks. Concurrent legacy material uploads between the mapping snapshot and FK validation can make the transaction fail. An authorized deployment needs a coordinated idle/maintenance window; no runtime process is changed by this review.
8. Views, RPCs, SQL bodies and external clients may assume globally unique Chapter numbers. Catalog dependencies plus routine keyword checks are useful but do not prove absence of dynamic SQL/external consumers. Hashes do not prove semantics when they differ or lack a trusted comparison.
9. Apply the reviewed schema and matching Chapter UI/backend together. The old runtime is not proof of the new implementation working; do not declare end-to-end PASS from local tests.

**Revision decision:** Migration 010 is unchanged. No new unconditional local defect is demonstrated by this focused review. Whether deployed compatibility requires revision is **NOT VERIFIED** until results arrive. A nonzero risk count is a review signal, not authority to patch/backfill production.

## Exact manual read-only procedure

1. Open the intended Supabase project, **SQL Editor → New query**, using the normal database-owner SQL Editor role. Verify the project yourself; no URL, password, service key, JWT or Student login is needed in chat.
2. Open `docs/dynamic-chapters-deployed-preflight.sql`. It contains SELECT/SELECT-CTE statements only, and never calls the application RPCs or runs migration 010.
3. Run each numbered section **01 through 12 separately** (including 06b, 11a/11b and 12a/12b). Retain/export every result grid with its section label; running the whole file may display only the final grid. Report empty results explicitly. If a section errors, stop and send its number and safe error; do not alter SQL/schema to force a pass.
4. Before sections 13–17, confirm 02/03 show all required relations/columns/types, required NOT NULL/default assumptions, and `aggregate_reads_unfiltered=true`. Missing/mismatched fields or filtered reads mean STOP and return metadata first. Do not supply misleading partial counts.
5. If those prerequisites match, run **13 through 17 separately**. Return only the metadata/count grids. No row IDs, names of Students, PDF/file locators, raw routine/policy/default bodies, credentials or query text are requested. Section 16 returns only aggregate counts for the previously named Class Test/material associations.
6. Send these results back for the compatibility verdict. Do not execute 010 yet. Unknown policy/trigger/routine fingerprints may require a further targeted metadata or operator-local definition comparison; do not post raw bodies containing private constants.

The SQL identifies schemas/types/constraints/indexes, RLS/grants/default ACLs, triggers, RPC collisions, dependencies and aggregate mapping/reference/order conditions. It deliberately omits raw definition bodies to avoid embedded secret/private-value exposure. It is a point-in-time check and not a deployment approval or complete external dependency audit.

## Status and preservation

This task adds only:

- `docs/dynamic-chapters-deployed-preflight.sql`
- `docs/dynamic-chapters-preflight-review.md`

Existing application source, migration 010, prior report/tests and all other uncommitted files are preserved. No regression rerun, live query, migration, write, server restart, paid API, merge, commit or push. Original ULex worktree is not modified.

**Smallest safe next action:** operator runs the catalog sections and supplies their metadata results; remain NOT VERIFIED until deployed evidence is reviewed.

