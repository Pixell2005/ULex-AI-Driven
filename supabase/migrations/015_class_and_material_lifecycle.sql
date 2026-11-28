BEGIN;

ALTER TABLE public.classes DROP CONSTRAINT classes_status_check;
ALTER TABLE public.classes ADD CONSTRAINT classes_status_check CHECK (status IN ('Active', 'Archived'));
ALTER TABLE public.materials ADD COLUMN archived_at timestamptz;
ALTER TABLE public.materials ADD CONSTRAINT materials_archive_state_check
  CHECK (archived_at IS NULL OR deletion_state = 'active');

-- A class must never be deleted by silently clearing a registration's assignment.
ALTER TABLE public.registrations DROP CONSTRAINT registrations_assigned_class_id_fkey;
ALTER TABLE public.registrations ADD CONSTRAINT registrations_assigned_class_id_fkey
  FOREIGN KEY (assigned_class_id) REFERENCES public.classes(id) ON DELETE RESTRICT;

REVOKE UPDATE ON public.classes FROM authenticated;
GRANT UPDATE (name, description, teacher_id, capacity) ON public.classes TO authenticated;
ALTER POLICY classes_insert_admin ON public.classes
  WITH CHECK (public.rls_is_admin() AND status = 'Active');

CREATE FUNCTION public.manage_class_lifecycle(p_class_id uuid, p_action text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  PERFORM 1 FROM public.profiles
  WHERE id = auth.uid() AND role = 'admin' AND status = 'Active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active Admin required' USING ERRCODE = '42501';
  END IF;
  IF p_action IS NULL OR p_action NOT IN ('archive', 'restore', 'delete') THEN
    RAISE EXCEPTION 'Invalid class action' USING ERRCODE = '22023';
  END IF;
  PERFORM 1 FROM public.classes WHERE id = p_class_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Class not found' USING ERRCODE = 'P0002';
  END IF;

  IF p_action = 'delete' THEN
    IF EXISTS (SELECT 1 FROM public.class_students WHERE class_id = p_class_id)
       OR EXISTS (SELECT 1 FROM public.class_chapters WHERE class_id = p_class_id)
       OR EXISTS (SELECT 1 FROM public.materials WHERE class_id = p_class_id)
       OR EXISTS (SELECT 1 FROM public.registrations WHERE assigned_class_id = p_class_id)
       OR EXISTS (SELECT 1 FROM public.registration_provisioning WHERE assigned_class_id = p_class_id) THEN
      RAISE EXCEPTION 'Class still has related records' USING ERRCODE = '23503';
    END IF;
    DELETE FROM public.classes WHERE id = p_class_id;
  ELSIF p_action = 'archive' THEN
    IF EXISTS (
      SELECT 1 FROM public.registration_provisioning
      WHERE assigned_class_id = p_class_id AND completed_at IS NULL
    ) THEN
      RAISE EXCEPTION 'Class has an unfinished registration approval' USING ERRCODE = '55000';
    END IF;
    UPDATE public.classes SET status = 'Archived' WHERE id = p_class_id AND status = 'Active';
  ELSE
    UPDATE public.classes SET status = 'Active' WHERE id = p_class_id AND status = 'Archived';
  END IF;
  RETURN p_class_id;
END;
$$;
REVOKE ALL ON FUNCTION public.manage_class_lifecycle(uuid, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.manage_class_lifecycle(uuid, text) TO authenticated;

CREATE FUNCTION public.set_material_archived(p_material_id uuid, p_archived boolean)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE material_class uuid; state text;
BEGIN
  PERFORM 1 FROM public.profiles
  WHERE id = auth.uid() AND role = 'teacher' AND status = 'Active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active assigned Teacher required' USING ERRCODE = '42501';
  END IF;
  IF p_archived IS NULL THEN
    RAISE EXCEPTION 'Archive state required' USING ERRCODE = '22023';
  END IF;
  SELECT class_id INTO material_class FROM public.materials WHERE id = p_material_id;
  PERFORM 1 FROM public.classes WHERE id = material_class AND teacher_id = auth.uid() FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active assigned Teacher required' USING ERRCODE = '42501';
  END IF;
  SELECT deletion_state INTO state FROM public.materials
  WHERE id = p_material_id AND class_id = material_class FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Material not found' USING ERRCODE = 'P0002';
  END IF;
  IF state <> 'active' THEN
    RAISE EXCEPTION 'Material cleanup is pending' USING ERRCODE = '55000';
  END IF;
  UPDATE public.materials SET archived_at = CASE WHEN p_archived THEN now() ELSE NULL END
  WHERE id = p_material_id AND (archived_at IS NOT NULL) IS DISTINCT FROM p_archived;
  RETURN p_material_id;
END;
$$;
REVOKE ALL ON FUNCTION public.set_material_archived(uuid, boolean) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.set_material_archived(uuid, boolean) TO authenticated;

-- Lock the parent before its material so generation and class/material changes serialize.
CREATE FUNCTION public.lock_active_class(p_class_id uuid)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  PERFORM 1 FROM public.classes WHERE id = p_class_id AND status = 'Active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Class is unavailable' USING ERRCODE = '23514';
  END IF;
END;
$$;
REVOKE ALL ON FUNCTION public.lock_active_class(uuid) FROM PUBLIC, anon, authenticated;

CREATE FUNCTION public.guard_content_in_active_class()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  PERFORM public.lock_active_class(NEW.class_id);
  RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.guard_content_in_active_class() FROM PUBLIC, anon, authenticated;
CREATE TRIGGER guard_material_in_active_class BEFORE INSERT ON public.materials
  FOR EACH ROW EXECUTE FUNCTION public.guard_content_in_active_class();
CREATE TRIGGER guard_chapter_in_active_class BEFORE INSERT ON public.class_chapters
  FOR EACH ROW EXECUTE FUNCTION public.guard_content_in_active_class();

CREATE FUNCTION public.lock_practice_material(p_material_id uuid, p_class_id uuid)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  PERFORM public.lock_active_class(p_class_id);
  PERFORM 1 FROM public.materials
  WHERE id = p_material_id AND class_id = p_class_id
    AND archived_at IS NULL AND deletion_state = 'active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Material is unavailable' USING ERRCODE = '23514';
  END IF;
END;
$$;
REVOKE ALL ON FUNCTION public.lock_practice_material(uuid, uuid) FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.guard_pending_material_practice()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE material_class uuid;
BEGIN
  SELECT class_id INTO material_class FROM public.materials WHERE id = NEW.material_id;
  PERFORM public.lock_practice_material(NEW.material_id, material_class);
  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.assert_generation_access(p_owner uuid, p_material uuid, p_skill text, p_level text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE p public.profiles%ROWTYPE; m public.materials%ROWTYPE;
BEGIN
    SELECT * INTO p FROM public.profiles WHERE id=p_owner;
    SELECT * INTO m FROM public.materials WHERE id=p_material;
    IF p.id IS NULL OR m.id IS NULL OR p.status <> 'Active'
       OR p.role NOT IN ('student','teacher','admin') THEN
        RAISE EXCEPTION 'Generation access denied' USING ERRCODE='42501';
    END IF;
    IF p_skill IS NULL OR p_skill NOT IN ('reading','listening','writing','speaking')
       OR p_level IS NULL OR NOT EXISTS (SELECT 1 FROM public.cefr_levels WHERE code=p_level) THEN
        RAISE EXCEPTION 'Invalid practice context' USING ERRCODE='22023';
    END IF;
    IF p.role='student' AND (p.cefr_level IS NULL OR p.cefr_level <> p_level) THEN
        RAISE EXCEPTION 'Practice level changed' USING ERRCODE='23514';
    END IF;
    IF p.role='student' AND NOT EXISTS (SELECT 1 FROM public.class_students WHERE student_id=p_owner AND class_id=m.class_id) THEN
        RAISE EXCEPTION 'Generation access denied' USING ERRCODE='42501';
    END IF;
    IF p.role='teacher' AND m.added_by <> p_owner AND NOT EXISTS (SELECT 1 FROM public.classes WHERE id=m.class_id AND teacher_id=p_owner) THEN
        RAISE EXCEPTION 'Generation access denied' USING ERRCODE='42501';
    END IF;
    PERFORM public.lock_practice_material(m.id, m.class_id);
END $$;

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
  WHERE cls.status='Active' AND (p_class_id IS NULL OR cc.class_id=p_class_id)
  ORDER BY cc.sort_order,cc.class_id,c.id;
$$;

COMMIT;
