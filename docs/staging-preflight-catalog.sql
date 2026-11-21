-- ULex staging preflight. SELECT only. Run after separate target authorization.
-- Use a read-only transaction/role and a bounded statement timeout outside this file.
-- Output contains catalog metadata, ACLs and hashes. Do not add raw prosrc or policy expressions.

-- C1. Database identity and supported locale. SQL cannot attest which worker is serving.
SELECT current_setting('server_version') AS server_version, current_setting('server_version_num') AS server_version_num,
       pg_encoding_to_char(d.encoding) AS encoding, d.datlocprovider AS locale_provider,
       d.datcollate AS collation, d.datctype AS ctype, d.datcollversion AS recorded_collation_version,
       pg_database_collation_actual_version(d.oid) AS actual_collation_version,
       to_regprocedure('pg_catalog.sha256(bytea)') IS NOT NULL AS sha256_available,
       current_setting('transaction_read_only') AS transaction_read_only
FROM pg_catalog.pg_database d
WHERE d.datname = current_database();

-- C2. Objects required by the optional aggregate blocks; absence is meaningful.
WITH expected(relation, required_columns) AS (VALUES
  ('supabase_migrations.schema_migrations', ARRAY['version']),
  ('public.practice_sessions', ARRAY['skill','score','cefr_level_at_session','answers','writing_text']),
  ('public.exercise_questions', ARRAY['skill','reading_passage','review_metadata','question_index']),
  ('public.practice_generation_actions', ARRAY['skill','safe_response']),
  ('ulex_generation_private.claims', ARRAY['skill','state','provider_reserved','fence','lease_until']),
  ('ulex_evaluation_private.claims', ARRAY['state','reserved','fence','lease_until']),
  ('public.registrations', ARRAY['status','payment_status','payment_proof_url','assigned_class_id']),
  ('storage.buckets', ARRAY['id','public','file_size_limit','allowed_mime_types'])
)
SELECT relation, c.oid IS NOT NULL AS present, c.relkind AS relation_kind,
       row_security_active(c.oid) AS rls_applies_to_audit_role,
       EXISTS (SELECT 1 FROM pg_catalog.pg_inherits i WHERE i.inhparent = c.oid) AS has_children,
       ARRAY(SELECT needed FROM unnest(required_columns) AS u(needed)
             WHERE NOT EXISTS (SELECT 1 FROM pg_catalog.pg_attribute a
                               WHERE a.attrelid = c.oid AND a.attname = needed
                                 AND a.attnum > 0 AND NOT a.attisdropped)
             ORDER BY needed) AS missing_columns
FROM expected
LEFT JOIN pg_catalog.pg_namespace n ON n.nspname = split_part(relation,'.',1)
LEFT JOIN pg_catalog.pg_class c ON c.relnamespace = n.oid AND c.relname = split_part(relation,'.',2)
ORDER BY relation;

