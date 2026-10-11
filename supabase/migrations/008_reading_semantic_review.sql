-- Additive protected Reading review metadata. Apply manually after 001-007.
-- No historical rewrite; no browser policy or safe generation response changes.
BEGIN;
ALTER TABLE public.exercise_questions ADD COLUMN IF NOT EXISTS review_metadata jsonb;

CREATE OR REPLACE FUNCTION public.valid_semantic_review(m jsonb, passage text, answer_key integer)
RETURNS boolean LANGUAGE plpgsql IMMUTABLE SET search_path = '' AS $$
DECLARE o jsonb; kind text; status text; seen integer[] := '{}'; idx integer; supported integer := 0; e jsonb; lo integer; hi integer; t text;
BEGIN
    IF m IS NULL OR jsonb_typeof(m) IS DISTINCT FROM 'object' OR passage IS NULL OR answer_key IS NULL THEN RETURN false; END IF;
    IF (SELECT count(*) FROM jsonb_object_keys(m))<>5 OR NOT m ?& ARRAY['version','question_type','correct_explanation','options','evidence'] THEN RETURN false; END IF;
    IF m->'version' IS DISTINCT FROM '1'::jsonb OR answer_key NOT BETWEEN 0 AND 3 THEN RETURN false; END IF;
    kind := m->>'question_type';
    IF kind IS NULL OR kind NOT IN ('detail','main_idea','vocabulary','cause_effect','inference','sequence','purpose','interpretation','implication') THEN RETURN false; END IF;
    IF jsonb_typeof(m->'correct_explanation') IS DISTINCT FROM 'string' OR length(btrim(m->>'correct_explanation')) NOT BETWEEN 25 AND 240 THEN RETURN false; END IF;
    IF jsonb_typeof(m->'options') IS DISTINCT FROM 'array' THEN RETURN false; END IF;
    IF jsonb_array_length(m->'options')<>4 THEN RETURN false; END IF;
    IF (SELECT count(DISTINCT lower(btrim(value->>'explanation'))) FROM jsonb_array_elements(m->'options'))<>4 THEN RETURN false; END IF;
    FOR o IN SELECT value FROM jsonb_array_elements(m->'options') LOOP
        IF jsonb_typeof(o) IS DISTINCT FROM 'object' THEN RETURN false; END IF;
        IF (SELECT count(*) FROM jsonb_object_keys(o))<>3 OR NOT o ?& ARRAY['option_index','assessment','explanation'] THEN RETURN false; END IF;
        IF jsonb_typeof(o->'option_index') IS DISTINCT FROM 'number' OR (o->>'option_index') !~ '^[0-3]$' THEN RETURN false; END IF;
        idx := (o->>'option_index')::integer;
        IF idx=ANY(seen) THEN RETURN false; END IF;
        seen := array_append(seen,idx); status := o->>'assessment';
        IF status IS NULL OR status NOT IN ('SUPPORTED','CONTRADICTED','NOT_SUPPORTED','PARTIAL_OR_TOO_NARROW','TOO_BROAD','WRONG_CONTEXTUAL_SENSE','WRONG_CAUSAL_DIRECTION','UNSUPPORTED_INFERENCE') THEN RETURN false; END IF;
        IF (status='PARTIAL_OR_TOO_NARROW' AND kind<>'main_idea') OR (status='WRONG_CONTEXTUAL_SENSE' AND kind<>'vocabulary')
            OR (status='WRONG_CAUSAL_DIRECTION' AND kind<>'cause_effect') OR (status='UNSUPPORTED_INFERENCE' AND kind NOT IN ('inference','implication')) THEN RETURN false; END IF;
        IF jsonb_typeof(o->'explanation') IS DISTINCT FROM 'string' OR length(btrim(o->>'explanation')) NOT BETWEEN 25 AND 180 THEN RETURN false; END IF;
        IF (idx=answer_key) IS DISTINCT FROM (status='SUPPORTED') THEN RETURN false; END IF;
        IF status='SUPPORTED' THEN supported:=supported+1; END IF;
    END LOOP;
    IF supported<>1 THEN RETURN false; END IF;
    FOR t IN SELECT m->>'correct_explanation' UNION ALL SELECT value->>'explanation' FROM jsonb_array_elements(m->'options') LOOP
        IF t ~* 'correct_index|evidence[_ -]?ids?|reason[_ -]?code|stored (correct )?answer|provider|verifier|scratchpad|chain.of.thought|hidden reasoning|reasoning steps|internal (analysis|deliberation|reasoning)|step [0-9]+|let me think|my reasoning|\m[RSPE][0-9]+\M|https?://|jwt|token|[A-Z]+_[A-Z_]+'
           OR t ~* 'compare (your answer|the answer|.*options?|.*passage)|look for clues|read the passage again|identify what the question asks|^the correct (answer|choice) is|^you (correctly )?(chose|selected)|because .*\mis correct\M|\mis correct\.?$|\m(placeholder|todo|n/?a)\M' THEN RETURN false; END IF;
    END LOOP;
    t:=m->>'correct_explanation';
    IF kind IN ('inference','implication') AND (t !~* 'suggest|infer|clue|\mmay\M|likely' OR t ~* 'passage (directly )?(states|says)') THEN RETURN false; END IF;
    IF kind='main_idea' AND t !~* 'overall|whole|main|together|several|throughout|central' THEN RETURN false; END IF;
    IF kind='vocabulary' AND t !~* 'context|sentence|phrase|used|means|refers|meaning' THEN RETURN false; END IF;
    IF kind='cause_effect' AND t !~* 'because|leads?|results?|therefore|if |when |caus|so |condition' THEN RETURN false; END IF;
    IF EXISTS (SELECT 1 FROM jsonb_array_elements(m->'options') a WHERE a->>'assessment'='PARTIAL_OR_TOO_NARROW'
       AND ((a->>'explanation') ~* 'not mentioned|never mention|not discussed' OR (a->>'explanation') !~* 'part|detail|narrow|whole|overall')) THEN RETURN false; END IF;
    e:=m->'evidence';
    IF jsonb_typeof(e) IS DISTINCT FROM 'object' THEN RETURN false; END IF;
    IF (SELECT count(*) FROM jsonb_object_keys(e))<>4 OR NOT e ?& ARRAY['start','end','passage_sha256','scope'] THEN RETURN false; END IF;
    IF jsonb_typeof(e->'start') IS DISTINCT FROM 'number' OR jsonb_typeof(e->'end') IS DISTINCT FROM 'number'
       OR (e->>'start') !~ '^[0-9]{1,6}$' OR (e->>'end') !~ '^[0-9]{1,6}$' THEN RETURN false; END IF;
    lo:=(e->>'start')::integer; hi:=(e->>'end')::integer;
    IF lo<0 OR hi<=lo OR hi>length(passage) OR hi-lo>(CASE WHEN kind IN ('main_idea','interpretation','implication','purpose') THEN 3000 ELSE 1600 END) THEN RETURN false; END IF;
    IF e->>'scope' IS DISTINCT FROM (CASE WHEN kind IN ('main_idea','interpretation','implication','purpose') THEN 'passage' ELSE 'local' END) THEN RETURN false; END IF;
    IF e->>'passage_sha256' IS DISTINCT FROM encode(sha256(convert_to(passage,'UTF8')),'hex') THEN RETURN false; END IF;
    RETURN true;
