-- NONDEPLOYABLE. Fresh staging bootstrap review, disposable PostgreSQL only.
-- Order: after 001 and 002, before 003 can enable browser proof uploads.
BEGIN;
SET LOCAL search_path = pg_catalog;
DO $admission$
BEGIN
  IF current_setting('ulex.staging_bootstrap_disposable', true) IS DISTINCT FROM 'reviewed'
     OR current_user <> 'ulex_offline' OR current_database() <> 'postgres'
     OR inet_server_addr() IS DISTINCT FROM '127.0.0.1'::inet
     OR current_setting('server_version_num')::integer / 10000 <> 17 THEN
    RAISE EXCEPTION 'Staging bootstrap access is restricted to the verified disposable review';
  END IF;
  IF (SELECT count(*) FROM storage.buckets WHERE id IN ('materials','payment-proofs') AND NOT public) <> 2
     OR EXISTS (SELECT 1 FROM storage.objects WHERE bucket_id IN ('materials','payment-proofs'))
     OR EXISTS (SELECT 1 FROM public.registrations)
     OR EXISTS (SELECT 1 FROM pg_policy WHERE polrelid IN ('storage.objects'::regclass,'storage.buckets'::regclass))
     OR NOT (SELECT relrowsecurity FROM pg_class WHERE oid = 'public.registrations'::regclass) THEN
    RAISE EXCEPTION 'Expected fresh empty private buckets and fresh 002 registrations';
  END IF;
  IF EXISTS (
    SELECT 1 FROM pg_roles r CROSS JOIN (VALUES ('anon'),('authenticated')) AS b(name)
    WHERE pg_has_role(b.name, r.oid, 'MEMBER') AND (
      r.rolsuper OR r.rolbypassrls OR r.rolcreaterole OR r.rolname = 'service_role'
      OR r.oid IN (SELECT relowner FROM pg_class WHERE oid IN
                   ('public.registrations'::regclass,'storage.objects'::regclass,'storage.buckets'::regclass)))
  ) THEN
    RAISE EXCEPTION 'Browser role can acquire an elevated role or object owner';
  END IF;
END
$admission$;

-- A closed intake denies all direct browser writes, including direct Admin Reject.
-- 013 approval uses its separate authorized SECURITY DEFINER transaction.
REVOKE ALL PRIVILEGES ON public.registrations FROM PUBLIC, anon, authenticated;
DO $column_acl$
DECLARE
  col name;
  relation text;
BEGIN
  FOR col IN SELECT attname FROM pg_attribute
             WHERE attrelid = 'public.registrations'::regclass AND attnum > 0 AND NOT attisdropped LOOP
    EXECUTE format('REVOKE ALL PRIVILEGES (%I) ON public.registrations FROM PUBLIC, anon, authenticated', col);
  END LOOP;
  FOREACH relation IN ARRAY ARRAY['storage.objects','storage.buckets'] LOOP
    FOR col IN SELECT attname FROM pg_attribute WHERE attrelid = relation::regclass
               AND attnum > 0 AND NOT attisdropped LOOP
      EXECUTE format('REVOKE REFERENCES (%I) ON %s FROM PUBLIC, anon, authenticated', col, relation);
    END LOOP;
  END LOOP;
END
$column_acl$;
GRANT SELECT ON public.registrations TO authenticated;

-- 002 relies on PostgreSQL's built-in PUBLIC EXECUTE for its helpers. Restrict
-- these exact signatures without changing global defaults for managed schemas.
REVOKE EXECUTE ON FUNCTION public.rls_user_role(), public.rls_is_active_role(text),
  public.rls_is_admin(), public.rls_is_teacher(), public.rls_is_student(),
  public.rls_student_in_class(uuid), public.rls_teacher_of_class(uuid),
  public.rls_teacher_sees_student(uuid) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.rls_is_admin(), public.rls_is_teacher(), public.rls_is_student(),
  public.rls_student_in_class(uuid), public.rls_teacher_of_class(uuid),
  public.rls_teacher_sees_student(uuid) TO authenticated;

