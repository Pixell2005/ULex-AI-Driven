-- Read only. After 013 and before any separate practice-session read isolation.
-- Expected result: zero rows. This verifies the closed bootstrap phase, not API release.
WITH expected(name, readable, insert_columns, update_columns) AS (VALUES
  ('cefr_levels',true,'{}'::text[],'{}'::text[]), ('profiles',true,'{}','{}'),
  ('classes',true,ARRAY['name','description','teacher_id','capacity','status'],ARRAY['name','description','teacher_id']),
  ('class_students',true,'{}','{}'), ('registrations',true,'{}','{}'),
  ('chapters',true,'{}','{}'), ('class_chapters',true,'{}','{}'), ('materials',true,'{}','{}'),
  ('practice_sessions',true,'{}','{}'), ('exercise_questions',false,'{}','{}'),
  ('level_recommendations',true,ARRAY['student_id','teacher_id','current_level','recommended_level','reason',
     'status','performance_snapshot','trend_note'],'{}'),
  ('registration_provisioning',false,'{}','{}'), ('practice_generation_actions',false,'{}','{}')
), relations AS (
  SELECT e.*, c.oid, c.relkind, c.relowner, c.relrowsecurity, c.relforcerowsecurity
  FROM expected e LEFT JOIN pg_catalog.pg_class c ON c.relnamespace = 'public'::regnamespace AND c.relname = e.name
), roles AS (
  SELECT actor.rolname AS browser, assumed.oid AS actor, assumed.oid = actor.oid AS direct
  FROM pg_catalog.pg_roles actor JOIN pg_catalog.pg_roles assumed ON pg_has_role(actor.oid, assumed.oid, 'SET')
  WHERE actor.rolname IN ('anon','authenticated')
), expected_rpcs(signature) AS (VALUES
  ('public.rls_is_admin()'), ('public.rls_is_teacher()'), ('public.rls_is_student()'),
  ('public.rls_student_in_class(uuid)'), ('public.rls_teacher_of_class(uuid)'),
  ('public.rls_teacher_sees_student(uuid)'), ('public.review_level_recommendation(uuid,text)'),
  ('public.begin_registration_approval(uuid,uuid)'), ('public.complete_registration_approval(uuid,uuid,uuid)'),
  ('public.list_class_chapters(uuid)'), ('public.create_class_chapter(uuid,text)'),
  ('public.delete_class_chapter(uuid,uuid)')
), issues AS (
  SELECT name AS object_name, 'missing table, wrong owner or unexpected RLS' AS issue
  FROM relations WHERE relkind IS DISTINCT FROM 'r' OR relowner IS DISTINCT FROM current_user::regrole::oid
    OR NOT relrowsecurity OR relforcerowsecurity
  UNION ALL
  SELECT name, format('%s table %s', browser, privilege)
  FROM relations CROSS JOIN roles
  CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER','MAINTAIN']) p(privilege)
  WHERE (has_table_privilege(actor, oid, privilege) AND NOT (browser = 'authenticated' AND readable AND privilege = 'SELECT'))
     OR (direct AND browser = 'authenticated' AND readable AND privilege = 'SELECT'
         AND NOT has_table_privilege(actor, oid, privilege))
     OR has_table_privilege(actor, oid, privilege || ' WITH GRANT OPTION')
  UNION ALL
  SELECT name || '.' || attname, format('%s column %s', browser, privilege)
  FROM relations JOIN pg_catalog.pg_attribute a ON a.attrelid = relations.oid AND attnum > 0 AND NOT attisdropped
  CROSS JOIN roles CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','REFERENCES']) p(privilege)
  CROSS JOIN LATERAL (SELECT browser = 'authenticated' AND ((privilege = 'SELECT' AND readable)
    OR (privilege = 'INSERT' AND attname = ANY (insert_columns))
    OR (privilege = 'UPDATE' AND attname = ANY (update_columns))) AS allowed) acl
  WHERE (has_column_privilege(actor, relations.oid, attnum, privilege) AND NOT allowed)
     OR (direct AND allowed AND NOT has_column_privilege(actor, relations.oid, attnum, privilege))
     OR has_column_privilege(actor, relations.oid, attnum, privilege || ' WITH GRANT OPTION')
  UNION ALL
  SELECT signature, 'missing approved authenticated EXECUTE'
  FROM expected_rpcs WHERE NOT coalesce(has_function_privilege('authenticated',to_regprocedure(signature),'EXECUTE'), false)
  UNION ALL
  SELECT p.oid::regprocedure::text, format('unexpected %s function EXECUTE', browser)
  FROM pg_catalog.pg_proc p CROSS JOIN roles
  WHERE p.pronamespace = 'public'::regnamespace AND p.proowner = current_user::regrole
    AND (has_function_privilege(actor,p.oid,'EXECUTE WITH GRANT OPTION') OR (has_function_privilege(actor,p.oid,'EXECUTE')
         AND (browser = 'anon' OR NOT EXISTS (SELECT 1 FROM expected_rpcs WHERE to_regprocedure(signature) = p.oid))))
  UNION ALL
  SELECT s.oid::regclass::text, format('unexpected %s sequence privilege', browser)
  FROM pg_catalog.pg_class s CROSS JOIN roles
  WHERE s.relnamespace = 'public'::regnamespace AND s.relkind = 'S' AND s.relowner = current_user::regrole
    AND has_sequence_privilege(actor,s.oid,'USAGE,SELECT,UPDATE')
)
SELECT object_name, issue FROM issues ORDER BY 1,2;
