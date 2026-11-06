-- Optional-Class approval ONLY. Historical005 remains untouched.
-- Includes private approval-only validation; no public intake/Storage policy or payment changes.
-- Compare full deployed005 bodies/owners/ACL before authorizing a final migration.
BEGIN;
-- Authorized execution copy; original proposal remains NONDEPLOYABLE.
SET LOCAL lock_timeout = '10s';
SET LOCAL statement_timeout = '60s';
DO $$ BEGIN
 IF to_regnamespace('ulex_approval_private') IS NOT NULL THEN
  RAISE EXCEPTION 'Approval private schema already exists: review required';
 END IF;
 IF EXISTS(SELECT 1 FROM pg_stat_activity WHERE pid<>pg_backend_pid() AND state='active'
  AND query ~* '(begin_registration_approval|complete_registration_approval|update[[:space:]]+(public[.])?registrations)') THEN
  RAISE EXCEPTION 'Approval maintenance not quiescent: stop deployment';
 END IF;
END $$;
-- Archived production catalog confirms these normalized005 bodies. Abort on drift.
DO $$ DECLARE item record; f record; BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_roles r WHERE r.rolname=current_user AND (
  r.rolsuper OR r.rolbypassrls OR EXISTS(SELECT 1 FROM pg_class c WHERE c.oid='storage.objects'::regclass AND c.relowner=r.oid AND NOT c.relforcerowsecurity)
 )) THEN RAISE EXCEPTION 'Approval owner Storage metadata RLS capability requires review'; END IF;
 IF NOT has_schema_privilege(current_user,'storage','USAGE') OR NOT has_table_privilege(current_user,'storage.objects','SELECT') THEN
  RAISE EXCEPTION 'Approval owner cannot read receipt metadata: review required';
 END IF;
 FOR item IN SELECT * FROM (VALUES
  ('public.begin_registration_approval(uuid,uuid)','a09205028fd0bd16249396259f884d852e387d51fdeef8528ea52043d0322bea'),
  ('public.complete_registration_approval(uuid,uuid,uuid)','a8b4eee933b87d2422c82865fac32beafeecf657f9b993079b34fa132ff57d57')
 ) x(signature,hash) LOOP
  SELECT * INTO f FROM pg_proc WHERE oid=to_regprocedure(item.signature);
  IF NOT FOUND OR f.proowner<>(SELECT oid FROM pg_roles WHERE rolname=current_user)
   OR NOT f.prosecdef OR f.prorettype<>'jsonb'::regtype
   OR NOT coalesce(f.proconfig @> ARRAY['search_path=""'],false)
   OR encode(sha256(convert_to(btrim(replace(f.prosrc,E'\r\n',E'\n'),E' \t\r\n'),'UTF8')),'hex')<>item.hash
   OR has_function_privilege('anon',f.oid,'EXECUTE') OR has_function_privilege('service_role',f.oid,'EXECUTE')
   OR NOT has_function_privilege('authenticated',f.oid,'EXECUTE') THEN
    RAISE EXCEPTION 'Approval baseline owner/body/ACL/signature drift: review required';
  END IF;
 END LOOP;
