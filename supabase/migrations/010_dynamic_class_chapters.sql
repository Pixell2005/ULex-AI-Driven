-- DRAFT: review and approve before deployment. Never executed by this task.
-- Requires 001-007. Existing chapter/material IDs and Storage locators are unchanged.
BEGIN;
-- Bounded failure, not automatic retries. No global server settings change.
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';
-- Freeze legacy associations until mapping and composite FK validation complete.
LOCK TABLE public.materials IN SHARE MODE;
CREATE SCHEMA ulex_chapter_private;
REVOKE ALL ON SCHEMA ulex_chapter_private FROM PUBLIC,anon,authenticated;
GRANT USAGE ON SCHEMA ulex_chapter_private TO authenticated;
-- Keep legacy shared chapter identities; only the association is class-specific.
CREATE TABLE public.class_chapters (
  class_id uuid NOT NULL REFERENCES public.classes(id) ON DELETE RESTRICT,
  chapter_id uuid NOT NULL REFERENCES public.chapters(id) ON DELETE RESTRICT,
  sort_order integer NOT NULL,
  PRIMARY KEY(class_id, chapter_id),
  UNIQUE(class_id, sort_order)
);
-- Narrow compatibility mapping: existing materials only, never all global chapters.
-- No material, chapter, session or result row is rewritten.
INSERT INTO public.class_chapters(class_id, chapter_id, sort_order)
SELECT DISTINCT m.class_id, m.chapter_id, c.sort_order
FROM public.materials m JOIN public.chapters c ON c.id=m.chapter_id;
-- Ordering is now unique within a Class, not across unrelated Classes.
ALTER TABLE public.chapters DROP CONSTRAINT chapters_number_unique;
ALTER TABLE public.chapters DROP CONSTRAINT chapters_sort_order_unique;
ALTER TABLE public.materials ADD CONSTRAINT materials_class_chapter_fk
  FOREIGN KEY(class_id,chapter_id) REFERENCES public.class_chapters(class_id,chapter_id)
  ON DELETE RESTRICT;

CREATE FUNCTION ulex_chapter_private.can_access_chapter_class(p_class_id uuid)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path='' AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.profiles p JOIN public.classes c ON c.id=p_class_id
    WHERE p.id=auth.uid() AND p.status='Active' AND (
      p.role='admin' OR (p.role='teacher' AND c.teacher_id=p.id) OR
      (p.role='student' AND EXISTS (SELECT 1 FROM public.class_students cs
        WHERE cs.class_id=c.id AND cs.student_id=p.id))
    )
  );
$$;
REVOKE ALL ON FUNCTION ulex_chapter_private.can_access_chapter_class(uuid) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION ulex_chapter_private.can_access_chapter_class(uuid) TO authenticated;

ALTER TABLE public.class_chapters ENABLE ROW LEVEL SECURITY;
CREATE POLICY class_chapters_select ON public.class_chapters FOR SELECT TO authenticated
  USING(ulex_chapter_private.can_access_chapter_class(class_id));
REVOKE ALL ON public.class_chapters FROM PUBLIC,anon,authenticated;
GRANT SELECT ON public.class_chapters TO authenticated;
GRANT SELECT ON public.class_chapters TO service_role;
ALTER TABLE public.chapters ENABLE ROW LEVEL SECURITY;
DROP POLICY chapters_select_authenticated ON public.chapters;
CREATE POLICY chapters_select_class ON public.chapters FOR SELECT TO authenticated
  USING(EXISTS (SELECT 1 FROM public.class_chapters cc WHERE cc.chapter_id=chapters.id));
-- AND guard remains effective even if a deployed permissive policy also exists.
CREATE POLICY chapters_class_scope_guard ON public.chapters AS RESTRICTIVE
  FOR SELECT TO authenticated
  USING(EXISTS (SELECT 1 FROM public.class_chapters cc WHERE cc.chapter_id=chapters.id));
-- ALL also removes TRUNCATE/REFERENCES/TRIGGER/MAINTAIN where supported.
REVOKE ALL ON public.chapters FROM PUBLIC,anon,authenticated;
-- Table-level REVOKE does not remove pre-existing column grants.
DO $column_acl$
DECLARE col record;
BEGIN
  FOR col IN SELECT c.relname,a.attname FROM pg_catalog.pg_attribute a
    JOIN pg_catalog.pg_class c ON c.oid=a.attrelid
    JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='public' AND c.relname IN ('chapters','class_chapters')
      AND a.attnum>0 AND NOT a.attisdropped
  LOOP
    EXECUTE pg_catalog.format(
      'REVOKE ALL PRIVILEGES (%I) ON TABLE public.%I FROM PUBLIC, anon, authenticated',
      col.attname,col.relname);
  END LOOP;
END;
$column_acl$;
GRANT SELECT ON public.chapters TO authenticated;

CREATE FUNCTION public.list_class_chapters(p_class_id uuid DEFAULT NULL)
RETURNS TABLE(id uuid,class_id uuid,number text,title text,description text,
              sort_order integer,material_count bigint)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path='' AS $$
  SELECT c.id,cc.class_id,c.number,c.title,c.description,cc.sort_order,
    (SELECT count(*) FROM public.materials m
     WHERE m.class_id=cc.class_id AND m.chapter_id=c.id AND m.deletion_state='active')
  FROM public.class_chapters cc JOIN public.chapters c ON c.id=cc.chapter_id
  WHERE p_class_id IS NULL OR cc.class_id=p_class_id
  ORDER BY cc.sort_order,cc.class_id,c.id;