END $$;

ALTER TABLE public.exercise_questions DROP CONSTRAINT IF EXISTS exercise_questions_semantic_review_valid;
ALTER TABLE public.exercise_questions ADD CONSTRAINT exercise_questions_semantic_review_valid
 CHECK (review_metadata IS NULL OR (skill='reading' AND public.valid_semantic_review(review_metadata,reading_passage,correct_index)));
REVOKE ALL ON FUNCTION public.valid_semantic_review(jsonb,text,integer) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.valid_semantic_review(jsonb,text,integer) TO service_role;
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
        IF p_skill='reading' AND NOT public.valid_semantic_review(q->'review_metadata',p_passage,(q->>'correct_index')::integer) THEN
            RAISE EXCEPTION 'Invalid semantic review metadata' USING ERRCODE='22023';
        END IF;
        INSERT INTO public.exercise_questions(session_id,skill,question_index,question_text,options,correct_index,reading_passage,review_metadata)
            VALUES(sid,p_skill,i,q->>'question',CASE WHEN n=5 THEN q->'options' ELSE NULL END,
                   CASE WHEN n=5 THEN (q->>'correct_index')::integer ELSE NULL END,CASE WHEN n=5 THEN p_passage ELSE NULL END,CASE WHEN p_skill='reading' THEN q->'review_metadata' ELSE NULL END);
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

REVOKE ALL ON FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) TO service_role;
COMMIT;
