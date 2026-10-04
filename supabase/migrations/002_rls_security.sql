-- ============================================================
-- ULex — 002_rls_security.sql
-- Phase 16A.1: Row Level Security for all public tables.
--
-- Created : 2026-10-04
-- Branch  : development
--
-- IMPORTANT: service-role key (used by FastAPI backend and Edge
-- Functions) bypasses RLS entirely. These policies only govern
-- browser-side access via the anon/authenticated JWTs.
--
-- Design decisions:
--   1. SECURITY DEFINER helper functions avoid recursive RLS
--      when policies on non-profiles tables need to check the
--      caller's role/status in profiles.
--   2. All helpers pin search_path = '' (empty) to prevent
--      search_path injection attacks.
--   3. Cross-table references (class_students ↔ classes ↔ materials)
--      use SECURITY DEFINER helpers to break circular RLS evaluation.
--   4. exercise_questions has NO select/insert/update/delete
--      policies for anon or authenticated — only service-role
--      can access it. This is the primary correct_index guard.
--   5. Anonymous access is denied everywhere except a constrained
--      INSERT on registrations (for the public Register page).
-- ============================================================

-- ── BASE PRIVILEGES ─────────────────────────────────────────────────────────
-- Without these, RLS policies alone cannot grant access.

GRANT SELECT ON public.profiles TO authenticated;
GRANT SELECT ON public.classes TO authenticated;
GRANT INSERT ON public.classes TO authenticated;
GRANT UPDATE ON public.classes TO authenticated;
GRANT SELECT ON public.class_students TO authenticated;
GRANT SELECT ON public.chapters TO authenticated;
GRANT SELECT ON public.cefr_levels TO authenticated;
GRANT SELECT ON public.materials TO authenticated;
GRANT INSERT ON public.materials TO authenticated;
GRANT DELETE ON public.materials TO authenticated;
GRANT SELECT ON public.practice_sessions TO authenticated;
GRANT SELECT ON public.registrations TO authenticated;
GRANT INSERT ON public.registrations TO authenticated;
GRANT UPDATE ON public.registrations TO authenticated;
GRANT SELECT ON public.level_recommendations TO authenticated;
GRANT INSERT ON public.level_recommendations TO authenticated;
GRANT UPDATE ON public.level_recommendations TO authenticated;

-- Anon: only INSERT on registrations (public registration form)
GRANT INSERT ON public.registrations TO anon;


-- ============================================================
-- HELPER FUNCTIONS (SECURITY DEFINER)
--
-- These run with the privileges of the function owner (superuser/
-- migration role) and can read tables without triggering RLS.
-- This avoids infinite recursion when policies on one table need
-- to check data in another RLS-protected table.
--
-- Safety:
--   - search_path = '' prevents hijacking
--   - STABLE: no side effects, optimizer-friendly
--   - Only return minimal data (role text, boolean)
-- ============================================================

-- Returns the caller's role from profiles, or NULL if no profile.
CREATE OR REPLACE FUNCTION public.rls_user_role()
RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT p.role
  FROM public.profiles p
  WHERE p.id = auth.uid()
  LIMIT 1;
$$;

-- Returns TRUE if the caller has an Active profile with the given role.
CREATE OR REPLACE FUNCTION public.rls_is_active_role(required_role text)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.profiles p
    WHERE p.id = auth.uid()
      AND p.role = required_role
      AND p.status = 'Active'
  );
$$;

-- Returns TRUE if the caller is an Active admin.
CREATE OR REPLACE FUNCTION public.rls_is_admin()
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT public.rls_is_active_role('admin');
$$;

-- Returns TRUE if the caller is an Active teacher.
CREATE OR REPLACE FUNCTION public.rls_is_teacher()
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT public.rls_is_active_role('teacher');
$$;

-- Returns TRUE if the caller is an Active student.
CREATE OR REPLACE FUNCTION public.rls_is_student()
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT public.rls_is_active_role('student');
$$;

-- Returns TRUE if auth.uid() (student) is enrolled in the given class.
-- Bypasses RLS on class_students (safe: only checks own student_id).
CREATE OR REPLACE FUNCTION public.rls_student_in_class(p_class_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.class_students cs
    WHERE cs.class_id = p_class_id
      AND cs.student_id = auth.uid()
  );
$$;

-- Returns TRUE if auth.uid() (teacher) teaches the given class.
-- Bypasses RLS on classes (safe: only checks own teacher_id).
CREATE OR REPLACE FUNCTION public.rls_teacher_of_class(p_class_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.classes c
    WHERE c.id = p_class_id
      AND c.teacher_id = auth.uid()
  );