-- C3. Exact signatures and named arguments. Compare body pins with the offline manifest.
-- Also include extra overloads and private functions to identify partial apply or unexpected RPCs.
WITH expected(schema_name, routine_name) AS (VALUES
  ('public','assert_generation_access'), ('public','recover_generated_practice'),
  ('public','persist_generated_practice'), ('public','claim_practice_generation'),
  ('public','touch_practice_generation'), ('public','finish_practice_generation'), ('public','persist_claimed_practice'),
  ('public','claim_practice_evaluation'), ('public','touch_practice_evaluation'),
  ('public','complete_claimed_evaluation'), ('public','finish_practice_evaluation'), ('public','read_practice_evaluation_status'),
  ('public','valid_semantic_review'), ('public','coordinate_speaking_generation'), ('public','prepare_speaking_generation'),
  ('public','begin_registration_approval'), ('public','complete_registration_approval'),
  ('public','rls_is_active_role'), ('public','rls_is_admin'), ('public','rls_is_student'), ('public','rls_is_teacher'),
  ('public','rls_student_in_class'), ('public','rls_teacher_of_class'), ('public','rls_teacher_sees_student'),
  ('public','list_class_chapters'), ('public','create_class_chapter'), ('public','delete_class_chapter')
), names AS (
  SELECT * FROM expected
  UNION
  SELECT n.nspname::text, p.proname::text FROM pg_catalog.pg_proc p
  JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
  WHERE n.nspname IN ('ulex_generation_private','ulex_evaluation_private','ulex_approval_private',
                       'ulex_chapter_private','ulex_account_private')
)
SELECT names.schema_name, names.routine_name, p.oid IS NOT NULL AS present,
       pg_get_function_identity_arguments(p.oid) AS identity_arguments, p.proargnames AS argument_names,
       pg_get_function_result(p.oid) AS return_type, p.pronargdefaults AS default_count,
       count(p.oid) OVER (PARTITION BY names.schema_name,names.routine_name) AS overload_count,
       md5(p.prosrc) AS body_md5,
       encode(sha256(convert_to(p.prosrc,'UTF8')),'hex') AS body_sha256,
       CASE WHEN p.prokind IN ('f','p','w') THEN md5(pg_get_functiondef(p.oid)) END AS definition_md5,
       pg_get_userbyid(p.proowner) AS owner, l.lanname AS language, p.prokind AS kind, p.provolatile AS volatility,
       p.prosecdef AS security_definer, p.proisstrict AS strict, p.proretset AS returns_set,
       p.proconfig = ARRAY['search_path=""'] AS empty_path_only,
       ARRAY(SELECT split_part(setting, '=', 1) FROM unnest(p.proconfig) AS cfg(setting)
             ORDER BY 1) AS setting_names,
       EXISTS (SELECT 1 FROM aclexplode(coalesce(p.proacl, acldefault('f',p.proowner))) a
               WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE') AS public_execute,
       has_function_privilege(to_regrole('anon'), p.oid, 'EXECUTE') AS anon_execute,
       has_function_privilege(to_regrole('authenticated'), p.oid, 'EXECUTE') AS authenticated_execute,
       has_function_privilege(to_regrole('service_role'), p.oid, 'EXECUTE') AS service_execute,
       ARRAY(SELECT role FROM unnest(ARRAY['anon','authenticated','service_role']) r(role)
             WHERE has_function_privilege(to_regrole(r.role),p.oid,'EXECUTE WITH GRANT OPTION')
             ORDER BY role) AS api_grant_options
FROM names
LEFT JOIN pg_catalog.pg_namespace n ON n.nspname = names.schema_name
LEFT JOIN pg_catalog.pg_proc p ON p.pronamespace = n.oid AND p.proname = names.routine_name
LEFT JOIN pg_catalog.pg_language l ON l.oid = p.prolang
ORDER BY 1, 2, 4;

-- C4. CHECK dependencies and direct dependants of routines that may be wrapped.
-- pg_depend cannot list calls embedded in PL/pgSQL bodies or external applications.
WITH validator AS (SELECT to_regprocedure('public.valid_semantic_review(jsonb,text,integer)')::oid AS oid)
SELECT c.conname, c.convalidated AS validated, md5(pg_get_constraintdef(c.oid)) AS definition_md5,
       EXISTS (SELECT 1 FROM pg_catalog.pg_depend d, validator v
               WHERE d.classid = 'pg_catalog.pg_constraint'::regclass AND d.objid = c.oid
                 AND d.refclassid = 'pg_catalog.pg_proc'::regclass AND d.refobjid = v.oid AND d.deptype = 'n')
         AS depends_on_active_validator
FROM pg_catalog.pg_constraint c
WHERE c.conrelid = to_regclass('public.exercise_questions') AND c.contype = 'c'
  AND c.conname = 'exercise_questions_semantic_review_valid';

SELECT n.nspname AS schema_name, p.proname AS routine_name,
       pg_get_function_identity_arguments(p.oid) AS identity_arguments,
       d.classid::regclass::text AS dependant_catalog, d.deptype AS dependency_type, count(d.objid) AS dependants
FROM pg_catalog.pg_proc p
JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
LEFT JOIN pg_catalog.pg_depend d ON d.refclassid = 'pg_catalog.pg_proc'::regclass AND d.refobjid = p.oid
WHERE n.nspname IN ('public','ulex_generation_private') AND p.proname IN
      ('valid_semantic_review','persist_core','claim_practice_generation','touch_practice_generation',
       'finish_practice_generation','persist_claimed_practice')
GROUP BY n.nspname,p.proname,p.oid,d.classid,d.deptype ORDER BY 1,2,3,4,5;

-- C5. Role elevation. App Student/Teacher/Admin all use authenticated; their profiles drive RLS.
-- MEMBER shows the role graph; SET captures grant chains allowing SET ROLE on PostgreSQL 17+.
WITH sources AS (
  SELECT oid,rolname FROM pg_catalog.pg_roles
  WHERE rolname IN ('anon','authenticated','service_role','authenticator')
)
SELECT s.rolname AS api_role, t.rolname AS reachable_role, t.rolsuper, t.rolbypassrls,
       t.rolcreaterole, pg_has_role(s.oid,t.oid,'USAGE') AS inherits_privileges,
       pg_has_role(s.oid,t.oid,'SET') AS can_set_role
FROM sources s CROSS JOIN pg_catalog.pg_roles t
WHERE pg_has_role(s.oid,t.oid,'MEMBER') ORDER BY 1,2;

-- C6. Effective table privileges (inherited and PUBLIC grants included), plus explicit PUBLIC ACL.
-- This inventory includes dangerous non-row privileges, which RLS cannot contain.
WITH wanted(schema_name, relation_name) AS (VALUES
  ('public','profiles'), ('public','registrations'), ('public','registration_provisioning'),
  ('public','classes'), ('public','class_students'), ('public','chapters'), ('public','class_chapters'),
  ('public','materials'), ('public','level_recommendations'), ('public','practice_sessions'),
  ('public','exercise_questions'), ('public','practice_generation_actions'),
  ('storage','objects'), ('storage','buckets'),
  ('ulex_generation_private','claims'), ('ulex_evaluation_private','claims'),
  ('ulex_approval_private','storage_origin')
), actors(role_name) AS (VALUES ('anon'), ('authenticated'), ('service_role'), ('authenticator'))
SELECT w.schema_name, w.relation_name, c.oid IS NOT NULL AS present, pg_get_userbyid(c.relowner) AS owner,
       c.relrowsecurity AS rls, c.relforcerowsecurity AS force_rls, a.role_name,
       to_regrole(a.role_name) IS NOT NULL AS role_present,
       ARRAY(SELECT privilege FROM unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE',
               'REFERENCES','TRIGGER','MAINTAIN']) AS p(privilege)
             WHERE has_table_privilege(to_regrole(a.role_name), c.oid, privilege) ORDER BY privilege) AS effective,
       ARRAY(SELECT privilege FROM unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE',
               'REFERENCES','TRIGGER','MAINTAIN']) AS p(privilege)
             WHERE has_table_privilege(to_regrole(a.role_name), c.oid, privilege || ' WITH GRANT OPTION')
             ORDER BY privilege) AS effective_grant_options,
       ARRAY(SELECT acl.privilege_type FROM aclexplode(coalesce(c.relacl, acldefault('r',c.relowner))) acl
             WHERE acl.grantee = 0 ORDER BY acl.privilege_type) AS explicit_public
