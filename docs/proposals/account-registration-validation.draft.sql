-- REVIEW DRAFT ONLY. No production execution authorized.
-- Requires deployed005 body/ACL review and coordinated UI/Edge rollout.
-- New submit-registration is PUBLIC Pending-only intake; deploy with JWT
-- verification disabled ONLY for that function, not privileged Admin functions.
BEGIN;
DO $$ BEGIN RAISE EXCEPTION 'NONDEPLOYABLE ACCOUNT DRAFT: review deployed schema and approve first'; END $$;

CREATE OR REPLACE FUNCTION public.account_name_valid(v text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path='' AS $$
 SELECT v IS NOT NULL AND length(btrim(v)) BETWEEN 1 AND 120 AND v ~ '[[:alpha:]]' AND v !~ '[[:cntrl:]]'; $$;
CREATE OR REPLACE FUNCTION public.account_nim_valid(v text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path='' AS $$
 SELECT v IS NOT NULL AND length(btrim(v)) BETWEEN 1 AND 50 AND v ~ '[[:alnum:]]' AND v !~ '[[:cntrl:]]'; $$;
CREATE OR REPLACE FUNCTION public.account_email_valid(v text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path='' AS $sql$
 SELECT v IS NOT NULL AND length(btrim(v)) BETWEEN 3 AND 254
 AND length(split_part(btrim(v),'@',1)) BETWEEN 1 AND 64
 AND split_part(btrim(v),'@',1) !~ '(^[.]|[.]$|[.][.])'
 AND btrim(v) ~ $re$^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?([.][A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$$re$;
 $sql$;
CREATE OR REPLACE FUNCTION public.account_phone_valid(v text, required boolean) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path='' AS $$
 SELECT CASE WHEN v IS NULL OR btrim(v)='' THEN NOT required ELSE
 length(v)<=40 AND v ~ '^[+0-9 ().-]+$' AND regexp_replace(btrim(v),'[ ().-]','','g') ~
 '^(08[1-9][0-9]{7,10}|0[2-79][0-9]{7,10}|\+628[1-9][0-9]{7,10}|\+62[2-79][0-9]{7,10})$' END; $$;

-- Private, single-origin trust pin. Never derive trust from client request headers.
CREATE SCHEMA ulex_account_private;
REVOKE ALL ON SCHEMA ulex_account_private FROM PUBLIC,anon,authenticated,service_role;
CREATE TABLE ulex_account_private.storage_origin (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 origin text NOT NULL CHECK(origin ~ '^https?://[^/?#@[:space:]]+$')
);
REVOKE ALL ON ulex_account_private.storage_origin FROM PUBLIC,anon,authenticated,service_role;
-- VERIFIED_ORIGIN_INSERTION_POINT
INSERT INTO ulex_account_private.storage_origin(origin) VALUES ('https://dngmsbhadfgrgvbfgxex.supabase.co');
-- A reviewed final migration must insert the exact scheme://authority from backend
-- SUPABASE_URL here (public configuration, not a credential). No placeholder trusted.
DO $$ BEGIN
 IF (SELECT count(*) FROM ulex_account_private.storage_origin) <> 1 THEN
  RAISE EXCEPTION 'Verified backend Storage origin must be configured explicitly';
 END IF;
END $$;

CREATE OR REPLACE FUNCTION public.account_storage_proof_path(locator text) RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path='' AS $$
DECLARE parts text[]; key text:=locator; prefix text; pinned text;
 pos integer:=1; encoded bytea:=''::bytea; c text;
BEGIN
 IF locator IS NULL OR locator='' OR locator ~ '[[:cntrl:]]' THEN RETURN NULL; END IF;
 IF locator ~ '^[A-Za-z][A-Za-z0-9+.-]*:' OR left(locator,2)='//' THEN
  parts:=regexp_match(locator,'^([Hh][Tt][Tt][Pp][Ss]?)://([^/?#]+)(/[^?#]*)$');
  IF parts IS NULL THEN RETURN NULL; END IF;
  SELECT origin INTO pinned FROM ulex_account_private.storage_origin WHERE singleton;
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

CREATE OR REPLACE FUNCTION public.account_payment_proof_issue(locator text) RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path='' AS $$
DECLARE key text; meta jsonb;
BEGIN
 IF locator IS NULL OR locator='' THEN RETURN 'PROOF_REQUIRED'; END IF;
 key:=public.account_storage_proof_path(locator);
 IF key IS NULL THEN RETURN 'PROOF_LOCATOR_INVALID'; END IF;
 SELECT metadata INTO meta FROM storage.objects WHERE bucket_id='payment-proofs' AND name=key;
 IF NOT FOUND THEN RETURN 'PROOF_NOT_FOUND'; END IF;
 IF meta->>'mimetype' IS NULL OR (meta->>'mimetype') NOT IN ('image/jpeg','image/png','image/webp') THEN RETURN 'PROOF_TYPE_INVALID'; END IF;
 IF meta->>'size' IS NULL OR (meta->>'size') !~ '^[0-9]{1,8}$' THEN RETURN 'PROOF_SIZE_INVALID'; END IF;
 IF (meta->>'size')::bigint NOT BETWEEN 1 AND 5242880 THEN RETURN 'PROOF_SIZE_INVALID'; END IF;
 RETURN NULL;
END $$;
CREATE OR REPLACE FUNCTION public.account_payment_proof_valid(locator text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path='' AS $$
 SELECT public.account_payment_proof_issue(locator) IS NULL;
$$;
CREATE OR REPLACE FUNCTION public.account_registration_issues(reg jsonb) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path='' AS $$
DECLARE issues jsonb:='[]'; proof_issue text;
BEGIN
 IF NOT public.account_name_valid(reg->>'name') THEN issues:=issues||jsonb_build_array('NAME_INVALID'); END IF;
 IF NOT public.account_nim_valid(reg->>'nim') THEN issues:=issues||jsonb_build_array('NIM_INVALID'); END IF;
 IF NOT public.account_email_valid(reg->>'email') THEN issues:=issues||jsonb_build_array('EMAIL_INVALID'); END IF;
 IF NOT public.account_phone_valid(reg->>'phone',true) THEN
  issues:=issues||jsonb_build_array(CASE WHEN coalesce(btrim(reg->>'phone'),'')='' THEN 'PHONE_REQUIRED' ELSE 'PHONE_INVALID' END);
 END IF;
 proof_issue:=public.account_payment_proof_issue(reg->>'payment_proof_url');
 IF proof_issue IS NOT NULL THEN issues:=issues||jsonb_build_array(proof_issue); END IF;
 RETURN issues;
END $$;
REVOKE ALL ON FUNCTION public.account_storage_proof_path(text),public.account_payment_proof_issue(text),public.account_registration_issues(jsonb) FROM PUBLIC,anon,authenticated,service_role;

CREATE OR REPLACE FUNCTION public.guard_account_contact() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE lock_key text;
BEGIN
 IF TG_OP='INSERT' OR NEW.name IS DISTINCT FROM OLD.name THEN
   IF NOT public.account_name_valid(NEW.name) THEN RAISE EXCEPTION 'Invalid name' USING ERRCODE='23514'; END IF;
 END IF;
 IF TG_OP='INSERT' OR NEW.email IS DISTINCT FROM OLD.email THEN
   IF NOT public.account_email_valid(NEW.email) THEN RAISE EXCEPTION 'Invalid email' USING ERRCODE='23514'; END IF;
 END IF;
 IF TG_OP='INSERT' OR NEW.phone IS DISTINCT FROM OLD.phone THEN
   IF NOT public.account_phone_valid(NEW.phone,TG_TABLE_NAME='registrations') THEN RAISE EXCEPTION 'Invalid phone' USING ERRCODE='23514'; END IF;
 END IF;
 IF TG_OP='INSERT' OR NEW.nim IS DISTINCT FROM OLD.nim THEN
   IF (TG_TABLE_NAME='registrations' OR NEW.nim IS NOT NULL) AND NOT public.account_nim_valid(NEW.nim) THEN RAISE EXCEPTION 'Invalid Student ID' USING ERRCODE='23514'; END IF;
 END IF;
 -- Serialize all new/edited identities. No existing row rewrite or unsafe
 -- unique-index creation on possibly duplicated historical registrations.
 FOR lock_key IN SELECT k FROM unnest(ARRAY['ulex/email/'||lower(btrim(NEW.email)), 'ulex/nim/'||coalesce(btrim(NEW.nim),'')]) k ORDER BY k LOOP
   PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(lock_key,0));
 END LOOP;
 IF EXISTS(SELECT 1 FROM public.profiles p WHERE lower(btrim(p.email))=lower(btrim(NEW.email)) AND (TG_TABLE_NAME='registrations' OR p.id<>NEW.id)) THEN
   RAISE EXCEPTION 'Email or Student ID already registered' USING ERRCODE='23505';
 END IF;
 IF NEW.nim IS NOT NULL AND EXISTS(SELECT 1 FROM public.profiles p WHERE p.nim=NEW.nim AND (TG_TABLE_NAME='registrations' OR p.id<>NEW.id)) THEN
   RAISE EXCEPTION 'Email or Student ID already registered' USING ERRCODE='23505';
 END IF;
 IF TG_TABLE_NAME='registrations' THEN
   IF NOT public.account_payment_proof_valid(NEW.payment_proof_url) THEN RAISE EXCEPTION 'Valid payment proof required' USING ERRCODE='23514'; END IF;
   IF EXISTS(SELECT 1 FROM public.registrations q WHERE q.id<>NEW.id AND q.status IN ('Pending','Approved') AND (lower(btrim(q.email))=lower(btrim(NEW.email)) OR q.nim=NEW.nim)) THEN
     RAISE EXCEPTION 'Email or Student ID already registered' USING ERRCODE='23505';
   END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER registrations_contact_guard BEFORE INSERT ON public.registrations FOR EACH ROW EXECUTE FUNCTION public.guard_account_contact();
CREATE TRIGGER profiles_contact_guard BEFORE INSERT OR UPDATE OF name,email,nim,phone ON public.profiles FOR EACH ROW EXECUTE FUNCTION public.guard_account_contact();

-- A rejection must not abandon an invitation/provisioning attempt. UPDATE locks
-- the registration row, the same serialization point used by begin approval.
CREATE OR REPLACE FUNCTION public.guard_registration_rejection() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
BEGIN
 IF OLD.status='Pending' AND NEW.status='Rejected' AND EXISTS (
  SELECT 1 FROM public.registration_provisioning WHERE registration_id=OLD.id
 ) THEN
  RAISE EXCEPTION 'Provisioning reconciliation required' USING ERRCODE='23514',
   DETAIL='{"code":"REGISTRATION_RECONCILIATION_REQUIRED"}';
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION public.guard_registration_rejection() FROM PUBLIC,anon,authenticated,service_role;
CREATE TRIGGER registrations_rejection_provisioning_guard BEFORE UPDATE OF status ON public.registrations
 FOR EACH ROW EXECUTE FUNCTION public.guard_registration_rejection();

-- Row policies do not constrain TRUNCATE/TRIGGER/REFERENCES/MAINTAIN.
-- Strip table AND column ACLs; retain only the current Admin list/reject flow.
REVOKE ALL PRIVILEGES ON public.registrations FROM PUBLIC,anon,authenticated;
DO $$ DECLARE col record; BEGIN
 FOR col IN SELECT attname FROM pg_attribute WHERE attrelid='public.registrations'::regclass AND attnum>0 AND NOT attisdropped LOOP
  EXECUTE format('REVOKE ALL PRIVILEGES (%I) ON public.registrations FROM PUBLIC,anon,authenticated',col.attname);
 END LOOP;
END $$;
GRANT SELECT ON public.registrations TO authenticated;
GRANT SELECT,INSERT ON public.registrations TO service_role;
GRANT UPDATE(status,reject_reason) ON public.registrations TO authenticated;
ALTER TABLE public.registrations ENABLE ROW LEVEL SECURITY;
CREATE POLICY registrations_admin_read_guard ON public.registrations AS RESTRICTIVE FOR SELECT TO anon,authenticated USING(public.rls_is_admin());
CREATE POLICY registrations_admin_update_guard ON public.registrations AS RESTRICTIVE FOR UPDATE TO anon,authenticated USING(public.rls_is_admin()) WITH CHECK(public.rls_is_admin());

-- Preserve other buckets' DML flows. A permissive anonymous DELETE policy can
-- remain for review: these restrictive policies deny payment-proofs regardless.
ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY;
ALTER TABLE storage.buckets ENABLE ROW LEVEL SECURITY;
CREATE POLICY payment_proofs_bucket_no_insert ON storage.buckets AS RESTRICTIVE FOR INSERT TO anon,authenticated WITH CHECK(id<>'payment-proofs');
CREATE POLICY payment_proofs_bucket_no_update ON storage.buckets AS RESTRICTIVE FOR UPDATE TO anon,authenticated USING(id<>'payment-proofs') WITH CHECK(id<>'payment-proofs');
CREATE POLICY payment_proofs_bucket_no_delete ON storage.buckets AS RESTRICTIVE FOR DELETE TO anon,authenticated USING(id<>'payment-proofs');

CREATE POLICY payment_proofs_no_browser_read ON storage.objects AS RESTRICTIVE FOR SELECT TO anon,authenticated USING(bucket_id<>'payment-proofs');
CREATE POLICY payment_proofs_no_browser_update ON storage.objects AS RESTRICTIVE FOR UPDATE TO anon,authenticated USING(bucket_id<>'payment-proofs') WITH CHECK(bucket_id<>'payment-proofs');
CREATE POLICY payment_proofs_no_browser_delete ON storage.objects AS RESTRICTIVE FOR DELETE TO anon,authenticated USING(bucket_id<>'payment-proofs');
REVOKE TRUNCATE,REFERENCES,TRIGGER,MAINTAIN ON storage.objects,storage.buckets FROM PUBLIC,anon,authenticated;
GRANT USAGE ON SCHEMA storage TO service_role;
GRANT SELECT,INSERT,DELETE ON storage.objects TO service_role;
GRANT SELECT ON storage.buckets TO service_role;
DO $$ DECLARE tbl text; col record; BEGIN
 FOREACH tbl IN ARRAY ARRAY['storage.objects','storage.buckets'] LOOP
  FOR col IN SELECT attname FROM pg_attribute WHERE attrelid=tbl::regclass AND attnum>0 AND NOT attisdropped LOOP
   EXECUTE format('REVOKE REFERENCES (%I) ON %s FROM PUBLIC,anon,authenticated',col.attname,tbl);
  END LOOP;
 END LOOP;
END $$;


-- Do not silently ignore inherited privileges or unexpected BYPASSRLS roles.
DO $$ DECLARE role_name text; perm text; col record; BEGIN
 FOREACH role_name IN ARRAY ARRAY['anon','authenticated'] LOOP
  IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname=role_name AND (rolsuper OR rolbypassrls)) THEN RAISE EXCEPTION 'Unexpected browser role RLS bypass'; END IF;
  FOREACH perm IN ARRAY ARRAY['INSERT','DELETE','TRUNCATE','REFERENCES','TRIGGER','MAINTAIN'] LOOP
   IF has_table_privilege(role_name,'public.registrations',perm) THEN RAISE EXCEPTION 'Unresolved inherited registration privilege'; END IF;
  END LOOP;
  FOR col IN SELECT attname FROM pg_attribute WHERE attrelid='public.registrations'::regclass AND attnum>0 AND NOT attisdropped LOOP
   IF has_column_privilege(role_name,'public.registrations',col.attname,'INSERT') OR has_column_privilege(role_name,'public.registrations',col.attname,'REFERENCES')
      OR (has_column_privilege(role_name,'public.registrations',col.attname,'UPDATE') AND (role_name='anon' OR col.attname NOT IN ('status','reject_reason'))) THEN
    RAISE EXCEPTION 'Unresolved inherited registration column privilege';
   END IF;
  END LOOP;
  FOR col IN SELECT attrelid,attname FROM pg_attribute WHERE attrelid IN ('storage.objects'::regclass,'storage.buckets'::regclass) AND attnum>0 AND NOT attisdropped LOOP
   IF has_column_privilege(role_name,col.attrelid,col.attname,'REFERENCES') THEN RAISE EXCEPTION 'Unresolved inherited Storage column privilege'; END IF;
  END LOOP;
  FOREACH perm IN ARRAY ARRAY['TRUNCATE','REFERENCES','TRIGGER','MAINTAIN'] LOOP
   IF has_table_privilege(role_name,'storage.objects',perm) OR has_table_privilege(role_name,'storage.buckets',perm) THEN RAISE EXCEPTION 'Unresolved inherited Storage privilege'; END IF;
  END LOOP;
 END LOOP;
END $$;

-- Prevent bypass of public Edge validation via old browser writes/uploads.
CREATE POLICY registrations_submit_edge_only ON public.registrations AS RESTRICTIVE FOR INSERT TO anon,authenticated WITH CHECK(false);
CREATE POLICY payment_proofs_submit_edge_only ON storage.objects AS RESTRICTIVE FOR INSERT TO anon,authenticated WITH CHECK(bucket_id<>'payment-proofs');
UPDATE storage.buckets SET public=false, file_size_limit=5242880, allowed_mime_types=ARRAY['image/jpeg','image/png','image/webp'] WHERE id='payment-proofs';
ALTER TABLE public.registration_provisioning ALTER COLUMN assigned_class_id DROP NOT NULL;

CREATE OR REPLACE FUNCTION public.begin_registration_approval(p_registration_id uuid, p_class_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE reg public.registrations%ROWTYPE; cls public.classes%ROWTYPE; attempt public.registration_provisioning%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL OR NOT public.rls_is_admin() THEN RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501'; END IF;
  SELECT * INTO reg FROM public.registrations WHERE id = p_registration_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Registration not found' USING ERRCODE = 'P0002'; END IF;
  IF reg.status <> 'Pending' THEN RAISE EXCEPTION 'Only Pending registrations may begin approval' USING ERRCODE = '23514'; END IF;
  IF public.account_registration_issues(to_jsonb(reg)) <> '[]'::jsonb THEN
    RAISE EXCEPTION 'Registration correction required' USING ERRCODE='23514',
     DETAIL=jsonb_build_object('code','REGISTRATION_CORRECTION_REQUIRED',
       'issues',public.account_registration_issues(to_jsonb(reg)))::text;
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
  account auth.users%ROWTYPE; student public.profiles%ROWTYPE; profile_exists boolean;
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
  IF public.account_registration_issues(to_jsonb(reg)) <> '[]'::jsonb THEN
    RAISE EXCEPTION 'Registration correction required' USING ERRCODE='23514',
     DETAIL=jsonb_build_object('code','REGISTRATION_CORRECTION_REQUIRED',
       'issues',public.account_registration_issues(to_jsonb(reg)))::text;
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
  -- Account approval does not verify payment. Preserve the recorded payment_status.
  UPDATE public.registrations SET status = 'Approved', assigned_class_id = cls.id WHERE id = reg.id AND status = 'Pending';
  IF NOT FOUND THEN RAISE EXCEPTION 'Final status update not confirmed' USING ERRCODE = '23514'; END IF;
  UPDATE public.registration_provisioning SET auth_user_id = account.id, completed_at = now() WHERE registration_id = reg.id;
  IF NOT FOUND THEN RAISE EXCEPTION 'Provisioning journal update not confirmed' USING ERRCODE = '23514'; END IF;
  RETURN pg_catalog.jsonb_build_object('success', true, 'status', 'Approved', 'auth_user_id', account.id);
END;
$$;

REVOKE ALL ON FUNCTION public.account_name_valid(text), public.account_nim_valid(text),public.account_email_valid(text),public.account_phone_valid(text,boolean),public.account_payment_proof_valid(text),public.guard_account_contact() FROM PUBLIC,anon,authenticated;
-- Preserved005 signatures/security/ACL. No new grants for Admin approval RPCs.
COMMIT;
