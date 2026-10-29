-- ULex Migration 010: production preflight. SELECT-ONLY; NEVER runs migration 010.
-- Run sections 01-12 INDIVIDUALLY in Supabase SQL Editor on the intended project.
-- Use the normal SQL Editor database owner role, not a Student/Teacher JWT.
-- Return only these metadata/count result grids; no records, IDs or definitions.
-- STOP if a section errors. Do not repair production while collecting evidence.
-- Sections 13-17 require section 03 to show every required column/type present.
-- Query results are a point-in-time preflight, not permission to deploy.
-- No SET/DO/CALL/EXPLAIN ANALYZE, dynamic SQL, RPC invocation, or writes.
-- Catalog source/default/policy definitions are fingerprinted, never returned.
-- Empty result sets must also be reported with their section numbers.

-- 01. Server/inspection role and ability to see complete aggregate counts.
SELECT '01_environment' AS section,
       current_setting('server_version') AS server_version,
       current_user AS inspection_database_role,
       r.rolsuper, r.rolbypassrls,
       has_schema_privilege(current_user,'public','CREATE') AS can_create_in_public
FROM pg_catalog.pg_roles r WHERE r.rolname=current_user;

-- 02. Required relations, owners, RLS, and whether aggregate reads are unfiltered.
WITH targets(name) AS (
  VALUES ('profiles'),('classes'),('chapters'),('materials'),('class_students')
)
SELECT '02_relations' AS section,t.name,c.oid IS NOT NULL AS present,
       c.relkind,pg_catalog.pg_get_userbyid(c.relowner) AS owner_role,
       c.relrowsecurity AS rls_enabled,c.relforcerowsecurity AS force_rls,
       CASE WHEN c.oid IS NOT NULL THEN has_table_privilege(current_user,c.oid,'SELECT') END AS inspector_can_select,
       CASE WHEN c.oid IS NOT NULL THEN
         NOT c.relrowsecurity OR r.rolsuper OR r.rolbypassrls OR
         (pg_catalog.pg_has_role(current_user,c.relowner,'USAGE') AND NOT c.relforcerowsecurity)
       END AS aggregate_reads_unfiltered
FROM targets t
LEFT JOIN pg_catalog.pg_namespace n ON n.nspname='public'
LEFT JOIN pg_catalog.pg_class c ON c.relnamespace=n.oid AND c.relname=t.name
JOIN pg_catalog.pg_roles r ON r.rolname=current_user
ORDER BY t.name;

-- 03. Actual columns/default fingerprints, including extra NOT NULL columns.
-- Extra chapters columns without defaults can break create_class_chapter INSERT.
WITH required(table_name,column_name,type_name,not_null_required) AS (
  VALUES
  ('chapters','id','uuid',true),('chapters','number','text',true),
  ('chapters','title','text',true),('chapters','description','text',false),
  ('chapters','sort_order','integer',true),
  ('classes','id','uuid',true),('classes','teacher_id','uuid',true),
  ('materials','id','uuid',true),('materials','class_id','uuid',true),
  ('materials','chapter_id','uuid',true),('materials','deletion_state','text',true),
  ('class_students','class_id','uuid',true),('class_students','student_id','uuid',true),
  ('profiles','id','uuid',true),('profiles','role','text',true),
  ('profiles','status','text',true)
), actual AS (
  SELECT c.relname AS table_name,a.attname AS column_name,a.atttypid,
         pg_catalog.format_type(a.atttypid,a.atttypmod) AS actual_type,
         a.attnotnull,a.attidentity,a.attgenerated,
         d.oid IS NOT NULL AS has_default,
         md5(pg_catalog.pg_get_expr(d.adbin,d.adrelid)) AS default_md5,
         CASE WHEN d.oid IS NOT NULL THEN
           position('gen_random_uuid' IN pg_catalog.pg_get_expr(d.adbin,d.adrelid))>0
           OR position('uuid_generate_v4' IN pg_catalog.pg_get_expr(d.adbin,d.adrelid))>0
         END AS default_mentions_uuid_generator
  FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
  JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
  LEFT JOIN pg_catalog.pg_attrdef d ON d.adrelid=c.oid AND d.adnum=a.attnum
  WHERE n.nspname='public' AND c.relname IN ('chapters','classes','materials','class_students','profiles')
)
SELECT '03_columns' AS section,coalesce(r.table_name,a.table_name) AS table_name,
       coalesce(r.column_name,a.column_name) AS column_name,
       r.type_name AS required_type,a.actual_type,
       CASE WHEN r.type_name IS NOT NULL THEN coalesce(a.atttypid=to_regtype(r.type_name),false) END AS required_type_matches,
       r.not_null_required,a.attnotnull AS actual_not_null,
       a.has_default,a.default_md5,a.default_mentions_uuid_generator,
       a.attidentity,a.attgenerated,
       a.table_name='chapters' AND a.attnotnull AND NOT a.has_default
         AND a.attidentity='' AND a.attgenerated=''
         AND a.column_name NOT IN ('number','title','sort_order') AS blocks_chapter_insert_without_extra_value
