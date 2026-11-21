-- NONDEPLOYABLE. Disposable PostgreSQL 17 review only.
-- Changes only browser privileges and two SELECT policies on practice_sessions.
BEGIN;
SET LOCAL search_path = '';

DO $preflight$
BEGIN
  IF current_setting('ulex.practice_read_disposable', true) IS DISTINCT FROM 'reviewed'
     OR current_database() <> 'postgres' OR current_user <> 'ulex_offline'
     OR host(inet_server_addr()) IS DISTINCT FROM '127.0.0.1'
     OR current_setting('server_version_num')::integer < 170000 THEN
    RAISE EXCEPTION 'Practice read isolation requires an identified disposable PostgreSQL cluster';
  END IF;
END
$preflight$;

LOCK TABLE public.practice_sessions IN SHARE ROW EXCLUSIVE MODE;

DO $preflight$
DECLARE
  expected_policies text[] := ARRAY['practice_sessions_select_admin',
    'practice_sessions_select_own','practice_sessions_select_teacher'];
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_class
    WHERE oid = 'public.practice_sessions'::regclass AND relrowsecurity
      AND NOT pg_has_role('authenticated', relowner, 'MEMBER')
      AND NOT pg_has_role('anon', relowner, 'MEMBER')
  ) OR EXISTS (
    SELECT 1 FROM pg_catalog.pg_roles
    WHERE rolname IN ('authenticated','anon') AND (rolsuper OR rolbypassrls)
  ) OR (
    SELECT array_agg(polname::text ORDER BY polname::text)
    FROM pg_catalog.pg_policy WHERE polrelid = 'public.practice_sessions'::regclass
  ) IS DISTINCT FROM expected_policies OR EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy
    WHERE polrelid = 'public.practice_sessions'::regclass
      AND (polcmd <> 'r' OR NOT polpermissive OR polroles <> ARRAY['authenticated'::regrole::oid])
  ) OR NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy
    WHERE polrelid = 'public.practice_sessions'::regclass
      AND polname = 'practice_sessions_select_admin'
      AND pg_get_expr(polqual, polrelid) = 'public.rls_is_admin()'
  ) THEN
    RAISE EXCEPTION 'Unexpected practice session RLS baseline';
  END IF;
END
$preflight$;

ALTER POLICY practice_sessions_select_own ON public.practice_sessions
  USING (public.rls_is_student() AND student_id = auth.uid());

ALTER POLICY practice_sessions_select_teacher ON public.practice_sessions
  USING (
    public.rls_is_teacher() AND score IS NOT NULL AND EXISTS (
      SELECT 1 FROM public.materials AS material
      JOIN public.class_students AS membership ON membership.class_id = material.class_id
      WHERE material.id = practice_sessions.material_id
        AND membership.student_id = practice_sessions.student_id
        AND public.rls_teacher_of_class(material.class_id)
    )
  );

REVOKE ALL PRIVILEGES ON TABLE public.practice_sessions FROM PUBLIC, anon, authenticated;
DO $columns$
DECLARE columns text;
BEGIN
  SELECT string_agg(quote_ident(attname), ', ' ORDER BY attnum) INTO STRICT columns
  FROM pg_catalog.pg_attribute
  WHERE attrelid = 'public.practice_sessions'::regclass AND attnum > 0 AND NOT attisdropped;
  EXECUTE format('REVOKE ALL PRIVILEGES (%s) ON TABLE public.practice_sessions FROM PUBLIC, anon, authenticated', columns);
END
$columns$;

GRANT SELECT (id, student_id, material_id, skill, cefr_level_at_session, score, created_at,
  duration_seconds, feedback, strengths, improvements, score_breakdown)
  ON public.practice_sessions TO authenticated;

DO $effective$
DECLARE
  relation regclass := 'public.practice_sessions'::regclass;
  readable name[] := ARRAY['id','student_id','material_id','skill','cefr_level_at_session',
    'score','created_at','duration_seconds','feedback','strengths','improvements','score_breakdown'];
  browser name;
BEGIN
  FOREACH browser IN ARRAY ARRAY['anon','authenticated']::name[] LOOP
    IF has_table_privilege(browser, relation, 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
       OR has_any_column_privilege(browser, relation, 'INSERT,UPDATE,REFERENCES')
       OR EXISTS (
         SELECT 1 FROM pg_catalog.pg_attribute
         WHERE attrelid = relation AND attnum > 0 AND NOT attisdropped
           AND has_column_privilege(browser, relation, attnum, 'SELECT')
               IS DISTINCT FROM (browser = 'authenticated' AND attname = ANY (readable))
       ) THEN
      RAISE EXCEPTION 'Unexpected effective practice session privilege for %', browser;
    END IF;
  END LOOP;
  IF NOT has_table_privilege('service_role', relation, 'SELECT')
     OR NOT has_table_privilege('service_role', relation, 'INSERT')
     OR NOT has_table_privilege('service_role', relation, 'UPDATE')
     OR NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'service_role' AND rolbypassrls) THEN
    RAISE EXCEPTION 'Backend practice session privilege unavailable';
  END IF;
END
$effective$;

COMMIT;
