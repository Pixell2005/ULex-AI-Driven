-- Read only. Run in the intended migration session before any DDL.
-- Supabase project identity must be established independently in Dashboard.
SELECT current_user AS ddl_creator, session_user AS login_role,
       current_setting('transaction_read_only') AS transaction_read_only,
       current_setting('server_version') AS server_version,
       pg_encoding_to_char(d.encoding) AS encoding, d.datlocprovider, d.datlocale,
       d.daticurules IS NOT NULL AS custom_icu_rules, d.datcollversion,
       pg_database_collation_actual_version(d.oid) AS actual_collation_version
FROM pg_catalog.pg_database d WHERE d.datname = current_database();

-- Explicit defaults plus the implicit global ACL where no override exists.
WITH creators AS (
  SELECT oid, rolname FROM pg_catalog.pg_roles
  WHERE rolname IN ('postgres','supabase_admin',current_user)
), types(kind, object_type) AS (VALUES ('r'::"char", 'table'), ('S'::"char", 'sequence'), ('f'::"char", 'function')),
scopes(namespace, scope) AS (VALUES (0::oid,'global'), ('public'::regnamespace::oid,'public'))
SELECT c.rolname AS creator, s.scope, t.object_type,
       d.oid IS NOT NULL AS explicit_default,
       CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END AS grantee,
       a.privilege_type, a.is_grantable,
       ARRAY(SELECT actor.rolname FROM pg_catalog.pg_roles actor
             WHERE actor.rolname IN ('anon','authenticated','service_role')
               AND CASE WHEN a.grantee = 0 THEN true WHEN a.grantee IS NULL THEN false ELSE EXISTS (
                 SELECT 1 FROM pg_catalog.pg_roles assumed
                 WHERE pg_has_role(actor.oid, assumed.oid, 'SET')
                   AND pg_has_role(assumed.oid, a.grantee, 'USAGE')) END
             ORDER BY actor.rolname) AS effective_api_roles
FROM creators c CROSS JOIN types t CROSS JOIN scopes s
LEFT JOIN pg_catalog.pg_default_acl d
  ON d.defaclrole = c.oid AND d.defaclnamespace = s.namespace AND d.defaclobjtype = t.kind
LEFT JOIN LATERAL aclexplode(nullif(coalesce(d.defaclacl,
  CASE WHEN s.namespace = 0 THEN acldefault(t.kind,c.oid) END), '{}'::aclitem[])) a ON true
ORDER BY 1, 2, 3, 5, 6;