FROM required r FULL JOIN actual a USING(table_name,column_name)
ORDER BY table_name,column_name;

-- 04. Constraints on/referencing the affected tables. No raw CHECK literals.
SELECT '04_constraints' AS section,ns.nspname AS table_schema,c.relname AS table_name,
       k.conname,k.contype,k.convalidated,k.condeferrable,k.condeferred,
       ARRAY(SELECT a.attname FROM unnest(k.conkey) WITH ORDINALITY x(attnum,ord)
             JOIN pg_catalog.pg_attribute a ON a.attrelid=k.conrelid AND a.attnum=x.attnum ORDER BY x.ord) AS columns,
       rn.nspname AS referenced_schema,rc.relname AS referenced_table,
       ARRAY(SELECT a.attname FROM unnest(k.confkey) WITH ORDINALITY x(attnum,ord)
             JOIN pg_catalog.pg_attribute a ON a.attrelid=k.confrelid AND a.attnum=x.attnum ORDER BY x.ord) AS referenced_columns,
       k.confupdtype,k.confdeltype,
       md5(pg_catalog.pg_get_constraintdef(k.oid,true)) AS definition_md5
FROM pg_catalog.pg_constraint k
JOIN pg_catalog.pg_class c ON c.oid=k.conrelid
JOIN pg_catalog.pg_namespace ns ON ns.oid=c.relnamespace
LEFT JOIN pg_catalog.pg_class rc ON rc.oid=k.confrelid
LEFT JOIN pg_catalog.pg_namespace rn ON rn.oid=rc.relnamespace
WHERE (ns.nspname='public' AND c.relname IN ('chapters','classes','materials','class_students','profiles'))
   OR (rn.nspname='public' AND rc.relname IN ('chapters','classes','materials','class_students'))
ORDER BY table_schema,table_name,k.conname;

-- 05. Unique indexes that might survive the two named DROP CONSTRAINT operations.
SELECT '05_indexes' AS section,c.relname AS table_name,ic.relname AS index_name,
       i.indisunique,i.indisprimary,i.indisvalid,i.indisready,
       i.indpred IS NOT NULL AS partial_index,i.indexprs IS NOT NULL AS expression_index,
       ARRAY(SELECT a.attname FROM unnest(i.indkey::smallint[]) WITH ORDINALITY x(attnum,ord)
             LEFT JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid AND a.attnum=x.attnum ORDER BY x.ord) AS columns,
       md5(pg_catalog.pg_get_indexdef(i.indexrelid)) AS definition_md5
FROM pg_catalog.pg_index i
JOIN pg_catalog.pg_class c ON c.oid=i.indrelid
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
JOIN pg_catalog.pg_class ic ON ic.oid=i.indexrelid
WHERE n.nspname='public' AND c.relname IN ('chapters','classes','materials','class_students')
ORDER BY c.relname,ic.relname;

