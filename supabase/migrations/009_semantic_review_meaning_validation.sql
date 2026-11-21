-- Apply manually after 008. Meaning belongs to the existing semantic verifier.
-- Update only the validator; no historical writes, policy changes or new grants.
BEGIN;
CREATE OR REPLACE FUNCTION public.valid_semantic_review(m jsonb, passage text, answer_key integer)
RETURNS boolean LANGUAGE plpgsql IMMUTABLE SET search_path = '' AS $$
DECLARE o jsonb; kind text; status text; seen integer[] := '{}'; idx integer; supported integer := 0; e jsonb; lo integer; hi integer; t text;
BEGIN
    IF m IS NULL OR jsonb_typeof(m) IS DISTINCT FROM 'object' OR passage IS NULL OR answer_key IS NULL THEN RETURN false; END IF;
    IF (SELECT count(*) FROM jsonb_object_keys(m))<>5 OR NOT m ?& ARRAY['version','question_type','correct_explanation','options','evidence'] THEN RETURN false; END IF;
    IF m->'version' IS DISTINCT FROM '1'::jsonb OR answer_key NOT BETWEEN 0 AND 3 THEN RETURN false; END IF;
    kind := m->>'question_type';
    IF kind IS NULL OR kind NOT IN ('detail','main_idea','vocabulary','cause_effect','inference','sequence','purpose','interpretation','implication') THEN RETURN false; END IF;
    IF jsonb_typeof(m->'correct_explanation') IS DISTINCT FROM 'string' OR (length(btrim(m->>'correct_explanation'))<25 OR length(m->>'correct_explanation')>240) THEN RETURN false; END IF;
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
        IF jsonb_typeof(o->'explanation') IS DISTINCT FROM 'string' OR (length(btrim(o->>'explanation'))<25 OR length(o->>'explanation')>180) THEN RETURN false; END IF;
        IF (idx=answer_key) IS DISTINCT FROM (status='SUPPORTED') THEN RETURN false; END IF;
        IF status='SUPPORTED' THEN supported:=supported+1; END IF;
    END LOOP;
    IF supported<>1 THEN RETURN false; END IF;
    FOR t IN SELECT m->>'correct_explanation' UNION ALL SELECT value->>'explanation' FROM jsonb_array_elements(m->'options') LOOP
        IF t ~* 'correct_index|evidence[_ -]?ids?|reason[_ -]?code|stored (correct )?answer|provider|verifier|scratchpad|chain.of.thought|hidden reasoning|reasoning steps|internal (analysis|deliberation|reasoning)|step [0-9]+|let me think|my reasoning|\m[RSPE][0-9]+\M|https?://|jwt|token|[A-Z]+_[A-Z_]+'
           OR t ~* 'compare (your answer|the answer|.*options?|.*passage)|look for clues|read the passage again|identify what the question asks|^the correct (answer|choice) is|^you (correctly )?(chose|selected)|because .*\mis correct\M|\mis correct\.?$|\m(placeholder|todo|n/?a)\M' THEN RETURN false; END IF;
    END LOOP;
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

REVOKE ALL ON FUNCTION public.valid_semantic_review(jsonb,text,integer) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.valid_semantic_review(jsonb,text,integer) TO service_role;
COMMIT;
