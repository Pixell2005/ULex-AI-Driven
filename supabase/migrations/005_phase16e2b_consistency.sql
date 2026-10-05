-- Phase 16E.2B: atomic review, retryable registration provisioning and capacity.
-- Apply manually after 001-004. No existing RLS or Storage policy is changed.
BEGIN;

CREATE OR REPLACE FUNCTION public.review_level_recommendation(p_recommendation_id uuid, p_decision text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  rec public.level_recommendations%ROWTYPE;
  student public.profiles%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL OR NOT public.rls_is_admin() THEN
    RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501';
  END IF;
  IF p_decision IS NULL OR p_decision NOT IN ('approve', 'reject') THEN
    RAISE EXCEPTION 'Invalid decision' USING ERRCODE = '23514';
  END IF;
  SELECT * INTO rec FROM public.level_recommendations WHERE id = p_recommendation_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Recommendation not found' USING ERRCODE = 'P0002'; END IF;
  IF rec.status <> 'Pending' THEN RAISE EXCEPTION 'Recommendation already processed' USING ERRCODE = '23514'; END IF;
  SELECT * INTO student FROM public.profiles WHERE id = rec.student_id FOR UPDATE;
  IF NOT FOUND OR student.role <> 'student' OR student.status <> 'Active' THEN
    RAISE EXCEPTION 'Student unavailable' USING ERRCODE = '23514';
  END IF;
  IF p_decision = 'approve' THEN
    IF student.cefr_level IS NOT NULL AND student.cefr_level IS DISTINCT FROM rec.current_level THEN
      RAISE EXCEPTION 'Student level changed' USING ERRCODE = '23514';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM public.cefr_levels WHERE code = rec.recommended_level) THEN
      RAISE EXCEPTION 'Target level unavailable' USING ERRCODE = '23514';
    END IF;
    UPDATE public.profiles SET cefr_level = rec.recommended_level WHERE id = student.id;
    IF NOT FOUND THEN RAISE EXCEPTION 'Student update not confirmed' USING ERRCODE = '23514'; END IF;
    UPDATE public.level_recommendations SET status = 'Approved' WHERE id = rec.id AND status = 'Pending';
    IF NOT FOUND THEN RAISE EXCEPTION 'Review update not confirmed' USING ERRCODE = '23514'; END IF;
    RETURN pg_catalog.jsonb_build_object('success', true, 'id', rec.id, 'status', 'Approved', 'cefr_level', rec.recommended_level);
  END IF;
  UPDATE public.level_recommendations SET status = 'Rejected' WHERE id = rec.id AND status = 'Pending';
  IF NOT FOUND THEN RAISE EXCEPTION 'Review update not confirmed' USING ERRCODE = '23514'; END IF;
  RETURN pg_catalog.jsonb_build_object('success', true, 'id', rec.id, 'status', 'Rejected', 'cefr_level', student.cefr_level);
END;
$$;
REVOKE ALL ON FUNCTION public.review_level_recommendation(uuid, text) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.review_level_recommendation(uuid, text) TO authenticated;

-- Private provenance survives an invite timeout/process crash. A single stable
-- nonce identifies the invite attempt; browser roles cannot read/write this table.
CREATE TABLE IF NOT EXISTS public.registration_provisioning (
  registration_id uuid PRIMARY KEY REFERENCES public.registrations(id) ON DELETE RESTRICT,
  assigned_class_id uuid NOT NULL REFERENCES public.classes(id) ON DELETE RESTRICT,
  attempt_id uuid NOT NULL DEFAULT gen_random_uuid(),
  email text NOT NULL,
  nim text NOT NULL,
  name text NOT NULL,
  auth_user_id uuid REFERENCES auth.users(id) ON DELETE RESTRICT,
  completed_at timestamptz
);
ALTER TABLE public.registration_provisioning ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.registration_provisioning FROM PUBLIC, anon, authenticated;
GRANT ALL ON public.registration_provisioning TO service_role;

-- Covers ALL enrollment writers, including legacy service-role inserts. Locking
-- the parent serializes additions with each other and class capacity updates.
CREATE OR REPLACE FUNCTION public.enforce_class_capacity()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE cls public.classes%ROWTYPE; enrolled bigint;
BEGIN
  IF TG_OP = 'UPDATE' AND NEW.class_id = OLD.class_id AND NEW.student_id = OLD.student_id THEN RETURN NEW; END IF;
  SELECT * INTO cls FROM public.classes WHERE id = NEW.class_id FOR UPDATE;
  IF NOT FOUND OR cls.status <> 'Active' THEN RAISE EXCEPTION 'Class unavailable' USING ERRCODE = '23514'; END IF;
  -- Preserve idempotent INSERT ... ON CONFLICT DO NOTHING at full capacity.
  IF EXISTS (SELECT 1 FROM public.class_students WHERE class_id = NEW.class_id AND student_id = NEW.student_id) THEN RETURN NEW; END IF;
  SELECT count(*) INTO enrolled FROM public.class_students WHERE class_id = NEW.class_id;
  IF TG_OP = 'UPDATE' AND OLD.class_id = NEW.class_id THEN enrolled := enrolled - 1; END IF;
  IF enrolled >= cls.capacity THEN RAISE EXCEPTION 'Class capacity reached' USING ERRCODE = '23514'; END IF;
  RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.enforce_class_capacity() FROM PUBLIC, anon, authenticated, service_role;