-- 06. Policy metadata. Additional permissive SELECT/ALL policies on chapters
-- may retain global access even after chapters_select_authenticated is removed.
SELECT '06_policies' AS section,n.nspname,c.relname,p.polname,p.polcmd,p.polpermissive,
       ARRAY(SELECT CASE WHEN x.roleid=0 THEN 'PUBLIC' ELSE pg_catalog.pg_get_userbyid(x.roleid) END
             FROM unnest(p.polroles) x(roleid)) AS roles,
       p.polqual IS NULL AS using_absent,
       pg_catalog.pg_get_expr(p.polqual,p.polrelid)='true' AS using_unconditionally_true,
       pg_catalog.pg_get_expr(p.polqual,p.polrelid)='false' AS using_unconditionally_false,
       md5(pg_catalog.pg_get_expr(p.polqual,p.polrelid)) AS using_md5,
       p.polwithcheck IS NULL AS check_absent,
       pg_catalog.pg_get_expr(p.polwithcheck,p.polrelid)='true' AS check_unconditionally_true,
       pg_catalog.pg_get_expr(p.polwithcheck,p.polrelid)='false' AS check_unconditionally_false,
       md5(pg_catalog.pg_get_expr(p.polwithcheck,p.polrelid)) AS check_md5
FROM pg_catalog.pg_policy p
JOIN pg_catalog.pg_class c ON c.oid=p.polrelid
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='public' AND c.relname IN ('chapters','classes','materials','class_students','profiles','class_chapters')
ORDER BY c.relname,p.polname;

-- 06b. Functions referenced by policies, without exposing predicate/source bodies.
SELECT '06b_policy_function_dependencies' AS section,c.relname,p.polname,
       fn.nspname AS function_schema,f.proname,
       pg_catalog.pg_get_function_identity_arguments(f.oid) AS arguments,
       f.prosecdef,f.provolatile,md5(f.prosrc) AS function_source_md5
FROM pg_catalog.pg_policy p JOIN pg_catalog.pg_class c ON c.oid=p.polrelid
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
JOIN pg_catalog.pg_depend d ON d.classid='pg_catalog.pg_policy'::regclass
  AND d.objid=p.oid AND d.refclassid='pg_catalog.pg_proc'::regclass
JOIN pg_catalog.pg_proc f ON f.oid=d.refobjid
JOIN pg_catalog.pg_namespace fn ON fn.oid=f.pronamespace
WHERE n.nspname='public' AND c.relname IN ('chapters','classes','materials','class_students','profiles','class_chapters')
ORDER BY c.relname,p.polname,fn.nspname,f.proname;

-- 07. Effective browser/service-role privileges (including inherited grants).
-- Never return tokens. Database roles here are schema metadata, not Student IDs.
SELECT '07_effective_privileges' AS section,r.rolname,c.relname,
       r.rolsuper,r.rolbypassrls,r.rolinherit,
       has_table_privilege(r.oid,c.oid,'SELECT') AS can_select,
       has_table_privilege(r.oid,c.oid,'INSERT') AS can_insert,
       has_table_privilege(r.oid,c.oid,'UPDATE') AS can_update,
       has_table_privilege(r.oid,c.oid,'DELETE') AS can_delete
FROM pg_catalog.pg_roles r CROSS JOIN pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
WHERE r.rolname IN ('anon','authenticated','service_role') AND n.nspname='public'
  AND c.relname IN ('chapters','classes','materials','class_students','profiles','class_chapters')
ORDER BY r.rolname,c.relname;

-- 08. Explicit/default ACLs: PUBLIC/inherited grants can survive a direct REVOKE.
WITH acl AS (
  SELECT 'table'::text AS kind,c.relname AS object_name,c.relowner AS owner,
         x.grantor,x.grantee,x.privilege_type,x.is_grantable
  FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
  CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) x
  WHERE n.nspname='public' AND c.relname IN ('chapters','classes','materials','class_students','class_chapters')
  UNION ALL
  SELECT 'default ' || d.defaclobjtype::text,
       'public or global',
       d.defaclrole,
         x.grantor,x.grantee,x.privilege_type,x.is_grantable
  FROM pg_catalog.pg_default_acl d
  LEFT JOIN pg_catalog.pg_namespace n ON n.oid=d.defaclnamespace
  CROSS JOIN LATERAL aclexplode(d.defaclacl) x
  WHERE (d.defaclnamespace=0 OR n.nspname='public') AND d.defaclobjtype IN ('r','f')
)
SELECT '08_acls' AS section,kind,object_name,pg_catalog.pg_get_userbyid(owner) AS owner_role,
       pg_catalog.pg_get_userbyid(grantor) AS grantor_role,
       CASE WHEN grantee=0 THEN 'PUBLIC' ELSE pg_catalog.pg_get_userbyid(grantee) END AS grantee_role,
       privilege_type,is_grantable
FROM acl ORDER BY kind,object_name,grantee_role,privilege_type;

