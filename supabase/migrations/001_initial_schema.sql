-- ============================================================
-- ULex -- Initial Schema Migration
-- File    : 001_initial_schema.sql
-- Created : 2026-09-19
--
-- DRAFT FOR REVIEW ONLY.
-- Do NOT execute against Supabase without explicit approval.
-- RLS, Storage policies and Auth triggers are NOT included here.
-- Those will be added in later migration files.
--
-- Creation order (dependency chain):
--   cefr_levels
--   -> profiles
--      -> classes
--         -> class_students
--         -> registrations
--         -> chapters
--            -> materials
--               -> practice_sessions
--                  -> exercise_questions
--   -> level_recommendations
-- ============================================================


-- ============================================================
-- 1. cefr_levels
-- Created first: profiles.cefr_level and level_recommendations
-- both reference this table.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.cefr_levels (
    code        text PRIMARY KEY,
    label       text NOT NULL,
    tier        text NOT NULL,
    description text,

    CONSTRAINT cefr_levels_code_check
        CHECK (code IN ('A1','A2','B1','B2','C1','C2')),

    CONSTRAINT cefr_levels_tier_check
        CHECK (tier IN ('A','B','C'))
);

-- Seed data sourced verbatim from src/data/mock.ts (cefrLevels array).
INSERT INTO public.cefr_levels (code, label, tier, description) VALUES
    ('A1', 'Beginner', 'A',
     'Can understand and use familiar everyday expressions and very basic phrases. Can introduce themselves and others and ask/answer personal questions.'),
    ('A2', 'Elementary', 'A',
     'Can understand sentences and frequently used expressions related to personal and family information, shopping, local geography, and employment.'),
    ('B1', 'Intermediate', 'B',
     'Can understand the main points of clear standard input on familiar matters. Can deal with most situations likely to arise while traveling.'),
    ('B2', 'Upper-Intermediate', 'B',
     'Can understand the main ideas of complex text on both concrete and abstract topics, including technical discussions in their field of specialisation.'),
    ('C1', 'Advanced', 'C',
     'Can understand a wide range of demanding, longer texts, and recognise implicit meaning. Can express ideas fluently and spontaneously without much obvious searching for expressions.'),
    ('C2', 'Mastery', 'C',
     'Can understand with ease virtually everything heard or read. Can summarise information from different spoken and written sources, reconstructing arguments and accounts in a coherent presentation.')
ON CONFLICT (code) DO NOTHING;


