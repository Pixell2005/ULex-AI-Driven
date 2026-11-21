-- Functional rollback only: retains approval validation and private helpers.
BEGIN;
DO $$ BEGIN RAISE EXCEPTION 'NONDEPLOYABLE OPTIONAL CLASS ROLLBACK'; END $$;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM public.registration_provisioning WHERE assigned_class_id IS NULL) THEN
  RAISE EXCEPTION 'Rollback refused: nullable journals must be preserved; use compatible UI rollback or fix forward';
 END IF;
END $$;
CREATE OR REPLACE FUNCTION public.begin_registration_approval(p_registration_id uuid, p_class_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE reg public.registrations%ROWTYPE; cls public.classes%ROWTYPE; attempt public.registration_provisioning%ROWTYPE; issues jsonb; existing_attempt boolean;
BEGIN
  IF auth.uid() IS NULL OR NOT public.rls_is_admin() THEN RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501'; END IF;
  IF p_class_id IS NULL THEN RAISE EXCEPTION 'Class required' USING ERRCODE='23514'; END IF;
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
  IF p_class_id IS NULL THEN RAISE EXCEPTION 'Class required' USING ERRCODE='23514'; END IF;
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
ALTER TABLE public.registration_provisioning ALTER COLUMN assigned_class_id SET NOT NULL;
COMMIT;