$$;

-- Returns TRUE if the given student_id is enrolled in a class
-- taught by the caller (who should be a teacher).
CREATE OR REPLACE FUNCTION public.rls_teacher_sees_student(p_student_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.class_students cs
    JOIN public.classes c ON c.id = cs.class_id
    WHERE cs.student_id = p_student_id
      AND c.teacher_id = auth.uid()
  );
$$;


-- ============================================================
-- 1. PROFILES
-- ============================================================
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;

-- Authenticated user can read their own profile (Login, AppContext).
CREATE POLICY profiles_select_own ON public.profiles
  FOR SELECT TO authenticated
  USING (id = auth.uid());

-- Admin can read all profiles (Teachers list, class assignment).
CREATE POLICY profiles_select_admin ON public.profiles
  FOR SELECT TO authenticated
  USING (public.rls_is_admin());

-- Teacher can read profiles of students enrolled in their classes.
CREATE POLICY profiles_select_teacher_students ON public.profiles
  FOR SELECT TO authenticated
  USING (
    public.rls_is_teacher()
    AND public.rls_teacher_sees_student(id)
  );


-- ============================================================
-- 2. CLASSES
-- ============================================================
ALTER TABLE public.classes ENABLE ROW LEVEL SECURITY;

-- Admin can read all classes.
CREATE POLICY classes_select_admin ON public.classes
  FOR SELECT TO authenticated
  USING (public.rls_is_admin());

-- Admin can insert classes.
CREATE POLICY classes_insert_admin ON public.classes
  FOR INSERT TO authenticated
  WITH CHECK (public.rls_is_admin());

-- Admin can update classes.
CREATE POLICY classes_update_admin ON public.classes
  FOR UPDATE TO authenticated
  USING (public.rls_is_admin())
  WITH CHECK (public.rls_is_admin());

-- Teacher can read classes they teach.
CREATE POLICY classes_select_teacher ON public.classes
  FOR SELECT TO authenticated
  USING (
    public.rls_is_teacher()
    AND teacher_id = auth.uid()
  );

-- Student can read classes they are enrolled in.
-- Uses SECURITY DEFINER helper to avoid circular dependency with class_students.
CREATE POLICY classes_select_student ON public.classes
  FOR SELECT TO authenticated
  USING (
    public.rls_is_student()
    AND public.rls_student_in_class(id)
  );


-- ============================================================
-- 3. CLASS_STUDENTS
-- ============================================================
ALTER TABLE public.class_students ENABLE ROW LEVEL SECURITY;

-- Admin can read all enrollments.
CREATE POLICY class_students_select_admin ON public.class_students
  FOR SELECT TO authenticated
  USING (public.rls_is_admin());

-- Teacher can read enrollments for classes they teach.
-- Uses SECURITY DEFINER helper to avoid circular dependency with classes.
CREATE POLICY class_students_select_teacher ON public.class_students
  FOR SELECT TO authenticated
  USING (
    public.rls_is_teacher()
    AND public.rls_teacher_of_class(class_id)
  );

-- Student can read their own enrollments.
CREATE POLICY class_students_select_student ON public.class_students
  FOR SELECT TO authenticated
  USING (
    public.rls_is_student()
    AND student_id = auth.uid()
  );


-- ============================================================
-- 4. REGISTRATIONS
-- ============================================================
ALTER TABLE public.registrations ENABLE ROW LEVEL SECURITY;

-- Anonymous INSERT for the public Register page.
CREATE POLICY registrations_insert_anon ON public.registrations
  FOR INSERT TO anon
  WITH CHECK (
    status = 'Pending'
    AND payment_status = 'Pending'
    AND assigned_class_id IS NULL
    AND reject_reason IS NULL
  );

-- Authenticated INSERT (Supabase gateway may map anon key to authenticated).
CREATE POLICY registrations_insert_authenticated ON public.registrations
  FOR INSERT TO authenticated
  WITH CHECK (
    status = 'Pending'
    AND payment_status = 'Pending'
    AND assigned_class_id IS NULL
    AND reject_reason IS NULL
  );

-- Admin can read all registrations.
CREATE POLICY registrations_select_admin ON public.registrations
  FOR SELECT TO authenticated
  USING (public.rls_is_admin());

-- Admin can update registrations (reject with reason/status change).
CREATE POLICY registrations_update_admin ON public.registrations
  FOR UPDATE TO authenticated
  USING (public.rls_is_admin())
  WITH CHECK (public.rls_is_admin());


-- ============================================================
-- 5. CHAPTERS
-- ============================================================
ALTER TABLE public.chapters ENABLE ROW LEVEL SECURITY;

