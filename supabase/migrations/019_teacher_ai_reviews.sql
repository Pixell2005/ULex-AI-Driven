BEGIN;

CREATE TABLE public.teacher_ai_reviews (
  session_id uuid NOT NULL REFERENCES public.practice_sessions(id) ON DELETE CASCADE,
  teacher_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
  status text NOT NULL CHECK (status IN ('valid', 'needs_revision')),
  notes text CHECK (notes ~ '[^[:space:]]' AND char_length(notes) <= 2000),
  reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (session_id, teacher_id),
  CHECK (status <> 'needs_revision' OR notes IS NOT NULL)
);
ALTER TABLE public.teacher_ai_reviews ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.teacher_ai_reviews FROM PUBLIC, anon, authenticated, service_role;

-- Existing analytics may include a Student's activity across classes. Reviews
-- use the class of the session's material and that exact class's enrollment.
CREATE SCHEMA ulex_teacher_ai_review_private;
REVOKE ALL ON SCHEMA ulex_teacher_ai_review_private FROM PUBLIC, anon, authenticated, service_role;
CREATE VIEW ulex_teacher_ai_review_private.completed_sessions AS
SELECT s.id AS session_id, s.student_id, p.name AS student_name, s.material_id,
       m.title AS material_title, c.name AS class_name, s.skill,
       s.cefr_level_at_session AS level, s.created_at, s.score,
       CASE WHEN r.session_id IS NOT NULL THEN
         jsonb_build_object('status', r.status, 'notes', r.notes, 'reviewed_at', r.reviewed_at)
       END AS review
FROM public.practice_sessions s
JOIN public.materials m ON m.id = s.material_id
JOIN public.classes c ON c.id = m.class_id
JOIN public.class_students e ON e.class_id = c.id AND e.student_id = s.student_id
JOIN public.profiles p ON p.id = s.student_id
LEFT JOIN public.teacher_ai_reviews r ON r.session_id = s.id AND r.teacher_id = c.teacher_id
WHERE c.teacher_id = auth.uid() AND s.score IS NOT NULL;
REVOKE ALL ON ulex_teacher_ai_review_private.completed_sessions FROM PUBLIC, anon, authenticated, service_role;

CREATE FUNCTION public.list_teacher_ai_reviews(p_student_id uuid, p_offset integer)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
DECLARE result jsonb;
BEGIN
  IF NOT public.rls_is_teacher() THEN
    RAISE EXCEPTION 'Active Teacher required' USING ERRCODE = '42501';
  END IF;
  IF p_student_id IS NULL OR p_offset IS NULL OR p_offset NOT BETWEEN 0 AND 100000 THEN
    RAISE EXCEPTION 'Invalid review list request' USING ERRCODE = '23514';
  END IF;

  WITH page AS MATERIALIZED (
    SELECT s.* FROM ulex_teacher_ai_review_private.completed_sessions s
    WHERE s.student_id = p_student_id
    ORDER BY s.created_at DESC, s.session_id DESC
    LIMIT 11 OFFSET p_offset
  ), items AS (
    SELECT * FROM page ORDER BY created_at DESC, session_id DESC LIMIT 10
  )
  SELECT jsonb_build_object(
    'success', true,
    'items', (
      SELECT coalesce(jsonb_agg(to_jsonb(i) - 'student_name' ORDER BY i.created_at DESC, i.session_id DESC), '[]'::jsonb)
      FROM items i
    ),
    'has_more', (SELECT count(*) > 10 FROM page)
  ) INTO result;
  RETURN result;
END;
$$;

CREATE FUNCTION public.get_teacher_ai_review_context(p_session_id uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
DECLARE result jsonb;
BEGIN
  IF NOT public.rls_is_teacher() THEN
    RAISE EXCEPTION 'Active Teacher required' USING ERRCODE = '42501';
  END IF;

  SELECT to_jsonb(s) INTO result FROM ulex_teacher_ai_review_private.completed_sessions s
  WHERE s.session_id = p_session_id;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Practice session not found' USING ERRCODE = 'P0002';
  END IF;
  RETURN result || jsonb_build_object('success', true);
END;
$$;

CREATE FUNCTION public.save_teacher_ai_review(p_session_id uuid, p_status text, p_notes text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  reviewer uuid := auth.uid();
  material_class uuid;
  clean_notes text := nullif(regexp_replace(p_notes, '^[[:space:]]+|[[:space:]]+$', '', 'g'), '');
  result jsonb;
BEGIN
  PERFORM 1 FROM public.profiles
  WHERE id = reviewer AND role = 'teacher' AND status = 'Active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active Teacher required' USING ERRCODE = '42501';
  END IF;
  IF p_status IS NULL OR p_status NOT IN ('valid', 'needs_revision')
     OR char_length(clean_notes) > 2000 OR (p_status = 'needs_revision' AND clean_notes IS NULL) THEN
    RAISE EXCEPTION 'Invalid review status or notes' USING ERRCODE = '23514';
  END IF;

  SELECT m.class_id INTO material_class
  FROM public.practice_sessions s JOIN public.materials m ON m.id = s.material_id
  WHERE s.id = p_session_id AND s.score IS NOT NULL;

  -- Keep the class/roster and completed session authorization stable during the write.
  -- Archiving keeps historical results reviewable while ownership and enrollment remain.
  PERFORM 1 FROM public.classes WHERE id = material_class AND teacher_id = reviewer FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Practice session not found' USING ERRCODE = 'P0002';
  END IF;

  PERFORM 1 FROM public.practice_sessions s
  JOIN public.materials m ON m.id = s.material_id
  JOIN public.class_students e ON e.class_id = m.class_id AND e.student_id = s.student_id
  WHERE s.id = p_session_id AND s.score IS NOT NULL AND m.class_id = material_class
  FOR SHARE OF m, e, s;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Practice session not found' USING ERRCODE = 'P0002';
  END IF;

  INSERT INTO public.teacher_ai_reviews AS r (session_id, teacher_id, status, notes)
  VALUES (p_session_id, reviewer, p_status, clean_notes)
  ON CONFLICT (session_id, teacher_id) DO UPDATE
  SET status = excluded.status, notes = excluded.notes, reviewed_at = clock_timestamp()
  RETURNING jsonb_build_object('status', r.status, 'notes', r.notes, 'reviewed_at', r.reviewed_at) INTO result;
  RETURN jsonb_build_object('success', true, 'review', result);
END;
$$;

REVOKE ALL ON FUNCTION public.list_teacher_ai_reviews(uuid, integer) FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.get_teacher_ai_review_context(uuid) FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.save_teacher_ai_review(uuid, text, text) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.list_teacher_ai_reviews(uuid, integer) TO authenticated;
GRANT EXECUTE ON FUNCTION public.get_teacher_ai_review_context(uuid) TO authenticated;
GRANT EXECUTE ON FUNCTION public.save_teacher_ai_review(uuid, text, text) TO authenticated;

NOTIFY pgrst, 'reload schema';
COMMIT;
