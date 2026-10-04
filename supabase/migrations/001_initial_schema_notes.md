# ULex -- Schema Migration Notes
## File: 001_initial_schema.sql

---

## 1. Tables Created

| # | Table | Purpose |
|---|---|---|
| 1 | cefr_levels | Reference table for CEFR proficiency codes (A1-C2) |
| 2 | profiles | Extended user data for all three roles, linked to Supabase Auth |
| 3 | classes | Teaching groups, each owned by one teacher |
| 4 | class_students | Many-to-many junction between classes and students |
| 5 | registrations | Student self-registrations pending admin review |
| 6 | chapters | Global content hierarchy; materials belong to chapters |
| 7 | materials | PDF learning materials uploaded by teachers |
| 8 | practice_sessions | Core learning record: one row per student exercise attempt |
| 9 | exercise_questions | AI-generated questions belonging to a practice session |
| 10 | level_recommendations | Teacher-to-admin CEFR promotion workflow |

Tables are created in dependency order so all foreign key targets exist before referencing tables.

---

## 2. Primary Keys

| Table | Primary Key | Type |
|---|---|---|
| cefr_levels | code | text (natural key: 'A1'..'C2') |
| profiles | id | uuid -- mirrors auth.users.id |
| classes | id | uuid DEFAULT gen_random_uuid() |
| class_students | (class_id, student_id) | composite uuid |
| registrations | id | uuid DEFAULT gen_random_uuid() |
| chapters | id | uuid DEFAULT gen_random_uuid() |
| materials | id | uuid DEFAULT gen_random_uuid() |
| practice_sessions | id | uuid DEFAULT gen_random_uuid() |
| exercise_questions | id | uuid DEFAULT gen_random_uuid() |
| level_recommendations | id | uuid DEFAULT gen_random_uuid() |

cefr_levels uses a natural text PK ('A1', 'A2', ...) because the codes
are universal constants with no risk of collision or change.

---

## 3. Foreign Keys (complete list)

| Table | Column | References | Behavior |
|---|---|---|---|
| profiles | id | auth.users(id) | ON DELETE CASCADE |
| profiles | cefr_level | cefr_levels(code) | ON DELETE RESTRICT |
| classes | teacher_id | profiles(id) | ON DELETE RESTRICT |
| class_students | class_id | classes(id) | ON DELETE RESTRICT |
| class_students | student_id | profiles(id) | ON DELETE RESTRICT |
| registrations | assigned_class_id | classes(id) | ON DELETE SET NULL |
| materials | chapter_id | chapters(id) | ON DELETE RESTRICT |
| materials | class_id | classes(id) | ON DELETE RESTRICT |
| materials | added_by | profiles(id) | ON DELETE RESTRICT |
| practice_sessions | student_id | profiles(id) | ON DELETE RESTRICT |
| practice_sessions | material_id | materials(id) | ON DELETE RESTRICT |
| practice_sessions | cefr_level_at_session | cefr_levels(code) | ON DELETE RESTRICT |
| exercise_questions | session_id | practice_sessions(id) | ON DELETE CASCADE |
| level_recommendations | student_id | profiles(id) | ON DELETE RESTRICT |
| level_recommendations | teacher_id | profiles(id) | ON DELETE RESTRICT |
| level_recommendations | current_level | cefr_levels(code) | ON DELETE RESTRICT |
| level_recommendations | recommended_level | cefr_levels(code) | ON DELETE RESTRICT |

---

## 4. Important Constraints

### CHECK constraints