-- ============================================================
-- 2. profiles
-- One row per user, linked to auth.users.
-- Passwords are NOT stored here; Supabase Auth owns credentials.
-- nim/phone/cefr_level/areas_to_improve are students only (nullable for teachers/admins).
--
-- ON DELETE CASCADE from auth.users -> profiles:
--   When Supabase Auth deletes an auth.users row, the matching
--   profiles row is also deleted.
--   However, in practice, deleting an auth user will be PREVENTED
--   by the database if any RESTRICT-protected tables (practice_sessions,
--   level_recommendations, class_students, etc.) still reference that
--   profile. The CASCADE only fires once all dependent RESTRICT rows
--   have been explicitly removed by the application first.
--   ULex must preserve historical learning records, so direct profile
--   deletion should be rare. Account deactivation (status = 'Needs
--   Attention' or a future 'Inactive' status) will be addressed in a
--   later migration rather than physical deletion.
--
-- ON DELETE RESTRICT on cefr_level: never allow a level code to be
--   deleted while students still hold that level.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.profiles (
    id               uuid PRIMARY KEY
                         REFERENCES auth.users (id)
                         ON DELETE CASCADE,
    name             text        NOT NULL,
    email            text        NOT NULL,
    role             text        NOT NULL,
    nim              text,
    phone            text,
    cefr_level       text
                         REFERENCES public.cefr_levels (code)
                         ON DELETE RESTRICT,
    avatar_url       text,
    status           text        NOT NULL DEFAULT 'Active',
    areas_to_improve jsonb,
    created_at       timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT profiles_role_check
        CHECK (role IN ('student','teacher','admin')),

    CONSTRAINT profiles_status_check
        CHECK (status IN ('Active','Needs Attention')),

    CONSTRAINT profiles_email_unique
        UNIQUE (email),

    -- nim is nullable; PostgreSQL UNIQUE allows multiple NULLs.
    CONSTRAINT profiles_nim_unique
        UNIQUE (nim)
);

CREATE INDEX IF NOT EXISTS idx_profiles_role
    ON public.profiles (role);

CREATE INDEX IF NOT EXISTS idx_profiles_cefr_level
    ON public.profiles (cefr_level);


-- ============================================================
-- 3. classes
-- Each class has exactly one assigned teacher (teacher_id).
-- Students are linked via class_students (junction table).
-- ON DELETE RESTRICT on teacher_id: a teacher profile cannot be
--   deleted while they own a class. Reassign first.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.classes (
    id          uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    name        text        NOT NULL,
    description text,
    teacher_id  uuid        NOT NULL
                    REFERENCES public.profiles (id)
                    ON DELETE RESTRICT,
    capacity    integer     NOT NULL DEFAULT 20,
    status      text        NOT NULL DEFAULT 'Active',
    created_at  timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT classes_status_check
        CHECK (status IN ('Active')),

    CONSTRAINT classes_capacity_check
        CHECK (capacity > 0)
);

CREATE INDEX IF NOT EXISTS idx_classes_teacher_id
    ON public.classes (teacher_id);


-- ============================================================
-- 4. class_students
-- Many-to-many junction: classes <-> students.
-- ON DELETE RESTRICT on both sides: do not silently remove a
--   student's enrollment record when a class or profile is deleted.
--   Handle explicitly in the application before deletion.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.class_students (
    class_id    uuid        NOT NULL
                    REFERENCES public.classes (id)
                    ON DELETE RESTRICT,
    student_id  uuid        NOT NULL
                    REFERENCES public.profiles (id)
                    ON DELETE RESTRICT,
    enrolled_at timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (class_id, student_id)
);

-- Reverse lookup: "which classes is this student in?"
CREATE INDEX IF NOT EXISTS idx_class_students_student_id
    ON public.class_students (student_id);


-- ============================================================
-- 5. registrations
-- Student self-registration pending admin review.
-- Not linked to auth.users or profiles until admin approves.
-- On approval the application must:
--   1. Create an auth.users entry (via Supabase Admin API).
--   2. Insert a profiles row.
--   3. Insert a class_students row.
--   4. Set registrations.status = 'Approved'.
-- ON DELETE SET NULL on assigned_class_id: if a class is deleted
--   after being assigned but before approval is processed, keep
--   the registration row and clear the assignment.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.registrations (
    id                uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    name              text        NOT NULL,
    email             text        NOT NULL,
    nim               text        NOT NULL,
    phone             text,
    payment_proof_url text,
    payment_status    text        NOT NULL DEFAULT 'Pending',
    status            text        NOT NULL DEFAULT 'Pending',
    notes             text,
    assigned_class_id uuid
                          REFERENCES public.classes (id)
                          ON DELETE SET NULL,
    reject_reason     text,
    created_at        timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT registrations_payment_status_check
        CHECK (payment_status IN ('Pending','Confirmed')),

    CONSTRAINT registrations_status_check
        CHECK (status IN ('Pending','Approved','Rejected'))
);

-- Admin approval queue always filters by status
CREATE INDEX IF NOT EXISTS idx_registrations_status
    ON public.registrations (status);


-- ============================================================
-- 6. chapters
-- Global content hierarchy; materials belong to chapters.
-- Chapters are NOT scoped per class.
-- Data is NOT seeded here: UUIDs for chapters must be confirmed
--   before seeding so that materials can reference them correctly.
-- ON DELETE RESTRICT on chapter used by materials (enforced there).
-- ============================================================
CREATE TABLE IF NOT EXISTS public.chapters (
    id          uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    number      text        NOT NULL,
    title       text        NOT NULL,
    description text,
    sort_order  integer     NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT chapters_number_unique
        UNIQUE (number),

    CONSTRAINT chapters_sort_order_unique
        UNIQUE (sort_order)
);


-- ============================================================
-- 7. materials
-- PDF learning materials uploaded by teachers.
-- Binary PDF stored in Supabase Storage (bucket: materials).
-- file_url = Supabase Storage path/URL; no binary data in the DB.
-- file_size_bytes stores the raw byte count (not "6.2 MB" string).
-- ON DELETE RESTRICT on all three FKs:
--   - chapter_id: do not delete a chapter that still has materials.
--   - class_id  : do not delete a class that still has materials.
--   - added_by  : do not delete a teacher who has uploaded materials.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.materials (
    id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    chapter_id      uuid        NOT NULL
                        REFERENCES public.chapters (id)
                        ON DELETE RESTRICT,
    class_id        uuid        NOT NULL
                        REFERENCES public.classes (id)
                        ON DELETE RESTRICT,
    title           text        NOT NULL,
    description     text,
    file_name       text        NOT NULL,
    file_size_bytes integer,
    file_url        text        NOT NULL,
    added_by        uuid        NOT NULL
                        REFERENCES public.profiles (id)
                        ON DELETE RESTRICT,
    created_at      timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT materials_file_size_check
        CHECK (file_size_bytes IS NULL OR file_size_bytes >= 0)
);

CREATE INDEX IF NOT EXISTS idx_materials_chapter_id
    ON public.materials (chapter_id);

CREATE INDEX IF NOT EXISTS idx_materials_class_id
    ON public.materials (class_id);

CREATE INDEX IF NOT EXISTS idx_materials_added_by
    ON public.materials (added_by);


-- ============================================================
-- 8. practice_sessions
-- One row per student exercise attempt. The core learning record.
-- Nullable result fields (score, feedback, etc.) allow a row to be
--   inserted at session start and completed on submission.
-- cefr_level_at_session is a SNAPSHOT; it does not change when
--   a student is later promoted to a higher CEFR level.
-- ON DELETE RESTRICT on student_id and material_id:
--   historical learning records must be preserved. Do not delete
--   a student profile or material while sessions reference them.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.practice_sessions (
    id                    uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id            uuid        NOT NULL
                              REFERENCES public.profiles (id)
                              ON DELETE RESTRICT,
    material_id           uuid        NOT NULL
                              REFERENCES public.materials (id)
                              ON DELETE RESTRICT,
    skill                 text        NOT NULL,
    cefr_level_at_session text
                              REFERENCES public.cefr_levels (code)
                              ON DELETE RESTRICT,
    score                 integer,
    duration_seconds      integer,
    question_count        integer,
    feedback              text,
    strengths             jsonb,
    improvements          jsonb,
    score_breakdown       jsonb,
    answers               jsonb,
    writing_text          text,
    audio_url             text,
    created_at            timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT practice_sessions_skill_check
        CHECK (skill IN ('listening','speaking','reading','writing')),

    CONSTRAINT practice_sessions_score_check
        CHECK (score IS NULL OR (score >= 0 AND score <= 100)),

    CONSTRAINT practice_sessions_duration_check
        CHECK (duration_seconds IS NULL OR duration_seconds >= 0),

    CONSTRAINT practice_sessions_question_count_check
        CHECK (question_count IS NULL OR question_count >= 0)
);

CREATE INDEX IF NOT EXISTS idx_practice_sessions_student_id
    ON public.practice_sessions (student_id);

CREATE INDEX IF NOT EXISTS idx_practice_sessions_material_id
    ON public.practice_sessions (material_id);

CREATE INDEX IF NOT EXISTS idx_practice_sessions_skill
    ON public.practice_sessions (skill);

-- Composite: history page loads all sessions for a student, newest first.
CREATE INDEX IF NOT EXISTS idx_practice_sessions_student_created
    ON public.practice_sessions (student_id, created_at DESC);


-- ============================================================
-- 9. exercise_questions
-- AI-generated questions for a specific practice session.
-- References practice_sessions only; material_id is NOT duplicated
--   because it is reachable via:
--   exercise_questions -> practice_sessions -> materials
-- ON DELETE CASCADE from practice_sessions: questions are
--   inseparable from their session. Removing a session removes
--   all its questions. This is the only CASCADE in the schema.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.exercise_questions (
    id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id      uuid        NOT NULL
                        REFERENCES public.practice_sessions (id)
                        ON DELETE CASCADE,
    skill           text        NOT NULL,
    question_index  integer     NOT NULL,
    question_text   text        NOT NULL,
    options         jsonb,
    correct_index   integer,
    reading_passage text,
    created_at      timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT exercise_questions_skill_check
        CHECK (skill IN ('listening','speaking','reading','writing')),

    CONSTRAINT exercise_questions_index_check
        CHECK (question_index >= 0),

    CONSTRAINT exercise_questions_correct_index_check
        CHECK (correct_index IS NULL OR correct_index >= 0),

    -- Each question position must be unique within its session.
    CONSTRAINT exercise_questions_session_index_unique
        UNIQUE (session_id, question_index)
);

CREATE INDEX IF NOT EXISTS idx_exercise_questions_session_id
    ON public.exercise_questions (session_id);


-- ============================================================
-- 10. level_recommendations
-- Teacher -> Admin workflow to promote a student's CEFR level.
-- current_level and recommended_level are FK snapshots: they
--   preserve the historical record even if CEFR descriptions change.
-- ON DELETE RESTRICT on student_id and teacher_id: preserve who
--   submitted the recommendation and for whom.
-- performance_snapshot: {listening, speaking, reading, writing}
--   captured at submission time, not recomputed later.
-- ============================================================
CREATE TABLE IF NOT EXISTS public.level_recommendations (
    id                   uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id           uuid        NOT NULL
                             REFERENCES public.profiles (id)
                             ON DELETE RESTRICT,
    teacher_id           uuid        NOT NULL
                             REFERENCES public.profiles (id)
                             ON DELETE RESTRICT,
    current_level        text        NOT NULL
                             REFERENCES public.cefr_levels (code)
                             ON DELETE RESTRICT,
    recommended_level    text        NOT NULL
                             REFERENCES public.cefr_levels (code)
                             ON DELETE RESTRICT,
    reason               text        NOT NULL,
    status               text        NOT NULL DEFAULT 'Pending',
    performance_snapshot jsonb,
    trend_note           text,
    created_at           timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT level_recommendations_status_check
        CHECK (status IN ('Pending','Approved','Rejected'))
);

CREATE INDEX IF NOT EXISTS idx_level_recommendations_student_id
    ON public.level_recommendations (student_id);

CREATE INDEX IF NOT EXISTS idx_level_recommendations_teacher_id
    ON public.level_recommendations (teacher_id);

CREATE INDEX IF NOT EXISTS idx_level_recommendations_status
    ON public.level_recommendations (status);
