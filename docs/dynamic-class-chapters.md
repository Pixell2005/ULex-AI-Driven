# Dynamic Teacher-managed Chapters — offline implementation

29 October 2026. Status: **OFFLINE PASS; LIVE INTEGRATION PENDING MIGRATION REVIEW**.

## Isolation

Implementation exists only in `D:/daniel/Semester 7/Skripsi 2/ULex-dynamic-chapters`,
branch `feature/ulex-dynamic-chapters`, starting commit
`6ac604188ee831c8d6af8d4ff966477c27ae4df6`.
The original `ULex` worktree remains on `feature/ulex-final-validation` at that
commit. Its tracked/untracked source, UML, Listening CEFR diagnostics/tests/docs
were not copied or changed. No `.env`, credentials, diagnostics or ledgers copied.
Existing frontend dependencies were copied separately for offline testing; no
install/upgrade. Backend tests use the existing Python interpreter with bytecode
writes disabled. No original backend/frontend process was started/stopped.

## Inspected source and defect

`001_initial_schema.sql` defines global `chapters(id,number,title,description,
sort_order)` with globally unique number/order. `materials` already has UUID
`chapter_id` and `class_id`; no legacy numeric-to-ID conversion is needed.
`classes.teacher_id` defines Teacher assignment and `class_students` enrollment.
`002_rls_security.sql` grants every authenticated user global chapter SELECT.

Teacher Materials/AddMaterial and Student ChooseChapter/ChooseMaterial/
MaterialDetail/Dashboard read that global catalog. Thus unrelated/new Classes
show the same catalog, including existing six entries. `src/data/mock.ts` also
contains a six-chapter example, but no active page imports that chapter array;
it is not the runtime source and is left untouched. No fixed-six creation loop
or Class-create chapter trigger was found in local schema/Admin creation code.
Admin Class creation is unchanged: it inserts a Class, not Chapter records.

## Implementation

Migration **010 is a draft and has NOT been applied to Supabase**. It adds
`class_chapters(class_id,chapter_id,sort_order)` as the single source of Class
membership/order, with unique Class/order and a composite material FK. Existing
chapter IDs/titles remain canonical in `chapters`. The two legacy global
number/order unique constraints are replaced by Class-scoped ordering, allowing
each Class to begin at Chapter 1. This schema change requires explicit review;
it does not delete, rewrite or recreate existing chapter/material/session rows.

Compatibility mapping adds only distinct Class/Chapter pairs already referenced
by materials. No unused global placeholders are assigned to a Class. A legacy
chapter shared by multiple Classes keeps its original ID and title in each.
New Classes have zero mappings and therefore zero chapters, without any seeding.
Empty chapters created by Teacher persist even before the first material upload.

Teacher selects their Class in Learning Materials, enters a title, then uses
**Add Chapter**. `create_class_chapter` runs atomically using the caller's JWT,
checks Active Teacher + current Class assignment and locks the Class row before
allocating the next order. Student, inactive Teacher, another Teacher and Admin
cannot create through this Teacher-only RPC. Direct authenticated writes to
chapters/mappings are not granted. No chapter edit/delete feature is introduced.

`list_class_chapters` is SECURITY INVOKER and uses RLS for Active assigned Teacher,
enrolled Student (and existing Admin read access). It returns persisted chapters
and active-material counts. There is no global/fabricated fallback on RPC/RLS
failure. Student pages and the chapter section of Dashboard use this same API.
Shared legacy IDs across multiple enrollments are combined without losing counts.
Existing chapter/material route IDs and Generate-page navigation stay unchanged.
Only Dashboard's chapter loading/rendering changes; analytics/results logic does not.

Teacher Add Material reloads/reset selections when Class changes. Upload checks
the Class/Chapter association in backend before touching Storage; the composite
database FK also rejects cross-Class associations. Existing PDF size/type checks,
ownership checks and new-object paths are retained. Multiple PDFs per chapter
remain supported; existing PDFs are never overwritten by this change.

Empty states:

- Teacher: "No chapters yet. Add your first chapter."
- Student Class: "No chapters available yet. Your teacher has not added any chapters."
- Student chapter: "No materials available in this chapter."

Errors are shown safely, distinct from empty/not-found. Late chapter/material
responses cannot replace a newer selection. Chapter-create success is shown only
after RPC confirms an ID; ambiguous failures instruct refresh before retrying.

