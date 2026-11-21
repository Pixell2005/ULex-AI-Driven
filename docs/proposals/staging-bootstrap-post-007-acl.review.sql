-- NONDEPLOYABLE. Apply after 007 and before 008 in a verified disposable cluster.
BEGIN;
SET LOCAL search_path = pg_catalog;

DO $admission$
BEGIN
  IF current_setting('ulex.staging_bootstrap_disposable', true) IS DISTINCT FROM 'reviewed'
     OR current_user <> 'ulex_offline' OR session_user <> current_user
     OR current_database() <> 'postgres'
     OR inet_server_addr() IS DISTINCT FROM '127.0.0.1'::inet
     OR current_setting('server_version_num')::integer / 10000 <> 17 THEN
    RAISE EXCEPTION 'Post-007 ACL review requires the verified disposable migration creator';
  END IF;
  IF (SELECT count(*) FROM pg_class
      WHERE oid IN (to_regclass('public.materials'), to_regclass('public.registration_provisioning'),
                    to_regclass('public.practice_generation_actions'))
        AND relowner = current_user::regrole AND relrowsecurity AND NOT relforcerowsecurity) <> 3
     OR to_regprocedure('public.guard_material_deletion()') IS NULL
     OR to_regprocedure('public.valid_semantic_review(jsonb,text,integer)') IS NOT NULL
     OR NOT EXISTS (SELECT 1 FROM pg_policy WHERE polrelid = 'public.registrations'::regclass
                    AND polname = 'ulex_stage_registration_no_insert' AND NOT polpermissive) THEN
    RAISE EXCEPTION 'Post-007 ACL review requires the expected owner, RLS and closed intake';
  END IF;
END $admission$;

-- 005/006 journal writers are SECURITY DEFINER. Only saved-task reads need a direct grant.
REVOKE ALL PRIVILEGES ON public.registration_provisioning FROM service_role;
REVOKE INSERT ON public.practice_generation_actions FROM service_role;
GRANT UPDATE (deletion_state) ON public.materials TO service_role;

DO $effective$
BEGIN
  IF has_table_privilege('service_role','public.registration_provisioning',
                         'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
     OR has_any_column_privilege('service_role','public.registration_provisioning','SELECT,INSERT,UPDATE,REFERENCES')
     OR has_table_privilege('service_role','public.practice_generation_actions',
                            'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
     OR has_any_column_privilege('service_role','public.practice_generation_actions','INSERT,UPDATE,REFERENCES')
     OR NOT has_table_privilege('service_role','public.practice_generation_actions','SELECT')
     OR NOT has_column_privilege('service_role','public.materials','deletion_state','UPDATE') THEN
    RAISE EXCEPTION 'Unexpected effective journal or material service ACL';
  END IF;
END $effective$;

COMMIT;
