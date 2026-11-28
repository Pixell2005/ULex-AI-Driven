BEGIN;

-- Scope archiving to a class's chapter. A shared chapter can remain active in
-- another class. Individual material archive flags are independent of this.
ALTER TABLE public.class_chapters ADD COLUMN archived_at timestamptz;

CREATE FUNCTION public.set_class_chapter_archived(p_class_id uuid, p_chapter_id uuid, p_archived boolean)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  PERFORM 1 FROM public.profiles
  WHERE id = auth.uid() AND role = 'teacher' AND status = 'Active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active assigned Teacher required' USING ERRCODE = '42501';
  END IF;
  IF p_archived IS NULL THEN
    RAISE EXCEPTION 'Archive state required' USING ERRCODE = '22023';
  END IF;
  PERFORM 1 FROM public.classes
  WHERE id = p_class_id AND teacher_id = auth.uid() AND status = 'Active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active assigned Teacher class required' USING ERRCODE = '42501';
  END IF;
  PERFORM 1 FROM public.class_chapters
  WHERE class_id = p_class_id AND chapter_id = p_chapter_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Chapter association not found' USING ERRCODE = 'P0002';
  END IF;
  UPDATE public.class_chapters SET archived_at = CASE WHEN p_archived THEN now() ELSE NULL END
  WHERE class_id = p_class_id AND chapter_id = p_chapter_id
    AND (archived_at IS NOT NULL) IS DISTINCT FROM p_archived;
  RETURN p_chapter_id;
END;
$$;
REVOKE ALL ON FUNCTION public.set_class_chapter_archived(uuid, uuid, boolean) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.set_class_chapter_archived(uuid, uuid, boolean) TO authenticated;

CREATE FUNCTION public.list_teacher_class_chapters(p_class_id uuid)
RETURNS TABLE(id uuid, number text, title text, sort_order integer, archived_at timestamptz)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
  SELECT c.id, c.number, c.title, cc.sort_order, cc.archived_at
  FROM public.class_chapters cc
  JOIN public.chapters c ON c.id = cc.chapter_id
  JOIN public.classes cls ON cls.id = cc.class_id
  WHERE cc.class_id = p_class_id AND cls.teacher_id = auth.uid() AND cls.status = 'Active'
    AND public.rls_is_teacher()
  ORDER BY cc.sort_order, c.id;
$$;
REVOKE ALL ON FUNCTION public.list_teacher_class_chapters(uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.list_teacher_class_chapters(uuid) TO authenticated;

CREATE OR REPLACE FUNCTION public.list_class_chapters(p_class_id uuid DEFAULT NULL)
RETURNS TABLE(id uuid,class_id uuid,number text,title text,description text,
              sort_order integer,material_count bigint)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
  SELECT c.id,cc.class_id,c.number,c.title,c.description,cc.sort_order,
    (SELECT count(*) FROM public.materials m
     WHERE m.class_id=cc.class_id AND m.chapter_id=c.id
       AND m.deletion_state='active' AND m.archived_at IS NULL)
  FROM public.class_chapters cc
  JOIN public.chapters c ON c.id=cc.chapter_id
  JOIN public.classes cls ON cls.id=cc.class_id
  WHERE cls.status='Active' AND cc.archived_at IS NULL
    AND (p_class_id IS NULL OR cc.class_id=p_class_id)
  ORDER BY cc.sort_order,cc.class_id,c.id;
$$;

-- Keep the lock order class -> chapter association -> material. New practice
-- and uploads serialize with archiving while existing results remain readable.
CREATE FUNCTION public.lock_active_class_chapter(p_class_id uuid, p_chapter_id uuid)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  PERFORM public.lock_active_class(p_class_id);
  PERFORM 1 FROM public.class_chapters
  WHERE class_id = p_class_id AND chapter_id = p_chapter_id AND archived_at IS NULL FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Chapter is unavailable' USING ERRCODE = '23514';
  END IF;
END;
$$;
REVOKE ALL ON FUNCTION public.lock_active_class_chapter(uuid, uuid) FROM PUBLIC, anon, authenticated;

CREATE FUNCTION public.guard_material_in_active_chapter()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  PERFORM public.lock_active_class_chapter(NEW.class_id, NEW.chapter_id);
  RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.guard_material_in_active_chapter() FROM PUBLIC, anon, authenticated;
DROP TRIGGER guard_material_in_active_class ON public.materials;
CREATE TRIGGER guard_material_in_active_chapter BEFORE INSERT ON public.materials
  FOR EACH ROW EXECUTE FUNCTION public.guard_material_in_active_chapter();

CREATE OR REPLACE FUNCTION public.lock_practice_material(p_material_id uuid, p_class_id uuid)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE material_chapter uuid;
BEGIN
  SELECT chapter_id INTO material_chapter FROM public.materials
  WHERE id = p_material_id AND class_id = p_class_id;
  PERFORM public.lock_active_class_chapter(p_class_id, material_chapter);
  PERFORM 1 FROM public.materials
  WHERE id = p_material_id AND class_id = p_class_id AND chapter_id = material_chapter
    AND archived_at IS NULL AND deletion_state = 'active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Material is unavailable' USING ERRCODE = '23514';
  END IF;
END;
$$;

COMMIT;