-- Browser writes follow the current Class form and Teacher recommendation form.
-- Backend-mediated materials, approval and recommendation decisions have no direct DML.
REVOKE INSERT, UPDATE ON public.classes, public.level_recommendations FROM authenticated;
REVOKE INSERT, DELETE ON public.materials FROM authenticated;
GRANT INSERT (name, description, teacher_id, capacity, status), UPDATE (name, description, teacher_id)
  ON public.classes TO authenticated;
GRANT INSERT (student_id, teacher_id, current_level, recommended_level, reason, status, performance_snapshot, trend_note)
  ON public.level_recommendations TO authenticated;

CREATE POLICY ulex_stage_registration_admin_read ON public.registrations AS RESTRICTIVE
  FOR SELECT TO anon, authenticated USING (public.rls_is_admin());
CREATE POLICY ulex_stage_registration_no_insert ON public.registrations AS RESTRICTIVE
  FOR INSERT TO anon, authenticated WITH CHECK (false);
CREATE POLICY ulex_stage_registration_no_update ON public.registrations AS RESTRICTIVE
  FOR UPDATE TO anon, authenticated USING (false) WITH CHECK (false);
CREATE POLICY ulex_stage_registration_no_delete ON public.registrations AS RESTRICTIVE
  FOR DELETE TO anon, authenticated USING (false);

-- These names survive 003's legacy policy cleanup. USING and WITH CHECK cover moves
-- into or out of protected buckets, including an upsert against an existing object.
ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY;
ALTER TABLE storage.buckets ENABLE ROW LEVEL SECURITY;
CREATE POLICY ulex_stage_object_deny ON storage.objects AS RESTRICTIVE FOR ALL TO anon, authenticated
  USING (bucket_id NOT IN ('materials','payment-proofs'))
  WITH CHECK (bucket_id NOT IN ('materials','payment-proofs'));
CREATE POLICY ulex_stage_bucket_deny ON storage.buckets AS RESTRICTIVE FOR ALL TO anon, authenticated
  USING (id NOT IN ('materials','payment-proofs'))
  WITH CHECK (id NOT IN ('materials','payment-proofs'));
REVOKE TRUNCATE, REFERENCES, TRIGGER, MAINTAIN ON storage.objects, storage.buckets FROM PUBLIC, anon, authenticated;

-- Baseline grants for backend and Edge routes with automatic exposure OFF.
-- 005/006/010/012 retain responsibility for grants on their new tables/RPCs.
GRANT USAGE ON SCHEMA public, storage TO service_role;
GRANT SELECT ON public.profiles, public.classes, public.class_students, public.chapters, public.materials,
  public.practice_sessions, public.exercise_questions, public.registrations TO service_role;
GRANT INSERT (id, name, email, role, phone, status) ON public.profiles TO service_role;
GRANT UPDATE (name, nim, phone, cefr_level, status) ON public.profiles TO service_role;
GRANT INSERT, DELETE ON public.class_students, public.materials TO service_role;
-- The guarded post-007 companion handles deletion_state and the 005/006 journals.
GRANT UPDATE (score, feedback, strengths, improvements, score_breakdown, writing_text, duration_seconds, answers)
  ON public.practice_sessions TO service_role;
GRANT SELECT ON storage.buckets TO service_role;
GRANT SELECT, INSERT, DELETE ON storage.objects TO service_role;

DO $effective_acl$
DECLARE
  browser text;
BEGIN
  FOREACH browser IN ARRAY ARRAY['anon','authenticated'] LOOP
    IF has_table_privilege(browser,'public.registrations','INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
       OR has_any_column_privilege(browser,'public.registrations','INSERT,UPDATE,REFERENCES')
       OR EXISTS (
         SELECT 1 FROM unnest(ARRAY['storage.objects','storage.buckets']) AS s(relation)
         WHERE has_table_privilege(browser,s.relation,'TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
            OR has_any_column_privilege(browser,s.relation,'REFERENCES')
       ) THEN
      RAISE EXCEPTION 'Unresolved inherited registration or Storage privilege';
    END IF;
  END LOOP;
END
$effective_acl$;
COMMIT;