| Table | Constraint | Rule |
|---|---|---|
| cefr_levels | cefr_levels_code_check | code IN ('A1','A2','B1','B2','C1','C2') |
| cefr_levels | cefr_levels_tier_check | tier IN ('A','B','C') |
| profiles | profiles_role_check | role IN ('student','teacher','admin') |
| profiles | profiles_status_check | status IN ('Active','Needs Attention') |
| classes | classes_status_check | status IN ('Active') |
| classes | classes_capacity_check | capacity > 0 |
| registrations | registrations_payment_status_check | payment_status IN ('Pending','Confirmed') |
| registrations | registrations_status_check | status IN ('Pending','Approved','Rejected') |
| materials | materials_file_size_check | file_size_bytes IS NULL OR >= 0 |
| practice_sessions | practice_sessions_skill_check | skill IN ('listening','speaking','reading','writing') |
| practice_sessions | practice_sessions_score_check | score IS NULL OR (0 <= score <= 100) |
| practice_sessions | practice_sessions_duration_check | duration_seconds IS NULL OR >= 0 |
| practice_sessions | practice_sessions_question_count_check | question_count IS NULL OR >= 0 |
| exercise_questions | exercise_questions_skill_check | skill IN ('listening','speaking','reading','writing') |
| exercise_questions | exercise_questions_index_check | question_index >= 0 |
| exercise_questions | exercise_questions_correct_index_check | correct_index IS NULL OR >= 0 |
| level_recommendations | level_recommendations_status_check | status IN ('Pending','Approved','Rejected') |

### UNIQUE constraints

| Table | Constraint | Columns |
|---|---|---|
| profiles | profiles_email_unique | email |
| profiles | profiles_nim_unique | nim (NULLs allowed -- teachers/admins have no NIM) |
| chapters | chapters_number_unique | number |
| chapters | chapters_sort_order_unique | sort_order |
| exercise_questions | exercise_questions_session_index_unique | (session_id, question_index) |

---

## 5. Indexes

| Index Name | Table | Column(s) | Justification |
|---|---|---|---|
| idx_profiles_role | profiles | role | Filter students/teachers/admins (all dashboards) |
| idx_profiles_cefr_level | profiles | cefr_level | Admin Levels page; teacher student list filtered by level |
| idx_classes_teacher_id | classes | teacher_id | Teacher dashboard loads their own classes |
| idx_class_students_student_id | class_students | student_id | Find which class a student belongs to |
| idx_registrations_status | registrations | status | Admin approval queue always filters by status |
| idx_materials_chapter_id | materials | chapter_id | Student chapter-material browse; teacher materials list |
| idx_materials_class_id | materials | class_id | Teacher materials filtered by class |
| idx_materials_added_by | materials | added_by | Teacher sees only materials they uploaded |
| idx_practice_sessions_student_id | practice_sessions | student_id | Student history page (most frequent query) |
| idx_practice_sessions_material_id | practice_sessions | material_id | Delete-restrict check; material usage stats |
| idx_practice_sessions_skill | practice_sessions | skill | Progress breakdown by skill |
| idx_practice_sessions_student_created | practice_sessions | (student_id, created_at DESC) | History page: student sessions newest-first |
| idx_exercise_questions_session_id | exercise_questions | session_id | Load all questions for a session |
| idx_level_recommendations_student_id | level_recommendations | student_id | Teacher analytics: pending recommendations per student |
| idx_level_recommendations_teacher_id | level_recommendations | teacher_id | Teacher sees their own submitted recommendations |
| idx_level_recommendations_status | level_recommendations | status | Admin recommendation queue filtered by status |

---

## 6. ON DELETE Decisions

### CASCADE (2 relationships)

profiles.id -> auth.users(id)

When Supabase Auth deletes an auth.users row, the profiles row is also
deleted via CASCADE. However, in practice this CASCADE will be PREVENTED
by the database in almost all real cases: practice_sessions, level_recommendations,
class_students and other tables all reference profiles(id) with ON DELETE
RESTRICT. The database will reject the auth.users deletion unless all
those dependent rows are explicitly removed first.

ULex must preserve historical learning records. Direct physical deletion
of student or teacher accounts should therefore be extremely rare. Account
deactivation (setting status = 'Needs Attention' or a future 'Inactive' value)
will be the standard workflow and will be addressed in a later migration.

exercise_questions.session_id -> practice_sessions(id)

Questions are generated for and belong exclusively to one session.
They have no value independent of their session. Deleting a session
removes its questions atomically.

### SET NULL (1 relationship)

registrations.assigned_class_id -> classes(id)

If a class is deleted AFTER being assigned to a pending registration
(but before the registration is approved), the registration row is
preserved and the assignment is cleared. The admin can reassign or
reject the registration manually. This avoids losing the registration
record due to a class administration action.

### RESTRICT (all other relationships)