DROP TRIGGER IF EXISTS class_students_capacity_guard ON public.class_students;
CREATE TRIGGER class_students_capacity_guard BEFORE INSERT OR UPDATE ON public.class_students
FOR EACH ROW EXECUTE FUNCTION public.enforce_class_capacity();

CREATE OR REPLACE FUNCTION public.begin_registration_approval(p_registration_id uuid, p_class_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE reg public.registrations%ROWTYPE; cls public.classes%ROWTYPE; attempt public.registration_provisioning%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL OR NOT public.rls_is_admin() THEN RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501'; END IF;
  SELECT * INTO reg FROM public.registrations WHERE id = p_registration_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Registration not found' USING ERRCODE = 'P0002'; END IF;
  IF reg.status <> 'Pending' THEN RAISE EXCEPTION 'Only Pending registrations may begin approval' USING ERRCODE = '23514'; END IF;
  SELECT * INTO cls FROM public.classes WHERE id = p_class_id FOR UPDATE;
  IF NOT FOUND OR cls.status <> 'Active' THEN RAISE EXCEPTION 'Class unavailable' USING ERRCODE = '23514'; END IF;
  -- Early check avoids sending invites into an already full class. The final
  -- transaction/trigger checks again; this read is not a seat reservation.
  IF (SELECT count(*) FROM public.class_students WHERE class_id = cls.id) >= cls.capacity
     AND NOT EXISTS (SELECT 1 FROM public.class_students cs JOIN public.profiles p ON p.id = cs.student_id
                     WHERE cs.class_id = cls.id AND lower(btrim(p.email)) = lower(btrim(reg.email)) AND p.nim = reg.nim) THEN
    RAISE EXCEPTION 'Class capacity reached' USING ERRCODE = '23514';
  END IF;
  INSERT INTO public.registration_provisioning(registration_id, assigned_class_id, email, nim, name)
  VALUES(reg.id, cls.id, lower(btrim(reg.email)), reg.nim, reg.name) ON CONFLICT (registration_id) DO NOTHING;
  SELECT * INTO attempt FROM public.registration_provisioning WHERE registration_id = reg.id FOR UPDATE;
  IF attempt.assigned_class_id <> cls.id OR attempt.email <> lower(btrim(reg.email)) OR attempt.nim <> reg.nim OR attempt.name <> reg.name THEN
    RAISE EXCEPTION 'Provisioning identity or class changed; reconciliation required' USING ERRCODE = '23514';
  END IF;
  RETURN pg_catalog.jsonb_build_object('success', true, 'registration_id', reg.id, 'assigned_class_id', cls.id,
    'attempt_id', attempt.attempt_id, 'name', reg.name, 'email', attempt.email, 'nim', reg.nim, 'phone', reg.phone, 'class_name', cls.name);
END;
$$;
REVOKE ALL ON FUNCTION public.begin_registration_approval(uuid, uuid) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.begin_registration_approval(uuid, uuid) TO authenticated;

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
  IF reg.status = 'Approved' AND reg.assigned_class_id = p_class_id AND attempt.auth_user_id = p_auth_user_id
    AND EXISTS (SELECT 1 FROM public.profiles WHERE id = p_auth_user_id AND role = 'student' AND status = 'Active'
      AND lower(btrim(email)) = attempt.email AND nim = reg.nim AND name = reg.name)
    AND EXISTS (SELECT 1 FROM public.class_students WHERE class_id = p_class_id AND student_id = p_auth_user_id) THEN
    RETURN pg_catalog.jsonb_build_object('success', true, 'status', 'Approved', 'auth_user_id', p_auth_user_id);
  END IF;
  IF reg.status <> 'Pending' THEN RAISE EXCEPTION 'Registration no longer Pending' USING ERRCODE = '23514'; END IF;
  SELECT * INTO cls FROM public.classes WHERE id = p_class_id FOR UPDATE;
  IF NOT FOUND OR cls.status <> 'Active' THEN RAISE EXCEPTION 'Class unavailable' USING ERRCODE = '23514'; END IF;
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
  INSERT INTO public.class_students(class_id, student_id) VALUES(cls.id, account.id)
  ON CONFLICT (class_id, student_id) DO NOTHING;
  IF NOT EXISTS (SELECT 1 FROM public.class_students WHERE class_id = cls.id AND student_id = account.id) THEN
    RAISE EXCEPTION 'Enrollment not confirmed' USING ERRCODE = '23514';
  END IF;
  UPDATE public.registrations SET status = 'Approved', assigned_class_id = cls.id WHERE id = reg.id AND status = 'Pending';
  IF NOT FOUND THEN RAISE EXCEPTION 'Final status update not confirmed' USING ERRCODE = '23514'; END IF;
  UPDATE public.registration_provisioning SET auth_user_id = account.id, completed_at = now() WHERE registration_id = reg.id;
  IF NOT FOUND THEN RAISE EXCEPTION 'Provisioning journal update not confirmed' USING ERRCODE = '23514'; END IF;
  RETURN pg_catalog.jsonb_build_object('success', true, 'status', 'Approved', 'auth_user_id', account.id);
END;
$$;
REVOKE ALL ON FUNCTION public.complete_registration_approval(uuid, uuid, uuid) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.complete_registration_approval(uuid, uuid, uuid) TO authenticated;

COMMIT;
