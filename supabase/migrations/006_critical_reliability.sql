-- Backend-only, atomic generation. Apply manually after 001-005; no live execution by Codex.
BEGIN;

CREATE TABLE IF NOT EXISTS public.practice_generation_actions (
    action_id uuid PRIMARY KEY,
    owner_id uuid NOT NULL REFERENCES public.profiles(id),
    material_id uuid NOT NULL REFERENCES public.materials(id),
    skill text NOT NULL CHECK (skill IN ('reading','listening','writing','speaking')),
    cefr_level text NOT NULL REFERENCES public.cefr_levels(code),
    session_id uuid NOT NULL UNIQUE REFERENCES public.practice_sessions(id),
    safe_response jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.practice_generation_actions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.practice_generation_actions FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT ON public.practice_generation_actions TO service_role;

-- Caller identity is supplied exclusively by the JWT-verifying backend. Browsers
-- cannot execute any of these functions, including with another user's action ID.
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
END $$;

CREATE OR REPLACE FUNCTION public.recover_generated_practice(p_action uuid, p_owner uuid, p_material uuid, p_skill text, p_level text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE a public.practice_generation_actions%ROWTYPE;
BEGIN
    PERFORM public.assert_generation_access(p_owner,p_material,p_skill,p_level);
    IF p_action IS NULL THEN RAISE EXCEPTION 'Action required' USING ERRCODE='22023'; END IF;
    SELECT * INTO a FROM public.practice_generation_actions WHERE action_id=p_action;
    IF a.action_id IS NULL THEN RETURN NULL; END IF;
    IF a.owner_id <> p_owner THEN RAISE EXCEPTION 'Action unavailable' USING ERRCODE='42501'; END IF;
    IF a.material_id <> p_material OR a.skill <> p_skill OR a.cefr_level <> p_level THEN
        RAISE EXCEPTION 'Action context changed' USING ERRCODE='23514';
    END IF;
    RETURN a.safe_response;
END $$;

CREATE OR REPLACE FUNCTION public.persist_generated_practice(
    p_action uuid, p_owner uuid, p_material uuid, p_skill text, p_level text,
    p_instruction text, p_questions jsonb, p_passage text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE existing jsonb; sid uuid; q jsonb; i integer; n integer; response jsonb; safe_questions jsonb := '[]'::jsonb;
BEGIN
    IF p_action IS NULL THEN RAISE EXCEPTION 'Action required' USING ERRCODE='22023'; END IF;
    -- Serialize one opaque action across concurrent commits. Hash collisions only
    -- serialize unrelated actions; the UUID primary key remains authoritative.
    PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_action::text,0));
    existing := public.recover_generated_practice(p_action,p_owner,p_material,p_skill,p_level);
    IF existing IS NOT NULL THEN RETURN existing; END IF;
    n := CASE WHEN p_skill IN ('reading','listening') THEN 5 ELSE 1 END;
    IF jsonb_typeof(p_questions) IS DISTINCT FROM 'array' OR jsonb_array_length(p_questions) <> n
       OR p_instruction IS NULL OR length(btrim(p_instruction))=0 THEN
        RAISE EXCEPTION 'Invalid generated practice' USING ERRCODE='22023';
    END IF;
    IF n=5 AND (p_passage IS NULL OR length(btrim(p_passage))=0) THEN
        RAISE EXCEPTION 'Passage required' USING ERRCODE='22023';
    END IF;
    INSERT INTO public.practice_sessions(student_id,material_id,skill,cefr_level_at_session,question_count)
        VALUES(p_owner,p_material,p_skill,p_level,CASE WHEN n=5 THEN 5 ELSE NULL END) RETURNING id INTO sid;
    FOR i IN 0..n-1 LOOP
        q := p_questions->i;
        IF jsonb_typeof(q->'question') IS DISTINCT FROM 'string' OR length(btrim(q->>'question'))=0 THEN
            RAISE EXCEPTION 'Invalid question' USING ERRCODE='22023';
        END IF;
        IF n=5 THEN
            IF jsonb_typeof(q->'options') IS DISTINCT FROM 'array' OR jsonb_array_length(q->'options')<>4
               OR jsonb_typeof(q->'correct_index') IS DISTINCT FROM 'number' OR (q->>'correct_index') !~ '^[0-3]$' THEN
                RAISE EXCEPTION 'Invalid objective question' USING ERRCODE='22023';
            END IF;
            IF EXISTS (SELECT 1 FROM jsonb_array_elements(q->'options') o WHERE jsonb_typeof(o) <> 'string' OR length(btrim(o#>>'{}'))=0)
               OR (SELECT count(DISTINCT lower(btrim(o#>>'{}'))) FROM jsonb_array_elements(q->'options') o)<>4
               OR EXISTS (SELECT 1 FROM public.exercise_questions WHERE session_id=sid AND lower(btrim(question_text))=lower(btrim(q->>'question'))) THEN
                RAISE EXCEPTION 'Duplicate or invalid objective content' USING ERRCODE='22023';
            END IF;
        END IF;
        INSERT INTO public.exercise_questions(session_id,skill,question_index,question_text,options,correct_index,reading_passage)
            VALUES(sid,p_skill,i,q->>'question',CASE WHEN n=5 THEN q->'options' ELSE NULL END,
                   CASE WHEN n=5 THEN (q->>'correct_index')::integer ELSE NULL END,CASE WHEN n=5 THEN p_passage ELSE NULL END);
        IF n=5 THEN safe_questions := safe_questions || jsonb_build_array(jsonb_build_object('question_index',i,'question',q->>'question','options',q->'options')); END IF;
    END LOOP;
    response := jsonb_build_object('success',true,'session_id',sid,'material_id',p_material,'level',p_level,'skill',p_skill,
        'instruction',CASE WHEN p_skill='listening' THEN 'Listen to the audio and answer all five questions.' ELSE p_instruction END,
        'question',CASE WHEN n=1 THEN p_questions->0->>'question' ELSE '' END,'options',NULL,
        'passage',CASE WHEN p_skill='reading' THEN p_passage ELSE NULL END,'script',NULL,'questions',safe_questions);
    INSERT INTO public.practice_generation_actions(action_id,owner_id,material_id,skill,cefr_level,session_id,safe_response)
        VALUES(p_action,p_owner,p_material,p_skill,p_level,sid,response);
    RETURN response;
END $$;

REVOKE ALL ON FUNCTION public.assert_generation_access(uuid,uuid,text,text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.recover_generated_practice(uuid,uuid,uuid,text,text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.assert_generation_access(uuid,uuid,text,text) TO service_role;
GRANT EXECUTE ON FUNCTION public.recover_generated_practice(uuid,uuid,uuid,text,text) TO service_role;
GRANT EXECUTE ON FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) TO service_role;
COMMIT;