FROM wanted w CROSS JOIN actors a
LEFT JOIN pg_catalog.pg_namespace n ON n.nspname = w.schema_name
LEFT JOIN pg_catalog.pg_class c ON c.relnamespace = n.oid AND c.relname = w.relation_name
ORDER BY 1,2,6;

-- C7. Column privileges. Report per-column grants and effective SELECT/INSERT/UPDATE/REFERENCES
-- when a table-level privilege does not already cover the entire column set.
WITH actors(role_name) AS (VALUES ('anon'), ('authenticated'), ('service_role'), ('authenticator'))
SELECT n.nspname AS schema_name, c.relname AS relation_name, a.attname AS column_name,
       ARRAY(SELECT x.privilege_type FROM aclexplode(a.attacl) x WHERE x.grantee = 0 ORDER BY 1) AS public_column_acl,
       ARRAY(SELECT actor.role_name || ':' || p.privilege FROM actors actor
             CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','REFERENCES']) p(privilege)
             WHERE has_column_privilege(to_regrole(actor.role_name),c.oid,a.attnum,p.privilege)
               AND NOT has_table_privilege(to_regrole(actor.role_name),c.oid,p.privilege)
             ORDER BY 1) AS effective_without_table_grant,
       ARRAY(SELECT actor.role_name || ':' || p.privilege FROM actors actor
             CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','REFERENCES']) p(privilege)
             WHERE has_column_privilege(to_regrole(actor.role_name),c.oid,a.attnum,p.privilege || ' WITH GRANT OPTION')
               AND NOT has_table_privilege(to_regrole(actor.role_name),c.oid,p.privilege || ' WITH GRANT OPTION')
             ORDER BY 1) AS grant_options_without_table_grant