Every other foreign key uses ON DELETE RESTRICT. This means the
database will reject a DELETE on any referenced row while dependents
exist. This is the safest default for an LMS:

- A teacher profile cannot be deleted while they own classes or uploaded materials.
- A student profile cannot be deleted while they have practice sessions.
- A material cannot be deleted while students have practiced on it.
- A chapter cannot be deleted while it has materials.
- A CEFR level code cannot be deleted while it is referenced by profiles or recommendations.

Application-level deletion workflows must clear or reassign dependents
before attempting a DELETE. No soft-delete pattern is introduced at
this stage (as instructed).

---

## 7. Why Progress Is Computed Instead of Stored

progressData in mock.ts contains:
  - overall score
  - per-skill scores (listening, speaking, reading, writing)
  - weekly trend data
  - delta improvements

All of these values are pure aggregations of rows already stored in
practice_sessions. Storing them separately would create two sources of
truth that could desync. Instead, the application will run queries:

  Overall score    : AVG(score) FROM practice_sessions WHERE student_id = X
  Per-skill scores : AVG(score) WHERE student_id = X GROUP BY skill
  Weekly trend     : AVG(score) WHERE student_id = X GROUP BY skill, date_trunc('week', created_at)
  Delta            : latest weekly avg - earliest weekly avg

The only field from progressData that requires persistent storage is
areas_to_improve (string[]), because it is AI-generated text and not
derivable from session data. It is stored as a jsonb column on profiles.

---

## 8. Why exercise_questions References practice_sessions

Design decision: exercise_questions.session_id -> practice_sessions(id)

Rationale:
  1. Questions are generated by AI for a specific student attempt.
     They are not reusable across different students or sessions.
  2. material_id is NOT needed on exercise_questions directly.
     It is reachable via: exercise_questions -> practice_sessions -> materials.
     Duplicating it would denormalize the schema and risk inconsistency.
  3. ON DELETE CASCADE is appropriate here (see section 6).
  4. The unique constraint (session_id, question_index) ensures consistent
     ordering and prevents duplicate question slots within a session.

If a future requirement needs reusable question banks shared across sessions
or students, a separate question_bank table can be introduced in a later migration.

---

## 9. Remaining Design Ambiguity

### A. Registration -> Account creation workflow
When admin approves a registration, the application must:
  1. Call Supabase Admin Auth API to create an auth.users entry.
  2. Insert into profiles.
  3. Insert into class_students.
  4. Update registrations.status = 'Approved'.

This multi-step workflow is NOT atomic at the database level. If step 3
fails after step 2, an auth user exists without a profile. A Supabase
Database Function (or Edge Function) is recommended to wrap steps 1-4
in a single transaction (where possible). Not implemented in this draft.

### B. Chapter seeding
The six chapters from mock.ts (ch01-ch06) are not seeded in this migration.
Chapters must be seeded in a follow-up migration AFTER UUIDs are generated
and confirmed. The reason: materials will reference chapter UUIDs. If chapters
are seeded in a separate migration, the UUIDs can be hardcoded in that file
to ensure referential consistency.

### C. Material-to-class relationship scope
Currently AddMaterial.tsx assigns a material to exactly one class.
The schema enforces this with a single class_id FK on materials.
If future requirements need a material to be shared across multiple classes,
this would require adding a material_classes junction table. Not implemented
at this stage.

### D. Student status: 'Needs Attention'
In mock.ts, student status 'Needs Attention' appears in teacherStudents.
It is unclear whether this is set manually by the teacher or computed
automatically (e.g., if avgScore < threshold). The CHECK constraint allows
both values. The application logic for setting this status is not yet defined.

### E. Audio files for listening exercises
The listening exercise in Exercise.tsx uses a simulated audio timer with no
real audio source. The listening audio_url field exists on practice_sessions
for speaking recordings, but a separate audio source for the listening prompt
itself is not modeled. This will require a future decision:
  - Pre-recorded audio stored in Supabase Storage (added to materials table), OR
  - AI-generated text-to-speech at exercise generation time.

### F. exercise_questions.skill redundancy
exercise_questions.skill mirrors practice_sessions.skill for every question
in a session. This mild denormalization is intentional for fast filtering of
questions by skill without joining to practice_sessions. It could be removed
if deemed unnecessary.