$$;
REVOKE ALL ON FUNCTION public.list_class_chapters(uuid) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION public.list_class_chapters(uuid) TO authenticated;

CREATE FUNCTION public.create_class_chapter(p_class_id uuid,p_title text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE next_order integer; new_id uuid;
BEGIN
  -- Hold role/status stable until commit; Class lock below holds assignment stable.
  PERFORM 1 FROM public.profiles p WHERE p.id=auth.uid()
    AND p.role='teacher' AND p.status='Active' FOR SHARE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active assigned Teacher required' USING ERRCODE='42501';
  END IF;
  IF p_title IS NULL OR length(btrim(p_title)) NOT BETWEEN 1 AND 200 THEN
    RAISE EXCEPTION 'Chapter title must contain 1-200 characters' USING ERRCODE='22023';
  END IF;
  -- Serialize all creates for this Class and prevent assignment changes mid-create.
  PERFORM 1 FROM public.classes c WHERE c.id=p_class_id AND c.teacher_id=auth.uid() FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Active assigned Teacher required' USING ERRCODE='42501';
  END IF;
  SELECT greatest(coalesce(max(cc.sort_order),0),0)+1 INTO next_order
    FROM public.class_chapters cc WHERE cc.class_id=p_class_id;
  INSERT INTO public.chapters(number,title,sort_order)
    VALUES(next_order::text,btrim(p_title),next_order) RETURNING id INTO new_id;
  INSERT INTO public.class_chapters(class_id,chapter_id,sort_order)
    VALUES(p_class_id,new_id,next_order);
  RETURN new_id;
END;
$$;
REVOKE ALL ON FUNCTION public.create_class_chapter(uuid,text) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION public.create_class_chapter(uuid,text) TO authenticated;
-- Fail closed on inherited ACLs/owner/bypass privileges rather than revoking
-- unrelated role memberships or grants used elsewhere in ULex.
DO $effective_acl$
DECLARE role_name text; table_name text; privilege_name text; function_oid oid;
        denied text[] := ARRAY['INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER'];
BEGIN
  IF pg_catalog.current_setting('server_version_num')::integer >= 170000 THEN
    denied := denied || ARRAY['MAINTAIN'];
  END IF;
  FOREACH role_name IN ARRAY ARRAY['anon','authenticated'] LOOP
    IF EXISTS(SELECT 1 FROM pg_catalog.pg_roles WHERE rolname=role_name
              AND (rolsuper OR rolbypassrls)) THEN
      RAISE EXCEPTION 'Browser database role bypasses RLS' USING ERRCODE='42501';
    END IF;
    IF EXISTS(SELECT 1 FROM pg_catalog.pg_class c
      JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
      WHERE n.nspname='public' AND c.relname IN ('chapters','class_chapters')
        AND pg_catalog.pg_has_role(role_name,c.relowner,'MEMBER')) THEN
      RAISE EXCEPTION 'Browser can assume chapter table owner role' USING ERRCODE='42501';
    END IF;
    FOREACH table_name IN ARRAY ARRAY['public.chapters','public.class_chapters'] LOOP
      FOREACH privilege_name IN ARRAY denied LOOP
        IF pg_catalog.has_table_privilege(role_name,table_name,privilege_name) THEN
          RAISE EXCEPTION 'Inherited browser table privilege remains: % % %',
            role_name,table_name,privilege_name USING ERRCODE='42501';
        END IF;
      END LOOP;
      FOREACH privilege_name IN ARRAY ARRAY['INSERT','UPDATE','REFERENCES'] LOOP
        IF pg_catalog.has_any_column_privilege(role_name,table_name,privilege_name) THEN
          RAISE EXCEPTION 'Inherited browser column privilege remains' USING ERRCODE='42501';
        END IF;
      END LOOP;
      IF pg_catalog.has_any_column_privilege(role_name,table_name,'SELECT WITH GRANT OPTION') THEN
        RAISE EXCEPTION 'Browser chapter SELECT grant option remains' USING ERRCODE='42501';
      END IF;
      IF role_name='anon' AND pg_catalog.has_any_column_privilege(role_name,table_name,'SELECT') THEN
        RAISE EXCEPTION 'Anonymous chapter read privilege remains' USING ERRCODE='42501';
      END IF;
    END LOOP;
    IF pg_catalog.has_schema_privilege(role_name,'ulex_chapter_private','CREATE') THEN
      RAISE EXCEPTION 'Browser can create private schema objects' USING ERRCODE='42501';
    END IF;
  END LOOP;
  FOR function_oid IN SELECT p.oid FROM pg_catalog.pg_proc p
    JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
    WHERE (n.nspname='public' AND p.proname IN ('list_class_chapters','create_class_chapter'))
      OR (n.nspname='ulex_chapter_private' AND p.proname='can_access_chapter_class')
  LOOP
    IF pg_catalog.has_function_privilege('anon',function_oid,'EXECUTE') THEN
      RAISE EXCEPTION 'Anonymous RPC execution privilege remains' USING ERRCODE='42501';
    END IF;
  END LOOP;
END;
$effective_acl$;
COMMIT;