FROM pg_catalog.pg_attribute a
JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
WHERE a.attnum > 0 AND NOT a.attisdropped AND (
  (n.nspname = 'public' AND c.relname IN ('profiles','registrations','registration_provisioning','classes',
    'class_students','chapters','class_chapters','materials','level_recommendations','practice_sessions',
    'exercise_questions','practice_generation_actions'))
  OR (n.nspname = 'storage' AND c.relname IN ('objects','buckets'))
  OR n.nspname IN ('ulex_generation_private','ulex_evaluation_private','ulex_approval_private')
) ORDER BY 1,2,a.attnum;

-- C8. Policies and triggers. Hash bodies without exporting text or trigger arguments.
SELECT schemaname, tablename, policyname, permissive, roles, cmd,
       md5(qual) AS using_md5, md5(with_check) AS with_check_md5,
       coalesce(qual || ' ', '') || coalesce(with_check, '') LIKE '%payment-proofs%' AS mentions_proof_bucket,
       coalesce(qual || ' ', '') || coalesce(with_check, '') LIKE '%materials%' AS mentions_materials
FROM pg_catalog.pg_policies
WHERE (schemaname = 'storage' AND tablename IN ('objects','buckets'))
   OR (schemaname = 'public' AND tablename IN ('profiles','registrations','registration_provisioning','classes',
       'class_students','chapters','class_chapters','materials','level_recommendations','practice_sessions',
       'exercise_questions','practice_generation_actions'))
   OR schemaname IN ('ulex_generation_private','ulex_evaluation_private','ulex_approval_private')
ORDER BY 1,2,3;

SELECT n.nspname AS schema_name, c.relname AS relation_name, t.tgname AS trigger_name, t.tgenabled,
       t.tgfoid::regprocedure::text AS routine, md5(pg_get_triggerdef(t.oid)) AS definition_md5
FROM pg_catalog.pg_trigger t
JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
WHERE NOT t.tgisinternal AND (
  (n.nspname = 'public' AND c.relname IN ('registrations','registration_provisioning','profiles',
    'practice_sessions','exercise_questions','practice_generation_actions'))
  OR (n.nspname = 'storage' AND c.relname IN ('objects','buckets'))
  OR n.nspname IN ('ulex_generation_private','ulex_evaluation_private')
) ORDER BY 1,2,3;

-- C9. All browser-executable SECURITY DEFINER routines in public/storage/private schemas.
-- Review unknown functions even when they are missing from the known RPC list.
SELECT n.nspname AS schema_name, p.proname, pg_get_function_identity_arguments(p.oid) AS identity_arguments,
       pg_get_userbyid(p.proowner) AS owner, md5(p.prosrc) AS body_md5,
       has_function_privilege(to_regrole('anon'),p.oid,'EXECUTE') AS anon_execute,
       has_function_privilege(to_regrole('authenticated'),p.oid,'EXECUTE') AS authenticated_execute
FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
WHERE p.prosecdef AND (n.nspname IN ('public','storage') OR n.nspname LIKE 'ulex%')
  AND (has_function_privilege(to_regrole('anon'),p.oid,'EXECUTE')
       OR has_function_privilege(to_regrole('authenticated'),p.oid,'EXECUTE'))
ORDER BY 1,2,3;

-- C10. Exposure hints only. Session settings are not authoritative for hosted PostgREST.
WITH names(schema_name) AS (
  SELECT unnest(ARRAY['public','graphql_public','storage','auth','ulex_generation_private',
                      'ulex_evaluation_private','ulex_approval_private','ulex_chapter_private'])
  UNION SELECT nspname::text FROM pg_catalog.pg_namespace WHERE nspname LIKE 'ulex%'
), actors(role_name) AS (VALUES ('anon'), ('authenticated'), ('service_role'), ('authenticator'))
SELECT x.schema_name, n.oid IS NOT NULL AS present, a.role_name,
       has_schema_privilege(to_regrole(a.role_name),n.oid,'USAGE') AS effective_usage,
       has_schema_privilege(to_regrole(a.role_name),n.oid,'CREATE') AS effective_create,
       ARRAY(SELECT acl.privilege_type FROM aclexplode(coalesce(n.nspacl,acldefault('n',n.nspowner))) acl
             WHERE acl.grantee = 0 ORDER BY 1) AS explicit_public