-- 09. Non-internal triggers: metadata/fingerprint only, no body or trigger args.
SELECT '09_triggers' AS section,n.nspname,c.relname,t.tgname,t.tgenabled,
       (t.tgtype::integer & 2)<>0 AS before_trigger,
       (t.tgtype::integer & 4)<>0 AS on_insert,
       (t.tgtype::integer & 8)<>0 AS on_delete,
       (t.tgtype::integer & 16)<>0 AS on_update,
       fn.nspname AS function_schema,p.proname,
       pg_catalog.pg_get_function_identity_arguments(p.oid) AS function_arguments,
       p.prosecdef,md5(p.prosrc) AS function_source_md5
FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_class c ON c.oid=t.tgrelid
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
JOIN pg_catalog.pg_proc p ON p.oid=t.tgfoid JOIN pg_catalog.pg_namespace fn ON fn.oid=p.pronamespace
WHERE NOT t.tgisinternal AND n.nspname='public'
  AND c.relname IN ('chapters','classes','materials','class_students')
ORDER BY c.relname,t.tgname;

-- 10. New-name collisions, required roles and uuid/auth helpers.
SELECT '10_name_checks' AS section,
       to_regclass('public.class_chapters') IS NOT NULL AS class_chapters_name_exists,
       EXISTS(SELECT 1 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
              WHERE n.nspname='public' AND p.proname='can_access_chapter_class') AS can_access_rpc_name_exists,
       EXISTS(SELECT 1 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
              WHERE n.nspname='public' AND p.proname='list_class_chapters') AS list_rpc_name_exists,
       EXISTS(SELECT 1 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
              WHERE n.nspname='public' AND p.proname='create_class_chapter') AS create_rpc_name_exists,
       EXISTS(SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='anon') AS anon_exists,
       EXISTS(SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='authenticated') AS authenticated_exists,
       EXISTS(SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='service_role') AS service_role_exists,
       to_regprocedure('auth.uid()') IS NOT NULL AS auth_uid_exists,
       to_regprocedure('gen_random_uuid()') IS NOT NULL AS uuid_generator_exists;

-- 11a. Dependencies on either removed constraint OR its owned unique index.
-- Internal owned-index dependencies are expected; inbound FKs/views need review.
WITH targets AS (
  SELECT k.oid,k.conname,k.conindid FROM pg_catalog.pg_constraint k
  WHERE k.conrelid=to_regclass('public.chapters')
    AND k.conname IN ('chapters_number_unique','chapters_sort_order_unique')
)
SELECT '11a_drop_dependencies' AS section,t.conname,d.deptype,
       CASE WHEN d.refclassid='pg_catalog.pg_constraint'::regclass THEN 'constraint' ELSE 'owned index' END AS target_kind,
       pg_catalog.pg_describe_object(d.classid,d.objid,d.objsubid) AS dependent_object
FROM targets t JOIN pg_catalog.pg_depend d ON
  (d.refclassid='pg_catalog.pg_constraint'::regclass AND d.refobjid=t.oid)
  OR (d.refclassid='pg_catalog.pg_class'::regclass AND d.refobjid=t.conindid AND t.conindid<>0)
ORDER BY t.conname,dependent_object;

-- 11b. Explicit inbound foreign keys supported by the removed unique indexes.
SELECT '11b_inbound_fks' AS section,k.conname AS removed_constraint,
       n.nspname AS dependent_schema,c.relname AS dependent_table,f.conname AS dependent_fk
FROM pg_catalog.pg_constraint k JOIN pg_catalog.pg_constraint f
  ON f.contype='f' AND f.confrelid=k.conrelid AND f.conindid=k.conindid
JOIN pg_catalog.pg_class c ON c.oid=f.conrelid
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
WHERE k.conrelid=to_regclass('public.chapters')
  AND k.conname IN ('chapters_number_unique','chapters_sort_order_unique');

