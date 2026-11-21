-- DRAFT: apply manually only after separate approval; requires hardened 010.
-- Removes only an empty Class/Chapter association, never a canonical Chapter row.
BEGIN;
CREATE FUNCTION public.delete_class_chapter(p_class_id uuid,p_chapter_id uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
BEGIN
  PERFORM 1 FROM public.profiles p WHERE p.id=auth.uid()
    AND p.role='teacher' AND p.status='Active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active assigned Teacher required' USING ERRCODE='42501';
  END IF;
  PERFORM 1 FROM public.classes c WHERE c.id=p_class_id AND c.teacher_id=auth.uid() FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active assigned Teacher required' USING ERRCODE='42501';
  END IF;
  PERFORM 1 FROM public.class_chapters cc
    WHERE cc.class_id=p_class_id AND cc.chapter_id=p_chapter_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Chapter association not found' USING ERRCODE='P0002';
  END IF;
  -- Includes pending-delete materials; composite FK also protects concurrent uploads.
  IF EXISTS(SELECT 1 FROM public.materials m
            WHERE m.class_id=p_class_id AND m.chapter_id=p_chapter_id) THEN
    RAISE EXCEPTION 'Chapter still contains materials' USING ERRCODE='23503';
  END IF;
  DELETE FROM public.class_chapters WHERE class_id=p_class_id AND chapter_id=p_chapter_id;
  RETURN p_chapter_id;
END;
$$;
REVOKE ALL ON FUNCTION public.delete_class_chapter(uuid,uuid) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION public.delete_class_chapter(uuid,uuid) TO authenticated;
DO $acl$
BEGIN
  IF pg_catalog.has_function_privilege('anon','public.delete_class_chapter(uuid,uuid)','EXECUTE') THEN
    RAISE EXCEPTION 'Anonymous chapter deletion privilege remains' USING ERRCODE='42501';
  END IF;
END;
$acl$;
COMMIT;
