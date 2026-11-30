BEGIN;

ALTER TABLE public.registrations
  ADD COLUMN rejection_email_status text
    CHECK (rejection_email_status IN ('pending', 'uncertain', 'sent')),
  ADD COLUMN rejection_email_started_at timestamptz,
  ADD CONSTRAINT registrations_rejection_reason_required
    CHECK (status <> 'Rejected' OR (
      reject_reason IS NOT NULL AND reject_reason ~ '[^[:space:]]'
      AND char_length(reject_reason) <= 1000
    )) NOT VALID;

-- Keep existing profile corrections separate from decisions and delivery metadata.
REVOKE UPDATE ON public.registrations FROM anon, authenticated;
GRANT UPDATE (name, email, nim, phone, payment_proof_url, payment_status, notes, assigned_class_id)
  ON public.registrations TO authenticated;
CREATE POLICY registrations_keep_rejected_record
  ON public.registrations AS RESTRICTIVE FOR UPDATE TO authenticated
  USING (status <> 'Rejected');

CREATE FUNCTION public.reject_registration(p_registration_id uuid, p_reject_reason text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE reg public.registrations%ROWTYPE;
  rejection text := regexp_replace(p_reject_reason, '^[[:space:]]+|[[:space:]]+$', '', 'g');
BEGIN
  IF auth.uid() IS NULL OR NOT public.rls_is_admin() THEN
    RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501';
  END IF;
  IF rejection IS NULL OR char_length(rejection) NOT BETWEEN 1 AND 1000 THEN
    RAISE EXCEPTION 'Rejection reason required' USING ERRCODE = '23514';
  END IF;

  SELECT * INTO reg FROM public.registrations WHERE id = p_registration_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Registration not found' USING ERRCODE = 'P0002'; END IF;
  IF reg.status = 'Rejected' AND reg.reject_reason = rejection AND reg.rejection_email_status IS NOT NULL THEN
    RETURN jsonb_build_object('success', true, 'id', reg.id, 'status', reg.status);
  END IF;
  IF reg.status <> 'Pending' THEN
    RAISE EXCEPTION 'Registration already processed' USING ERRCODE = '23514';
  END IF;
  IF EXISTS (SELECT 1 FROM public.registration_provisioning WHERE registration_id = reg.id) THEN
    RAISE EXCEPTION 'Existing approval attempt requires reconciliation' USING ERRCODE = '23514';
  END IF;
  UPDATE public.registrations
     SET status = 'Rejected', reject_reason = rejection, rejection_email_status = 'pending'
   WHERE id = reg.id;
  RETURN jsonb_build_object('success', true, 'id', reg.id, 'status', 'Rejected');
END;
$$;
REVOKE ALL ON FUNCTION public.reject_registration(uuid, text) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.reject_registration(uuid, text) TO authenticated;

-- Keep the Admin's reason out of the Student-readable recommendation row.
CREATE TABLE public.level_recommendation_rejections (
  recommendation_id uuid PRIMARY KEY REFERENCES public.level_recommendations(id) ON DELETE CASCADE,
  reason text NOT NULL CHECK (reason ~ '[^[:space:]]' AND char_length(reason) <= 1000)
);
ALTER TABLE public.level_recommendation_rejections ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.level_recommendation_rejections FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON public.level_recommendation_rejections TO authenticated;
CREATE POLICY level_recommendation_rejections_read ON public.level_recommendation_rejections
  FOR SELECT TO authenticated USING (
    public.rls_is_admin() OR (public.rls_is_teacher() AND EXISTS (
      SELECT 1 FROM public.level_recommendations r
      WHERE r.id = recommendation_id AND r.teacher_id = auth.uid()
    ))
  );

-- Keep decision writes on the existing trusted review path.
REVOKE UPDATE ON public.level_recommendations FROM authenticated;
CREATE POLICY level_recommendations_start_pending ON public.level_recommendations
  AS RESTRICTIVE FOR INSERT TO authenticated WITH CHECK (status = 'Pending');

CREATE FUNCTION public.review_level_recommendation(p_recommendation_id uuid, p_decision text, p_reject_reason text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE rec public.level_recommendations%ROWTYPE;
  student public.profiles%ROWTYPE;
  rejection text := regexp_replace(p_reject_reason, '^[[:space:]]+|[[:space:]]+$', '', 'g');
BEGIN
  IF auth.uid() IS NULL OR NOT public.rls_is_admin() THEN
    RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501';
  END IF;
  IF p_decision IS NULL OR p_decision NOT IN ('approve', 'reject') THEN
    RAISE EXCEPTION 'Invalid decision' USING ERRCODE = '23514';
  END IF;
  IF p_decision = 'reject' AND (rejection IS NULL OR char_length(rejection) NOT BETWEEN 1 AND 1000) THEN
    RAISE EXCEPTION 'Rejection reason required' USING ERRCODE = '23514';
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
    RETURN jsonb_build_object('success', true, 'id', rec.id, 'status', 'Approved', 'cefr_level', rec.recommended_level);
  END IF;
  INSERT INTO public.level_recommendation_rejections (recommendation_id, reason) VALUES (rec.id, rejection);
  UPDATE public.level_recommendations SET status = 'Rejected' WHERE id = rec.id AND status = 'Pending';
  IF NOT FOUND THEN RAISE EXCEPTION 'Review update not confirmed' USING ERRCODE = '23514'; END IF;
  RETURN jsonb_build_object('success', true, 'id', rec.id, 'status', 'Rejected', 'cefr_level', student.cefr_level);
END;
$$;
REVOKE ALL ON FUNCTION public.review_level_recommendation(uuid, text, text) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.review_level_recommendation(uuid, text, text) TO authenticated;

-- Older clients can still approve while frontend and backend deploy.
CREATE OR REPLACE FUNCTION public.review_level_recommendation(p_recommendation_id uuid, p_decision text)
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$
  SELECT public.review_level_recommendation(p_recommendation_id, p_decision, NULL::text);
$$;

NOTIFY pgrst, 'reload schema';
COMMIT;
