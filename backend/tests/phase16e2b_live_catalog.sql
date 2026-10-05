BEGIN READ ONLY;
SELECT pg_catalog.jsonb_build_object(
 'zeroTargetAbsent', NOT EXISTS (SELECT 1 FROM public.registrations WHERE id='00000000-0000-0000-0000-000000000000')
   AND NOT EXISTS (SELECT 1 FROM public.level_recommendations WHERE id='00000000-0000-0000-0000-000000000000')
   AND NOT EXISTS (SELECT 1 FROM public.materials WHERE id='00000000-0000-0000-0000-000000000000'),
 'functions', (SELECT pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object(
   'name',p.proname,'arguments',pg_catalog.pg_get_function_identity_arguments(p.oid),
   'securityDefiner',p.prosecdef,'config',p.proconfig,
   'source',p.prosrc,
   'anonExecute',pg_catalog.has_function_privilege('anon',p.oid,'EXECUTE'),
   'authenticatedExecute',pg_catalog.has_function_privilege('authenticated',p.oid,'EXECUTE'),
   'serviceExecute',pg_catalog.has_function_privilege('service_role',p.oid,'EXECUTE')) ORDER BY p.proname)
   FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
   WHERE n.nspname='public' AND p.proname IN ('review_level_recommendation','begin_registration_approval','complete_registration_approval','enforce_class_capacity')),
 'journal', (SELECT pg_catalog.jsonb_build_object('exists',true,'rls',c.relrowsecurity,
   'anonRead',pg_catalog.has_table_privilege('anon',c.oid,'SELECT'),
   'authenticatedRead',pg_catalog.has_table_privilege('authenticated',c.oid,'SELECT')) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relname='registration_provisioning'),
 'capacityTrigger', (SELECT pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('name',t.tgname,'enabled',t.tgenabled,'definition',pg_catalog.pg_get_triggerdef(t.oid))) FROM pg_catalog.pg_trigger t WHERE t.tgrelid='public.class_students'::regclass AND t.tgname='class_students_capacity_guard'),
 'enrollmentPrimaryKey', (SELECT pg_catalog.pg_get_constraintdef(oid) FROM pg_catalog.pg_constraint WHERE conrelid='public.class_students'::regclass AND contype='p'),
 'recommendationPolicies', (SELECT pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('name',policyname,'type',permissive,'command',cmd,'predicate',with_check)) FROM pg_catalog.pg_policies WHERE schemaname='public' AND tablename='level_recommendations' AND cmd='INSERT')
) AS evidence;
ROLLBACK;
