-- NONDEPLOYABLE. Run before 001, in a verified PostgreSQL 17 disposable cluster only.
BEGIN;
SET LOCAL search_path = pg_catalog;

DO $admission$
BEGIN
  IF current_setting('ulex.staging_bootstrap_disposable', true) IS DISTINCT FROM 'reviewed'
     OR current_user <> 'ulex_offline' OR session_user <> current_user
     OR current_database() <> 'postgres'
     OR inet_server_addr() IS DISTINCT FROM '127.0.0.1'::inet
     OR current_setting('server_version_num')::integer / 10000 <> 17 THEN
    RAISE EXCEPTION 'Default ACL review requires the verified disposable migration creator';
  END IF;
  IF EXISTS (
    SELECT 1 FROM pg_class c
    WHERE c.relnamespace = 'public'::regnamespace
      AND c.relname IN ('cefr_levels','profiles','classes','class_students','registrations','chapters',
        'materials','practice_sessions','exercise_questions','level_recommendations','class_chapters',
        'registration_provisioning','practice_generation_actions')
  ) OR EXISTS (SELECT 1 FROM pg_namespace WHERE nspname LIKE 'ulex\_%')
     OR to_regprocedure('public.rls_is_admin()') IS NOT NULL
     OR to_regprocedure('public.valid_semantic_review(jsonb,text,integer)') IS NOT NULL THEN
    RAISE EXCEPTION 'Default ACL review requires a fresh ULex schema';
  END IF;
  IF EXISTS (
    SELECT 1 FROM pg_roles r
    CROSS JOIN (VALUES ('anon'::name), ('authenticated'::name), ('service_role'::name)) a(role_name)
    WHERE (r.rolname = current_user OR r.rolsuper OR r.rolcreaterole
           OR (a.role_name <> 'service_role' AND (r.rolbypassrls OR r.rolname = 'service_role')))
      AND pg_has_role(a.role_name, r.oid, 'MEMBER')
  ) OR has_schema_privilege('anon','public','CREATE')
     OR has_schema_privilege('authenticated','public','CREATE')
     OR has_schema_privilege('service_role','public','CREATE') THEN
    RAISE EXCEPTION 'API role can create objects or acquire a privileged migration role';
  END IF;
END $admission$;

-- Only remove directly assigned defaults in public for the actual DDL creator.
-- A per-schema revoke cannot subtract global privileges, and no managed schema or role defaults are rewritten.
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL PRIVILEGES ON TABLES FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL PRIVILEGES ON SEQUENCES FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL PRIVILEGES ON FUNCTIONS FROM PUBLIC, anon, authenticated, service_role;

DO $effective$
DECLARE
  unexpected record;
BEGIN
  WITH reachable AS (
    SELECT DISTINCT inherited.oid
    FROM pg_roles actor
    JOIN pg_roles assumed ON pg_has_role(actor.oid, assumed.oid, 'SET')
    JOIN pg_roles inherited ON pg_has_role(assumed.oid, inherited.oid, 'USAGE')
    WHERE actor.rolname IN ('anon','authenticated','service_role')
  )
  SELECT d.defaclobjtype AS kind, d.defaclnamespace = 0 AS global_scope,
         coalesce(r.rolname::text,'PUBLIC') AS grantee, x.privilege_type
  INTO unexpected
  FROM pg_default_acl d
  CROSS JOIN LATERAL aclexplode(nullif(d.defaclacl, '{}'::aclitem[])) x
  LEFT JOIN pg_roles r ON r.oid = x.grantee
  WHERE d.defaclrole = current_user::regrole
    AND d.defaclnamespace IN (0, 'public'::regnamespace)
    AND d.defaclobjtype IN ('r','S','f')
    AND (x.grantee = 0 OR x.grantee IN (SELECT oid FROM reachable))
    -- PostgreSQL's global PUBLIC EXECUTE is preserved. Close it by signature on ULex routines.
    AND NOT (x.grantee = 0 AND d.defaclnamespace = 0 AND d.defaclobjtype = 'f'
             AND x.privilege_type = 'EXECUTE' AND NOT x.is_grantable)
  ORDER BY 1, 2, 3, 4 LIMIT 1;
  IF FOUND THEN
    RAISE EXCEPTION 'Unresolved effective default ACL (kind %, global %, grantee %, privilege %)',
      unexpected.kind, unexpected.global_scope, unexpected.grantee, unexpected.privilege_type;
  END IF;
END $effective$;

COMMIT;