-- Authenticated users can read chapters (global catalog).
CREATE POLICY chapters_select_authenticated ON public.chapters
  FOR SELECT TO authenticated
  USING (true);


-- ============================================================
-- 6. MATERIALS
-- ============================================================
ALTER TABLE public.materials ENABLE ROW LEVEL SECURITY;

-- Admin can read all materials.
CREATE POLICY materials_select_admin ON public.materials
  FOR SELECT TO authenticated
  USING (public.rls_is_admin());

-- Teacher can read materials for classes they teach.
CREATE POLICY materials_select_teacher ON public.materials
  FOR SELECT TO authenticated
  USING (
    public.rls_is_teacher()
    AND public.rls_teacher_of_class(class_id)
  );

-- Teacher can insert materials into classes they teach.
CREATE POLICY materials_insert_teacher ON public.materials
  FOR INSERT TO authenticated
  WITH CHECK (
    public.rls_is_teacher()
    AND added_by = auth.uid()
    AND public.rls_teacher_of_class(class_id)
  );

-- Teacher can delete materials they added in classes they teach.
CREATE POLICY materials_delete_teacher ON public.materials
  FOR DELETE TO authenticated
  USING (
    public.rls_is_teacher()
    AND added_by = auth.uid()
    AND public.rls_teacher_of_class(class_id)
  );

-- Student can read materials from classes they are enrolled in.
CREATE POLICY materials_select_student ON public.materials
  FOR SELECT TO authenticated
  USING (
    public.rls_is_student()
    AND public.rls_student_in_class(class_id)
  );


-- ============================================================
-- 7. PRACTICE_SESSIONS
-- ============================================================
ALTER TABLE public.practice_sessions ENABLE ROW LEVEL SECURITY;

-- Student can read their own sessions.
CREATE POLICY practice_sessions_select_own ON public.practice_sessions
  FOR SELECT TO authenticated
  USING (student_id = auth.uid());

-- Teacher can read sessions for students in classes they teach.
CREATE POLICY practice_sessions_select_teacher ON public.practice_sessions
  FOR SELECT TO authenticated
  USING (
    public.rls_is_teacher()
    AND public.rls_teacher_sees_student(student_id)
  );

-- Admin can read all sessions.
CREATE POLICY practice_sessions_select_admin ON public.practice_sessions
  FOR SELECT TO authenticated
  USING (public.rls_is_admin());


-- ============================================================
-- 8. EXERCISE_QUESTIONS — HIGHEST PRIORITY
--
-- ZERO browser access. No policies for anon or authenticated.
-- Only service-role (backend) can read/write this table.
-- This is the primary guard for correct_index.
-- ============================================================
ALTER TABLE public.exercise_questions ENABLE ROW LEVEL SECURITY;


-- ============================================================
-- 9. LEVEL_RECOMMENDATIONS
-- ============================================================
ALTER TABLE public.level_recommendations ENABLE ROW LEVEL SECURITY;

-- Student can read recommendations about themselves.
CREATE POLICY level_recommendations_select_student ON public.level_recommendations
  FOR SELECT TO authenticated
  USING (
    public.rls_is_student()
    AND student_id = auth.uid()
  );

-- Teacher can read/insert recommendations for students in their classes.
CREATE POLICY level_recommendations_select_teacher ON public.level_recommendations
  FOR SELECT TO authenticated
  USING (
    public.rls_is_teacher()
    AND teacher_id = auth.uid()
  );

CREATE POLICY level_recommendations_insert_teacher ON public.level_recommendations
  FOR INSERT TO authenticated
  WITH CHECK (
    public.rls_is_teacher()
    AND teacher_id = auth.uid()
    AND public.rls_teacher_sees_student(student_id)
  );

-- Admin can read all recommendations.
CREATE POLICY level_recommendations_select_admin ON public.level_recommendations
  FOR SELECT TO authenticated
  USING (public.rls_is_admin());

-- Admin can update recommendation status.
CREATE POLICY level_recommendations_update_admin ON public.level_recommendations
  FOR UPDATE TO authenticated
  USING (public.rls_is_admin())
  WITH CHECK (public.rls_is_admin());


-- ============================================================
-- 10. CEFR_LEVELS
-- ============================================================
ALTER TABLE public.cefr_levels ENABLE ROW LEVEL SECURITY;

-- Authenticated users can read the reference catalog.
CREATE POLICY cefr_levels_select_authenticated ON public.cefr_levels
  FOR SELECT TO authenticated
  USING (true);


-- ============================================================
-- END OF MIGRATION
-- ============================================================