FROM names x CROSS JOIN actors a LEFT JOIN pg_catalog.pg_namespace n ON n.nspname = x.schema_name
ORDER BY 1,3;

-- Only installed schema names and counts of unmatched entries are returned, never raw GUC values.
WITH hints(scope, role_scope, setting_name, hint) AS (
  SELECT 'SQL session', 'current role', key, current_setting(key,true)
  FROM unnest(ARRAY['pgrst.db_schemas','pgrst.db_extra_search_path']) k(key)
  UNION ALL
  SELECT CASE WHEN s.setdatabase = 0 THEN 'all databases' ELSE 'current database' END,
         CASE WHEN s.setrole = 0 THEN 'all roles' ELSE 'authenticator' END,
         split_part(cfg.setting,'=',1), substring(cfg.setting FROM position('=' IN cfg.setting) + 1)
  FROM pg_catalog.pg_db_role_setting s CROSS JOIN LATERAL unnest(s.setconfig) cfg(setting)
  WHERE s.setdatabase IN (0,(SELECT oid FROM pg_catalog.pg_database WHERE datname = current_database()))
    AND (s.setrole = 0 OR s.setrole = to_regrole('authenticator')::oid)
    AND split_part(cfg.setting,'=',1) IN ('pgrst.db_schemas','pgrst.db_extra_search_path')
)
SELECT scope, role_scope, setting_name, hint IS NOT NULL AS configured,
       ARRAY(SELECT n.nspname FROM unnest(string_to_array(hint,',')) part(value)
             JOIN pg_catalog.pg_namespace n ON n.nspname = btrim(part.value,' "')) AS installed_schemas,
       (SELECT count(*) FROM unnest(string_to_array(hint,',')) part(value)
        WHERE NOT EXISTS (SELECT 1 FROM pg_catalog.pg_namespace n WHERE n.nspname = btrim(part.value,' "')))
         AS unresolved_entries
FROM hints ORDER BY 1,2,3;

-- C11. Views can expose reads or writes on a sensitive base table through a different owner/ACL.
-- Follow catalog-tracked view dependencies through nested views.
WITH RECURSIVE sensitive AS (
  SELECT c.oid FROM pg_catalog.pg_class c
  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
  WHERE (n.nspname,c.relname) IN (
    ('public','profiles'), ('public','class_students'), ('public','practice_sessions'),
    ('public','exercise_questions'), ('public','practice_generation_actions'), ('public','registrations'),
    ('public','registration_provisioning'), ('storage','objects'), ('storage','buckets'),
    ('ulex_generation_private','claims'), ('ulex_evaluation_private','claims'))
  UNION
  SELECT v.oid FROM sensitive base
  JOIN pg_catalog.pg_depend d ON d.refclassid = 'pg_catalog.pg_class'::regclass AND d.refobjid = base.oid
                            AND d.classid = 'pg_catalog.pg_rewrite'::regclass
  JOIN pg_catalog.pg_rewrite r ON r.oid = d.objid
  JOIN pg_catalog.pg_class v ON v.oid = r.ev_class AND v.relkind IN ('v','m')
)
SELECT n.nspname AS schema_name, c.relname AS view_name, c.relkind AS kind,
       pg_get_userbyid(c.relowner) AS owner, md5(pg_get_viewdef(c.oid)) AS definition_md5,
       coalesce(c.reloptions @> ARRAY['security_invoker=true'],false) AS security_invoker,
       has_any_column_privilege(to_regrole('anon'),c.oid,'SELECT') AS anon_select,
       has_any_column_privilege(to_regrole('authenticated'),c.oid,'SELECT') AS authenticated_select,
       has_any_column_privilege(to_regrole('anon'),c.oid,'INSERT,UPDATE')
         OR has_table_privilege(to_regrole('anon'),c.oid,'DELETE') AS anon_write,
       has_any_column_privilege(to_regrole('authenticated'),c.oid,'INSERT,UPDATE')
         OR has_table_privilege(to_regrole('authenticated'),c.oid,'DELETE') AS authenticated_write
FROM sensitive s JOIN pg_catalog.pg_class c ON c.oid = s.oid AND c.relkind IN ('v','m')
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
ORDER BY 1,2;
