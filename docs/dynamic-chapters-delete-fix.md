# Teacher material menu and empty Chapter removal — 29 October 2026

Two reported issues:
1. Material Delete dropdown was clipped by the Chapter card's overflow-hidden.
2. No Chapter delete feature existed in the initial dynamic Chapter implementation.

## Changes

Teacher Materials card no longer clips overflow; the header retains rounded top
corners. Material menu has accessible action labels/menu roles. Existing material
delete confirmation/backend lifecycle is retained without bypassing History guards.

Teacher can select Delete Chapter for an empty Chapter, review its name in a
confirmation dialog, cancel, or confirm. Nonempty chapters (including pending
materials returned to Teacher) disable the button. The RPC also checks all
materials, including pending-delete, so stale UI/counts cannot bypass validation.
A successful response must match the requested Chapter ID before UI refresh.
Missing RPC/network/rejected responses never show false success.

New DRAFT migration: supabase/migrations/011_delete_empty_class_chapter.sql.
010 is already deployed and remains byte-for-byte unchanged.

RPC public.delete_class_chapter(p_class_id uuid,p_chapter_id uuid):
- Authenticated Active assigned Teacher only; profile SHARE + Class UPDATE locks.
- Locks and deletes only the selected empty Class/Chapter mapping.
- Foreign Class, Student, inactive Teacher, Admin, anonymous or absent mapping denied.
- Checks any material, not just active counts; composite material FK protects races.
- Canonical Chapter row, shared mappings of other Classes, materials, PDFs,
  Storage locators, sessions, questions and History are never deleted or rewritten.
- Empty pinned search_path; PUBLIC/anon EXECUTE revoked, authenticated granted.
- Existing table ACL/RLS from hardened 010 are not weakened.
- No cascade, no renumbering, no automatic migration or live deletion.

Removing an empty chapter means removing it from this Class. A canonical orphan
row is deliberately retained for identity/data preservation; it is not listed
without an authorized Class mapping. Other Classes using a shared UUID are intact.

## Verification

- 24 focused frontend tests PASS: confirmation/cancel, confirmed RPC refresh,
  nonempty disable, missing deployed RPC, race rejection, mismatched response ID,
  existing material menu confirmation, plus previous chapter/navigation cases.
- 62 PostgreSQL fixture checks PASS: previous 010 controls plus 011 authorization,
  nonempty/pending material rejection, empty/shared mapping removal, repeat-delete
  rejection, and exact canonical data/History/Storage metadata preservation.
- TypeScript and Vite build PASS. No full regression rerun.
- Test fixtures only: no live Supabase/Storage call/write/delete, no paid API.
- No application server restart, Git commit/merge/push or original-worktree change.

## Live boundary and minimum next step

Frontend changes are available through Vite HMR; refresh Teacher Materials if
the old card/menu is still shown.

Chapter delete is NOT live-ready until an authorized operator reviews/applies
011 after hardened 010. Do not rerun 010. Without 011 the UI reports that Chapter
deletion is not available; it does not pretend a chapter was removed.

After separate authorization, apply 011 manually. Then the operator can test
Delete Chapter on the empty Testing chapter, first checking Class/name and the
confirmation dialog. Do not delete Material Test, Daily Testing, their PDF files
or any historical material to make a Chapter deletable.

Files changed in this task:
- frontend/src/pages/teacher/Materials.tsx
- frontend/src/lib/chapters.ts
- frontend/tests/dynamic-chapters.test.tsx
- backend/tests/dynamic_chapters_postgres.py
- supabase/migrations/011_delete_empty_class_chapter.sql (new draft)
- docs/dynamic-chapters-delete-fix.md (this report)