-- 12a. Routines mentioning chapters (heuristic, not full dependency proof).
-- PL/pgSQL/dynamic SQL/external clients may not be tracked by pg_depend.
SELECT '12a_routine_review' AS section,n.nspname,p.proname,
       pg_catalog.pg_get_function_identity_arguments(p.oid) AS arguments,
       pg_catalog.pg_get_function_result(p.oid) AS result_type,p.prosecdef,
       pg_catalog.pg_get_userbyid(p.proowner) AS owner_role,
       l.lanname AS language,md5(p.prosrc) AS source_md5,
       position('chapters' IN lower(p.prosrc))>0 AS mentions_chapters,
       position('chapters_number_unique' IN lower(p.prosrc))>0 AS names_number_constraint,
       position('chapters_sort_order_unique' IN lower(p.prosrc))>0 AS names_order_constraint,
       position('on conflict' IN lower(p.prosrc))>0 AS contains_conflict_clause,
       position('execute' IN lower(p.prosrc))>0 AS possible_dynamic_sql,
       CASE WHEN ar.oid IS NOT NULL THEN has_function_privilege(ar.oid,p.oid,'EXECUTE') END AS authenticated_execute
FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
JOIN pg_catalog.pg_language l ON l.oid=p.prolang
LEFT JOIN pg_catalog.pg_roles ar ON ar.rolname='authenticated'
WHERE n.nspname='public' AND p.prokind='f' AND (
 position('chapters' IN lower(p.prosrc))>0 OR p.proname LIKE '%chapter%'
 OR p.proname IN ('rls_is_admin','rls_is_teacher','rls_is_student','rls_is_active_role',
                  'rls_user_role','rls_teacher_of_class','rls_student_in_class'))
ORDER BY p.proname,arguments;

-- 12b. Views/materialized views with catalog dependencies on chapters/columns.
SELECT DISTINCT '12b_view_dependencies' AS section,n.nspname,c.relname,c.relkind,
       a.attname AS referenced_chapter_column
FROM pg_catalog.pg_depend d JOIN pg_catalog.pg_rewrite w
  ON d.classid='pg_catalog.pg_rewrite'::regclass AND d.objid=w.oid
JOIN pg_catalog.pg_class c ON c.oid=w.ev_class
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
LEFT JOIN pg_catalog.pg_attribute a ON a.attrelid=d.refobjid AND a.attnum=d.refobjsubid
WHERE d.refclassid='pg_catalog.pg_class'::regclass
  AND d.refobjid=to_regclass('public.chapters')
  AND c.relkind IN ('v','m')
ORDER BY n.nspname,c.relname,referenced_chapter_column;

-- STOP HERE until 02/03 confirm required tables/columns/types and complete reads.
-- Next sections read ONLY aggregates, not individual Class/Student/material rows.

-- 13. Mapping size, empty/new Classes, shared legacy chapters, unmapped catalog.
WITH pairs AS (SELECT DISTINCT class_id,chapter_id FROM public.materials),
class_counts AS (SELECT class_id,count(*) AS n FROM pairs GROUP BY class_id),
chapter_counts AS (SELECT chapter_id,count(*) AS n FROM pairs GROUP BY chapter_id)
SELECT '13_mapping_counts' AS section,
 (SELECT count(*) FROM public.classes) AS classes_total,
 (SELECT count(*) FROM public.chapters) AS global_chapters_total,
 (SELECT count(*) FROM public.materials) AS materials_total,
 (SELECT count(*) FROM pairs) AS class_chapter_pairs_to_map,
 (SELECT count(*) FROM public.classes c WHERE NOT EXISTS(SELECT 1 FROM pairs p WHERE p.class_id=c.id)) AS classes_with_zero_material_backed_chapters,
 (SELECT count(*) FROM chapter_counts WHERE n>1) AS chapters_shared_across_classes,
 (SELECT count(*) FROM public.chapters c WHERE NOT EXISTS(SELECT 1 FROM pairs p WHERE p.chapter_id=c.id)) AS global_chapters_without_materials,
 (SELECT count(*) FROM class_counts WHERE n>6) AS classes_already_over_six_chapters,
 (SELECT count(*) FROM public.materials WHERE deletion_state='active') AS active_materials,
 (SELECT count(*) FROM public.materials WHERE deletion_state='pending_delete') AS pending_materials,
 (SELECT count(*) FROM public.materials WHERE deletion_state IS NULL OR deletion_state NOT IN ('active','pending_delete')) AS unexpected_material_states;