END $$;
-- Approval-only precheck. No public intake, upload policy or account edits.
-- Origin copied from the independently verified local backend configuration.
CREATE SCHEMA ulex_approval_private;
REVOKE ALL ON SCHEMA ulex_approval_private FROM PUBLIC,anon,authenticated,service_role;
CREATE TABLE ulex_approval_private.storage_origin (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 origin text NOT NULL CHECK(origin ~ '^https?://[^/?#@[:space:]]+$')
);
REVOKE ALL ON ulex_approval_private.storage_origin FROM PUBLIC,anon,authenticated,service_role;
INSERT INTO ulex_approval_private.storage_origin(origin) VALUES ('https://dngmsbhadfgrgvbfgxex.supabase.co');
CREATE OR REPLACE FUNCTION ulex_approval_private.account_name_valid(v text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path='' AS $$
 SELECT v IS NOT NULL AND length(btrim(v)) BETWEEN 1 AND 120 AND v ~ '[[:alpha:]]' AND v !~ '[[:cntrl:]]'; $$;

CREATE OR REPLACE FUNCTION ulex_approval_private.account_nim_valid(v text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path='' AS $$
 SELECT v IS NOT NULL AND length(btrim(v)) BETWEEN 1 AND 50 AND v ~ '[[:alnum:]]' AND v !~ '[[:cntrl:]]'; $$;

CREATE OR REPLACE FUNCTION ulex_approval_private.account_email_valid(v text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path='' AS $sql$
 SELECT v IS NOT NULL AND length(btrim(v)) BETWEEN 3 AND 254
 AND length(split_part(btrim(v),'@',1)) BETWEEN 1 AND 64
 AND split_part(btrim(v),'@',1) !~ '(^[.]|[.]$|[.][.])'
 AND btrim(v) ~ $re$^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?([.][A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$$re$;
 $sql$;
CREATE OR REPLACE FUNCTION ulex_approval_private.account_phone_valid(v text, required boolean) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path='' AS $$
 SELECT CASE WHEN v IS NULL OR btrim(v)='' THEN NOT required ELSE
 length(v)<=40 AND v ~ '^[+0-9 ().-]+$' AND regexp_replace(btrim(v),'[ ().-]','','g') ~
 '^(08[1-9][0-9]{7,10}|0[2-79][0-9]{7,10}|\+628[1-9][0-9]{7,10}|\+62[2-79][0-9]{7,10})$' END; $$;



CREATE OR REPLACE FUNCTION ulex_approval_private.account_storage_proof_path(locator text) RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path='' AS $$
DECLARE parts text[]; key text:=locator; prefix text; pinned text;
 pos integer:=1; encoded bytea:=''::bytea; c text;
BEGIN
 IF locator IS NULL OR locator='' OR locator ~ '[[:cntrl:]]' THEN RETURN NULL; END IF;
 IF locator ~ '^[A-Za-z][A-Za-z0-9+.-]*:' OR left(locator,2)='//' THEN
  parts:=regexp_match(locator,'^([Hh][Tt][Tt][Pp][Ss]?)://([^/?#]+)(/[^?#]*)$');
  IF parts IS NULL THEN RETURN NULL; END IF;
  SELECT origin INTO pinned FROM ulex_approval_private.storage_origin WHERE singleton;
  IF pinned IS NULL OR (lower(parts[1])||'://'||parts[2]) IS DISTINCT FROM pinned THEN RETURN NULL; END IF;
  prefix:=CASE
   WHEN starts_with(parts[3],'/storage/v1/object/public/payment-proofs/') THEN '/storage/v1/object/public/payment-proofs/'
   WHEN starts_with(parts[3],'/storage/v1/object/authenticated/payment-proofs/') THEN '/storage/v1/object/authenticated/payment-proofs/'
   WHEN starts_with(parts[3],'/storage/v1/object/payment-proofs/') THEN '/storage/v1/object/payment-proofs/'
   ELSE NULL END;
  IF prefix IS NULL THEN RETURN NULL; END IF;
  key:=substr(parts[3],length(prefix)+1);
  -- Decode only URL paths, as backend extract_storage_path does. No rewrites to
  -- stored references; validation returns a lookup key, never persists it.
  WHILE pos<=length(key) LOOP
   c:=substr(key,pos,1);
   IF c='%' THEN
    IF substr(key,pos+1,2) !~ '^[0-9a-fA-F]{2}$' THEN RETURN NULL; END IF;
    encoded:=encoded||decode(substr(key,pos+1,2),'hex');pos:=pos+3;
   ELSE
    encoded:=encoded||convert_to(c,'UTF8');pos:=pos+1;
   END IF;
  END LOOP;
  BEGIN key:=convert_from(encoded,'UTF8');
   EXCEPTION WHEN character_not_in_repertoire OR untranslatable_character THEN RETURN NULL;
  END;
 END IF;
 IF key='' OR key ~ '[\\?#%[:cntrl:]]' OR EXISTS (
  SELECT 1 FROM unnest(string_to_array(key,'/')) segment WHERE segment IN ('','.','..')
 ) THEN RETURN NULL; END IF;
 RETURN key;
END $$;

CREATE OR REPLACE FUNCTION ulex_approval_private.account_payment_proof_issue(locator text) RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path='' AS $$
DECLARE key text; meta jsonb;
BEGIN
 IF locator IS NULL OR locator='' THEN RETURN 'PROOF_REQUIRED'; END IF;
 key:=ulex_approval_private.account_storage_proof_path(locator);
 IF key IS NULL THEN RETURN 'PROOF_LOCATOR_INVALID'; END IF;
 SELECT metadata INTO meta FROM storage.objects WHERE bucket_id='payment-proofs' AND name=key;
 IF NOT FOUND THEN RETURN 'PROOF_NOT_FOUND'; END IF;
 IF meta->>'mimetype' IS NULL OR (meta->>'mimetype') NOT IN ('image/jpeg','image/png','image/webp') THEN RETURN 'PROOF_TYPE_INVALID'; END IF;
 IF meta->>'size' IS NULL OR (meta->>'size') !~ '^[0-9]{1,8}$' THEN RETURN 'PROOF_SIZE_INVALID'; END IF;
 IF (meta->>'size')::bigint NOT BETWEEN 1 AND 5242880 THEN RETURN 'PROOF_SIZE_INVALID'; END IF;
 RETURN NULL;
END $$;

CREATE OR REPLACE FUNCTION ulex_approval_private.account_registration_issues(reg jsonb) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path='' AS $$
DECLARE issues jsonb:='[]'; proof_issue text;
BEGIN
 IF NOT ulex_approval_private.account_name_valid(reg->>'name') THEN issues:=issues||jsonb_build_array('NAME_INVALID'); END IF;
 IF NOT ulex_approval_private.account_nim_valid(reg->>'nim') THEN issues:=issues||jsonb_build_array('NIM_INVALID'); END IF;
 IF NOT ulex_approval_private.account_email_valid(reg->>'email') THEN issues:=issues||jsonb_build_array('EMAIL_INVALID'); END IF;
 IF NOT ulex_approval_private.account_phone_valid(reg->>'phone',true) THEN
  issues:=issues||jsonb_build_array(CASE WHEN coalesce(btrim(reg->>'phone'),'')='' THEN 'PHONE_REQUIRED' ELSE 'PHONE_INVALID' END);
 END IF;
 proof_issue:=ulex_approval_private.account_payment_proof_issue(reg->>'payment_proof_url');
 IF proof_issue IS NOT NULL THEN issues:=issues||jsonb_build_array(proof_issue); END IF;
 RETURN issues;
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA ulex_approval_private FROM PUBLIC,anon,authenticated,service_role;

ALTER TABLE public.registration_provisioning ALTER COLUMN assigned_class_id DROP NOT NULL;
CREATE OR REPLACE FUNCTION public.begin_registration_approval(p_registration_id uuid, p_class_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE reg public.registrations%ROWTYPE; cls public.classes%ROWTYPE; attempt public.registration_provisioning%ROWTYPE; issues jsonb; existing_attempt boolean;
BEGIN
  IF auth.uid() IS NULL OR NOT public.rls_is_admin() THEN RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501'; END IF;
  SELECT * INTO reg FROM public.registrations WHERE id = p_registration_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Registration not found' USING ERRCODE = 'P0002'; END IF;
  IF reg.status <> 'Pending' THEN RAISE EXCEPTION 'Only Pending registrations may begin approval' USING ERRCODE = '23514'; END IF;
  SELECT * INTO attempt FROM public.registration_provisioning WHERE registration_id=reg.id FOR UPDATE;
  existing_attempt:=FOUND;
  issues:=ulex_approval_private.account_registration_issues(to_jsonb(reg));
  IF issues <> '[]'::jsonb THEN
   RAISE EXCEPTION 'Registration validation required' USING ERRCODE='23514',
    DETAIL=jsonb_build_object('code',CASE WHEN existing_attempt THEN 'REGISTRATION_RECONCILIATION_REQUIRED' ELSE 'REGISTRATION_CORRECTION_REQUIRED' END,'issues',issues)::text;
  END IF;

  IF p_class_id IS NOT NULL THEN
  SELECT * INTO cls FROM public.classes WHERE id = p_class_id FOR UPDATE;
  IF NOT FOUND OR cls.status <> 'Active' THEN RAISE EXCEPTION 'Class unavailable' USING ERRCODE = '23514'; END IF;
  -- Early check avoids sending invites into an already full class. The final
  -- transaction/trigger checks again; this read is not a seat reservation.
  IF (SELECT count(*) FROM public.class_students WHERE class_id = cls.id) >= cls.capacity
     AND NOT EXISTS (SELECT 1 FROM public.class_students cs JOIN public.profiles p ON p.id = cs.student_id
                     WHERE cs.class_id = cls.id AND lower(btrim(p.email)) = lower(btrim(reg.email)) AND p.nim = reg.nim) THEN
    RAISE EXCEPTION 'Class capacity reached' USING ERRCODE = '23514';
  END IF;
  END IF;
  INSERT INTO public.registration_provisioning(registration_id, assigned_class_id, email, nim, name)
  VALUES(reg.id, cls.id, lower(btrim(reg.email)), reg.nim, reg.name) ON CONFLICT (registration_id) DO NOTHING;
  SELECT * INTO attempt FROM public.registration_provisioning WHERE registration_id = reg.id FOR UPDATE;
  IF attempt.assigned_class_id IS DISTINCT FROM p_class_id OR attempt.email <> lower(btrim(reg.email)) OR attempt.nim <> reg.nim OR attempt.name <> reg.name THEN
    RAISE EXCEPTION 'Provisioning identity or class changed; reconciliation required' USING ERRCODE = '23514';
  END IF;
  RETURN pg_catalog.jsonb_build_object('success', true, 'registration_id', reg.id, 'assigned_class_id', cls.id,
    'attempt_id', attempt.attempt_id, 'name', reg.name, 'email', attempt.email, 'nim', reg.nim, 'phone', reg.phone, 'class_name', cls.name);
END;
$$;

CREATE OR REPLACE FUNCTION public.complete_registration_approval(p_registration_id uuid, p_class_id uuid, p_auth_user_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE reg public.registrations%ROWTYPE; cls public.classes%ROWTYPE; attempt public.registration_provisioning%ROWTYPE;
  account auth.users%ROWTYPE; student public.profiles%ROWTYPE; profile_exists boolean; issues jsonb;
BEGIN
  IF auth.uid() IS NULL OR NOT public.rls_is_admin() THEN RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501'; END IF;
  SELECT * INTO reg FROM public.registrations WHERE id = p_registration_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Registration not found' USING ERRCODE = 'P0002'; END IF;
  SELECT * INTO attempt FROM public.registration_provisioning WHERE registration_id = reg.id FOR UPDATE;
  IF NOT FOUND OR attempt.assigned_class_id IS DISTINCT FROM p_class_id OR attempt.email <> lower(btrim(reg.email))
    OR attempt.nim <> reg.nim OR attempt.name <> reg.name THEN
    RAISE EXCEPTION 'Provisioning attempt unavailable or changed' USING ERRCODE = '23514';
  END IF;
  IF reg.status = 'Approved' AND reg.assigned_class_id IS NOT DISTINCT FROM p_class_id AND attempt.auth_user_id = p_auth_user_id
    AND EXISTS (SELECT 1 FROM public.profiles WHERE id = p_auth_user_id AND role = 'student' AND status = 'Active'
      AND lower(btrim(email)) = attempt.email AND nim = reg.nim AND name = reg.name)
    AND (p_class_id IS NULL OR EXISTS (SELECT 1 FROM public.class_students WHERE class_id = p_class_id AND student_id = p_auth_user_id)) THEN
    RETURN pg_catalog.jsonb_build_object('success', true, 'status', 'Approved', 'auth_user_id', p_auth_user_id);
  END IF;
  IF reg.status <> 'Pending' THEN RAISE EXCEPTION 'Registration no longer Pending' USING ERRCODE = '23514'; END IF;
  issues:=ulex_approval_private.account_registration_issues(to_jsonb(reg));
  IF issues <> '[]'::jsonb THEN
   RAISE EXCEPTION 'Provisioning reconciliation required' USING ERRCODE='23514',
    DETAIL=jsonb_build_object('code','REGISTRATION_RECONCILIATION_REQUIRED','issues',issues)::text;
  END IF;

  IF p_class_id IS NOT NULL THEN
  SELECT * INTO cls FROM public.classes WHERE id = p_class_id FOR UPDATE;
  IF NOT FOUND OR cls.status <> 'Active' THEN RAISE EXCEPTION 'Class unavailable' USING ERRCODE = '23514'; END IF;
  END IF;
  SELECT * INTO account FROM auth.users WHERE id = p_auth_user_id FOR UPDATE;
  IF NOT FOUND OR lower(btrim(account.email)) IS DISTINCT FROM attempt.email THEN
    RAISE EXCEPTION 'Auth identity conflict' USING ERRCODE = '23514';
  END IF;
  SELECT * INTO student FROM public.profiles WHERE id = account.id FOR UPDATE;
  profile_exists := FOUND;
  IF profile_exists AND (student.role <> 'student' OR student.status <> 'Active' OR lower(btrim(student.email)) <> attempt.email
    OR student.nim IS DISTINCT FROM reg.nim OR student.name <> reg.name) THEN
    RAISE EXCEPTION 'Profile identity conflict' USING ERRCODE = '23514';
  END IF;
  -- A pre-005 partial approval must have an exact matching persisted Student
  -- profile. Email alone or mutable role metadata is never enough to adopt it.
  IF NOT profile_exists AND (account.raw_user_meta_data ->> 'ulex_registration_attempt') IS DISTINCT FROM attempt.attempt_id::text THEN
    RAISE EXCEPTION 'Unrelated existing Auth account' USING ERRCODE = '23514';
  END IF;
  IF EXISTS (SELECT 1 FROM public.registrations WHERE id <> reg.id AND status = 'Approved'
    AND lower(btrim(email)) = attempt.email) THEN RAISE EXCEPTION 'Person already approved elsewhere' USING ERRCODE = '23514'; END IF;
  IF NOT profile_exists THEN
    INSERT INTO public.profiles(id, name, email, role, nim, phone, status)
    VALUES(account.id, reg.name, attempt.email, 'student', reg.nim, reg.phone, 'Active');
  END IF;
  IF p_class_id IS NOT NULL THEN
  INSERT INTO public.class_students(class_id, student_id) VALUES(cls.id, account.id)
  ON CONFLICT (class_id, student_id) DO NOTHING;
  IF NOT EXISTS (SELECT 1 FROM public.class_students WHERE class_id = cls.id AND student_id = account.id) THEN
    RAISE EXCEPTION 'Enrollment not confirmed' USING ERRCODE = '23514';
  END IF;
  END IF;
  UPDATE public.registrations SET status = 'Approved', assigned_class_id = cls.id WHERE id = reg.id AND status = 'Pending';
  IF NOT FOUND THEN RAISE EXCEPTION 'Final status update not confirmed' USING ERRCODE = '23514'; END IF;
  UPDATE public.registration_provisioning SET auth_user_id = account.id, completed_at = now() WHERE registration_id = reg.id;
  IF NOT FOUND THEN RAISE EXCEPTION 'Provisioning journal update not confirmed' USING ERRCODE = '23514'; END IF;
  RETURN pg_catalog.jsonb_build_object('success', true, 'status', 'Approved', 'auth_user_id', account.id);
END;
$$;
-- CREATE OR REPLACE preserves existing ownership and ACL. No new grants.
COMMIT;
