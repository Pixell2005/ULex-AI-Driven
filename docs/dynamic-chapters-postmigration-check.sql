-- Read-only post-010 checks. Run sections separately as the SQL Editor DB owner.
-- Run BEFORE any manual chapter/material/exercise creation to compare preservation.
-- No RPC invocation, role impersonation, writes, or private-row output.
-- Expected mapping count immediately after migration: 3 (operator preflight).
-- Empty private API configuration below is UNKNOWN, not proof of API exclusion.

-- 01: authenticated SELECT only; anon none. Every other result must be false.
WITH privileges(name) AS (
 SELECT unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER']
   || CASE WHEN current_setting('server_version_num')::integer>=170000
           THEN ARRAY['MAINTAIN'] ELSE ARRAY[]::text[] END)
)
SELECT '01_table_privileges' AS section,r.rolname,t.name,p.name AS privilege,
       has_table_privilege(r.rolname,t.name,p.name) AS granted
FROM pg_catalog.pg_roles r
CROSS JOIN (VALUES('public.chapters'),('public.class_chapters')) t(name)
CROSS JOIN privileges p
WHERE r.rolname IN ('anon','authenticated') ORDER BY r.rolname,t.name,p.name;

-- 02: column mutation/reference/grant options all false; no RLS bypass/ownership.
SELECT '02_extra_privileges' AS section,r.rolname,t.name,
 has_any_column_privilege(r.rolname,t.name,'INSERT') AS insert_column,
 has_any_column_privilege(r.rolname,t.name,'UPDATE') AS update_column,
 has_any_column_privilege(r.rolname,t.name,'REFERENCES') AS reference_column,
 has_any_column_privilege(r.rolname,t.name,'SELECT WITH GRANT OPTION') AS select_grant_option,
 r.rolsuper,r.rolbypassrls,
 pg_has_role(r.rolname,c.relowner,'MEMBER') AS can_assume_table_owner,
 has_schema_privilege(r.rolname,'ulex_chapter_private','CREATE') AS can_create_private_object
FROM pg_catalog.pg_roles r
CROSS JOIN (VALUES('public.chapters'),('public.class_chapters')) t(name)
JOIN pg_catalog.pg_class c ON c.oid=to_regclass(t.name)
WHERE r.rolname IN ('anon','authenticated') ORDER BY r.rolname,t.name;

-- 03: pinned empty search_path; auth EXECUTE true; anon false.
-- public list(uuid)/create(uuid,text) signatures and result contracts unchanged.
SELECT '03_functions' AS section,n.nspname,p.proname,
 pg_get_function_identity_arguments(p.oid) AS arguments,
 pg_get_function_result(p.oid) AS returns,
 p.prosecdef,pg_get_userbyid(p.proowner) AS owner_role,
 (SELECT setting FROM unnest(p.proconfig) setting WHERE setting LIKE 'search_path=%') AS pinned_search_path,
 has_function_privilege('anon',p.oid,'EXECUTE') AS anon_execute,
 has_function_privilege('authenticated',p.oid,'EXECUTE') AS authenticated_execute
FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
WHERE (n.nspname='public' AND p.proname IN ('list_class_chapters','create_class_chapter'))
 OR (n.nspname='ulex_chapter_private' AND p.proname='can_access_chapter_class')
ORDER BY n.nspname,p.proname;

-- 04: RLS enabled on both tables; restrictive scope guard present on chapters.
SELECT '04_scope_security' AS section,
 (SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass('public.chapters')) AS chapter_rls,
 (SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass('public.class_chapters')) AS mapping_rls,
 EXISTS(SELECT 1 FROM pg_policy WHERE polrelid=to_regclass('public.chapters')
  AND polname='chapters_class_scope_guard' AND NOT polpermissive AND polcmd='r') AS restrictive_scope_guard,
 NOT EXISTS(SELECT 1 FROM pg_policy WHERE polrelid=to_regclass('public.chapters')
  AND polname='chapters_select_authenticated') AS old_global_policy_removed,
 to_regprocedure('public.can_access_chapter_class(uuid)') IS NULL AS helper_not_in_public,
 (SELECT count(*) FROM pg_constraint WHERE conrelid=to_regclass('public.class_chapters')
  AND contype IN ('p','u') AND convalidated) AS mapping_pk_and_unique_count,
 EXISTS(SELECT 1 FROM pg_constraint WHERE conrelid=to_regclass('public.materials')
  AND conname='materials_class_chapter_fk' AND contype='f' AND convalidated) AS material_composite_fk_validated;

-- 05: initial 3 mappings preserved; shared ID still one canonical Chapter.
SELECT '05_preserved_mapping' AS section,
 (SELECT count(*) FROM public.class_chapters) AS mappings_expected_initially_3,
 (SELECT count(*) FROM (SELECT DISTINCT class_id,chapter_id FROM public.materials) p) AS material_backed_pairs_expected_3,
 (SELECT count(*) FROM public.materials m WHERE NOT EXISTS(
   SELECT 1 FROM public.class_chapters cc WHERE cc.class_id=m.class_id AND cc.chapter_id=m.chapter_id)) AS missing_pairs_expected_0,
 (SELECT count(*) FROM public.class_chapters cc JOIN public.chapters c ON c.id=cc.chapter_id
   WHERE cc.sort_order IS DISTINCT FROM c.sort_order) AS order_mismatches_expected_0,
 (SELECT count(*) FROM (SELECT chapter_id FROM public.class_chapters GROUP BY chapter_id HAVING count(*)>1) s) AS shared_chapters_expected_1;

-- 06: metadata-only legacy association checks, not PDF/History data.
SELECT '06_known_legacy_associations' AS section,
 (SELECT count(*) FROM public.classes WHERE name='Class Test') AS class_test_count,
 count(*) FILTER(WHERE m.title='Material Test' AND btrim(ch.number) IN ('1','01')) AS chapter_1_material_test,
 count(*) FILTER(WHERE m.title='Daily Testing' AND btrim(ch.number) IN ('2','02')) AS chapter_2_daily_testing
FROM public.classes c JOIN public.materials m ON m.class_id=c.id
JOIN public.chapters ch ON ch.id=m.chapter_id
JOIN public.class_chapters cc ON cc.class_id=c.id AND cc.chapter_id=ch.id
WHERE c.name='Class Test';

-- 07: pg settings may not reflect external PostgREST config. Operator must verify
-- API exposed schemas still exclude ulex_chapter_private. Do NOT add it to API.
SELECT '07_api_schema_configuration_hint' AS section,
 current_setting('pgrst.db_schemas',true) AS configured_schemas_if_visible;

-- Scope behavior (shared UUID + foreign Class) is covered offline. For live
-- browser checks use legitimate Student/Teacher sessions after separate approval.
-- Do not treat owner SQL Editor SELECT counts as a Student RLS behavior test.

