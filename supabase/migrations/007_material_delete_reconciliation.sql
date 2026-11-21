-- OFFLINE ONLY until manually reviewed/applied. No Storage policy changes.
BEGIN;
ALTER TABLE public.materials ADD COLUMN IF NOT EXISTS deletion_state text NOT NULL DEFAULT 'active';
ALTER TABLE public.materials ADD CONSTRAINT materials_deletion_state_check CHECK (deletion_state IN ('active', 'pending_delete'));

CREATE POLICY materials_pending_visibility ON public.materials AS RESTRICTIVE FOR SELECT TO authenticated
USING (deletion_state = 'active' OR public.rls_is_teacher() OR public.rls_is_admin());

CREATE FUNCTION public.guard_material_deletion() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
  IF NEW.deletion_state IS DISTINCT FROM OLD.deletion_state THEN
    IF current_user NOT IN ('service_role', 'postgres') THEN
      RAISE EXCEPTION 'Backend material cleanup required' USING ERRCODE = '42501';
    END IF;
    IF OLD.deletion_state = 'pending_delete' THEN
      RAISE EXCEPTION 'Pending cleanup cannot be reactivated' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (SELECT 1 FROM public.practice_sessions WHERE material_id = OLD.id) THEN
      RAISE EXCEPTION 'Material is used in practice history' USING ERRCODE = '23514';
    END IF;
  END IF;
  IF OLD.deletion_state = 'pending_delete' AND NEW.file_url IS DISTINCT FROM OLD.file_url THEN
    RAISE EXCEPTION 'Pending cleanup locator is immutable' USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION public.guard_material_deletion() FROM PUBLIC, anon, authenticated;
CREATE TRIGGER guard_material_deletion BEFORE UPDATE ON public.materials FOR EACH ROW EXECUTE FUNCTION public.guard_material_deletion();

CREATE FUNCTION public.guard_pending_material_practice() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE state text;
BEGIN
  -- SHARE conflicts with marking the parent pending, including concurrent writes.
  SELECT deletion_state INTO state FROM public.materials WHERE id = NEW.material_id FOR SHARE;
  IF state = 'pending_delete' THEN
    RAISE EXCEPTION 'Material cleanup is pending' USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION public.guard_pending_material_practice() FROM PUBLIC, anon, authenticated;
CREATE TRIGGER guard_pending_material_practice BEFORE INSERT OR UPDATE OF material_id ON public.practice_sessions
FOR EACH ROW EXECUTE FUNCTION public.guard_pending_material_practice();
COMMIT;