-- 14. Orphans, nulls, and missing enrollment/ownership references. Expect ZERO.
SELECT '14_reference_integrity' AS section,
 (SELECT count(*) FROM public.materials m LEFT JOIN public.classes c ON c.id=m.class_id WHERE c.id IS NULL) AS missing_material_class,
 (SELECT count(*) FROM public.materials m LEFT JOIN public.chapters c ON c.id=m.chapter_id WHERE c.id IS NULL) AS missing_material_chapter,
 (SELECT count(*) FROM public.materials WHERE class_id IS NULL OR chapter_id IS NULL) AS null_material_associations,
 (SELECT count(*) FROM public.classes c LEFT JOIN public.profiles p ON p.id=c.teacher_id WHERE p.id IS NULL) AS missing_assigned_profile,
 (SELECT count(*) FROM public.classes c JOIN public.profiles p ON p.id=c.teacher_id WHERE p.role<>'teacher') AS assigned_profile_not_teacher,
 (SELECT count(*) FROM public.class_students cs LEFT JOIN public.classes c ON c.id=cs.class_id WHERE c.id IS NULL) AS missing_enrollment_class,
 (SELECT count(*) FROM public.class_students cs LEFT JOIN public.profiles p ON p.id=cs.student_id WHERE p.id IS NULL) AS missing_enrollment_profile,
 (SELECT count(*) FROM public.class_students cs JOIN public.profiles p ON p.id=cs.student_id WHERE p.role<>'student') AS enrolled_profile_not_student;

-- 15. Per-Class order conflicts, number alignment, INT overflow. Review nonzero.
-- Number alignment is not enforced by schema 001; RPC allocates number from order.
WITH pairs AS (SELECT DISTINCT m.class_id,c.id,c.number,c.sort_order
 FROM public.materials m JOIN public.chapters c ON c.id=m.chapter_id),
bad_orders AS (SELECT class_id,sort_order FROM pairs GROUP BY class_id,sort_order HAVING count(*)>1),
bad_numbers AS (SELECT class_id,number FROM pairs GROUP BY class_id,number HAVING count(*)>1),
max_orders AS (SELECT class_id,max(sort_order) AS n FROM pairs GROUP BY class_id)
SELECT '15_order_integrity' AS section,
 (SELECT count(*) FROM bad_orders) AS conflicting_class_order_groups,
 (SELECT count(*) FROM bad_numbers) AS conflicting_class_number_groups,
 (SELECT count(*) FROM pairs WHERE sort_order IS NULL) AS null_mapped_orders,
 (SELECT count(*) FROM pairs WHERE sort_order<1) AS nonpositive_mapped_orders,
 (SELECT count(*) FROM pairs WHERE CASE WHEN btrim(number) ~ '^[0-9]{1,10}$'
    THEN btrim(number)::bigint<>sort_order::bigint ELSE true END) AS nonnumeric_or_number_order_mismatch,
 (SELECT count(*) FROM max_orders WHERE n>=2147483647) AS classes_at_integer_order_limit,
 (SELECT max(n) FROM max_orders) AS maximum_existing_class_order;

-- 16. Known Class Test associations: counts only; no IDs, paths, titles returned.
SELECT '16_known_legacy_counts' AS section,
 (SELECT count(*) FROM public.classes WHERE name='Class Test') AS matching_class_test_rows,
 count(DISTINCT m.chapter_id) AS class_test_distinct_chapters,
 count(m.id) FILTER (WHERE m.title='Material Test' AND btrim(ch.number) IN ('1','01')) AS expected_chapter1_material_test_matches,
 count(m.id) FILTER (WHERE m.title='Daily Testing' AND btrim(ch.number) IN ('2','02')) AS expected_chapter2_daily_testing_matches
FROM public.classes c LEFT JOIN public.materials m ON m.class_id=c.id
LEFT JOIN public.chapters ch ON ch.id=m.chapter_id
WHERE c.name='Class Test';

-- 17. Current locks on affected relations: counts only, no query text or PID.
-- A clean result is not a reservation; coordinate an upload/DDL maintenance window.
SELECT '17_lock_counts' AS section,c.relname,l.mode,l.granted,count(*) AS lock_count
FROM pg_catalog.pg_locks l JOIN pg_catalog.pg_class c ON c.oid=l.relation
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='public' AND c.relname IN ('chapters','classes','materials','class_students')
GROUP BY c.relname,l.mode,l.granted ORDER BY c.relname,l.mode,l.granted;