## Focused verification

- **28 real PostgreSQL checks PASS**: migration executes on synthetic schema;
  existing chapter/material/session rows preserved; new Class zero chapters;
  first/second creation; ten persisted chapters; zero-material chapters;
  eight simultaneous separate psql sessions have distinct IDs and consecutive
  orders; role/ownership/enrollment/anonymous/RLS negatives; direct-write denial;
  cross-Class material FK; multiple materials; invalid titles.
- **14 backend tests PASS**: five new upload scope/error/preservation checks,
  nine existing material-rotation tests. External HTTP/socket attempts: **0**.
- **52 frontend tests PASS**: eighteen dynamic chapter tests plus existing backend
  client and Generate-page back-navigation tests. Queries/Storage/AI mocked;
  no real Generation or live service request. Includes >6 chapters, old material
  detail navigation, failed RPC/query visibility and late-response control.
- TypeScript **PASS**, Vite build **PASS**, diff whitespace check **PASS**.

Reproduce from this worktree, using an installed Python environment/dependencies:

```powershell
python -B backend/tests/run_dynamic_chapters_offline.py
python -B backend/tests/dynamic_chapters_postgres.py --pg-bin 'C:/Program Files/PostgreSQL/18/bin'
cd frontend
$env:VITE_BACKEND_URL='https://offline.invalid'
node node_modules/vitest/vitest.mjs run --config vitest.config.ts tests/dynamic-chapters.test.tsx tests/backend-client.test.tsx tests/generate-practice-back.test.tsx
node node_modules/typescript/bin/tsc --noEmit -p tsconfig.json
node node_modules/vite/bin/vite.js build
```

PostgreSQL tests create their own fresh local cluster under `.local-tests` and
stop only that cluster. No existing database is contacted. The fixture uses
actual schema 001 + RLS 002 + the needed deletion_state column from 007, then
executes actual 010. It does **not** certify all historical migrations or deployed
Supabase schema parity. A Windows subprocess pipe issue and a fixture enrollment
grant assumption were corrected in the test harness; final 28 checks pass and the
temporary cluster is stopped. Logs/results remain in ignored `.local-tests/`.

## Existing Class Test and live approval boundary

Existing Chapter 1/Material Test and Chapter 2/Daily Testing are preserved by
mapping their existing UUID pairs. No material class/chapter/path/owner, session,
result, score, CEFR or History row is changed. Preservation is verified against
synthetic fixtures; production records were **not read or modified** in this task.

Before live integration, an authorized operator must review deployed table
columns, FK/unique constraint names and all chapter policies/grants against 010,
including any additional live-only triggers or references to global uniqueness.
Check existing Class Test material pairs and resolve schema drift before approval.
Review the mapping INSERT, replacement of the two global uniqueness constraints,
composite FK and RPC/RLS together. Apply 010 only after separate authorization;
there is no runtime auto-migration or silent fallback to the old catalog.

Then, in a separately authorized manual test with secure runtime configuration,
verify a new empty Class, Teacher first/second chapter, multiple PDF uploads,
Student visibility and the existing two materials/History. Original servers serve
the original checkout, not this worktree. No secrets/configuration were copied and
no server startup was attempted here. Do not declare end-to-end PASS beforehand.

## Exact files in this branch's uncommitted implementation

```text
.gitignore
backend/app/routes/materials.py
backend/tests/dynamic_chapters_postgres.py
backend/tests/run_dynamic_chapters_offline.py
backend/tests/test_dynamic_chapters.py
frontend/src/lib/chapters.ts
frontend/src/pages/teacher/Materials.tsx
frontend/src/pages/teacher/AddMaterial.tsx
frontend/src/pages/student/ChooseChapter.tsx
frontend/src/pages/student/ChooseMaterial.tsx
frontend/src/pages/student/MaterialDetail.tsx
frontend/src/pages/student/Dashboard.tsx
frontend/tests/dynamic-chapters.test.tsx
supabase/migrations/010_dynamic_class_chapters.sql
docs/dynamic-class-chapters.md
```

Original uncommitted work is separate and remains in the original branch/worktree.
No AI prompts/validators/models, Generation/Evaluation, Teacher Analytics, Admin
Student Management, UML/Bab 4, existing migration files or historical artifacts
are modified. No live migration/write, paid API, restart, commit, merge or push.
