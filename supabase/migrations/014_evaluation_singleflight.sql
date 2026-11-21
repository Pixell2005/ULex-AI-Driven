-- LOCAL DRAFT. Review deployment and drain all old Evaluation workers first.
-- The opt-in is for an explicitly reviewed migration session, never app startup.
BEGIN;

DO $$
BEGIN
  IF pg_catalog.current_setting('ulex.evaluation_singleflight_apply', true) IS DISTINCT FROM 'reviewed'
     OR pg_catalog.to_regnamespace('ulex_evaluation_private') IS NOT NULL
     OR pg_catalog.to_regprocedure('public.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint)') IS NULL
     OR pg_catalog.to_regprocedure('pg_catalog.sha256(bytea)') IS NULL
     OR pg_catalog.to_regprocedure('pg_catalog.gen_random_uuid()') IS NULL
     OR EXISTS (
       SELECT 1 FROM (VALUES
         ('practice_sessions','id','uuid'), ('practice_sessions','student_id','uuid'),
         ('practice_sessions','material_id','uuid'), ('practice_sessions','skill','text'),
         ('practice_sessions','cefr_level_at_session','text'), ('practice_sessions','score','integer'),
         ('practice_sessions','feedback','text'), ('practice_sessions','strengths','jsonb'),
         ('practice_sessions','improvements','jsonb'), ('practice_sessions','score_breakdown','jsonb'),
         ('practice_sessions','answers','jsonb'), ('practice_sessions','writing_text','text'),
         ('practice_sessions','duration_seconds','integer'), ('profiles','id','uuid'),
         ('profiles','role','text'), ('profiles','status','text'),
         ('exercise_questions','session_id','uuid'), ('exercise_questions','question_index','integer'),
         ('exercise_questions','question_text','text')
       ) AS expected(table_name, column_name, type_name)
       WHERE NOT EXISTS (
         SELECT 1 FROM pg_catalog.pg_attribute a
         WHERE a.attrelid=pg_catalog.to_regclass('public.' || expected.table_name)
           AND a.attname=expected.column_name AND NOT a.attisdropped
           AND a.atttypid=pg_catalog.to_regtype(expected.type_name)
       )
     ) THEN
    RAISE EXCEPTION 'Evaluation singleflight prerequisites or explicit review missing';
  END IF;

  -- A browser write to a score or task would bypass the authoritative claim
  -- and binding checks. Require the source tables to retain their read-only
  -- browser boundary, including inherited and column-level privileges.
  IF EXISTS (
    SELECT 1 FROM pg_catalog.pg_class AS c
    WHERE c.oid IN ('public.practice_sessions'::regclass, 'public.exercise_questions'::regclass)
      AND (NOT c.relrowsecurity OR EXISTS (
        SELECT 1 FROM (VALUES ('anon'), ('authenticated')) AS r(role_name)
        WHERE pg_catalog.has_table_privilege(r.role_name, c.oid, 'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')
           OR pg_catalog.has_any_column_privilege(r.role_name, c.oid, 'INSERT,UPDATE')
      ))
  ) THEN
    RAISE EXCEPTION 'Evaluation source tables require RLS and no browser writes';
  END IF;
END $$;

CREATE SCHEMA ulex_evaluation_private;
REVOKE ALL ON SCHEMA ulex_evaluation_private FROM PUBLIC, anon, authenticated, service_role;

CREATE TABLE ulex_evaluation_private.claims (
  session_id uuid PRIMARY KEY REFERENCES public.practice_sessions(id) ON DELETE CASCADE,
  owner_id uuid NOT NULL,
  -- Contains only validated identity metadata and SHA-256 digests.
  binding jsonb NOT NULL,
  token uuid NOT NULL,
  fence bigint NOT NULL CHECK (fence > 0),
  state text NOT NULL CHECK (state IN ('running','uncertain','retryable','completed')),
  reserved boolean NOT NULL DEFAULT false,
  lease_until timestamptz NOT NULL,
  retry_ticket uuid,
  CHECK ((state = 'retryable') = (retry_ticket IS NOT NULL))
);
ALTER TABLE ulex_evaluation_private.claims ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON ulex_evaluation_private.claims FROM PUBLIC, anon, authenticated, service_role;

CREATE FUNCTION ulex_evaluation_private.digest(p_text text)
RETURNS text LANGUAGE sql IMMUTABLE STRICT SET search_path='' AS $$
  SELECT pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(p_text, 'UTF8')), 'hex')
$$;

CREATE FUNCTION ulex_evaluation_private.active_student(p_owner uuid)
RETURNS boolean LANGUAGE plpgsql SET search_path='' AS $$
BEGIN
  PERFORM 1 FROM public.profiles WHERE id=p_owner AND role='student' AND status='Active' FOR SHARE;
  RETURN FOUND;
END $$;

CREATE FUNCTION ulex_evaluation_private.valid_binding(s public.practice_sessions, b jsonb)
RETURNS boolean LANGUAGE sql STABLE SET search_path='' AS $$
  SELECT COALESCE(
    pg_catalog.jsonb_typeof(b)='object' AND b ?& ARRAY['skill','material','level','input_hash','saved_hash','task_hash','receipt']
    AND b - ARRAY['skill','material','level','input_hash','saved_hash','task_hash','receipt'] = '{}'::jsonb
    AND b->>'skill'=s.skill AND b->>'material'=s.material_id::text
    AND b->>'level' IS NOT DISTINCT FROM s.cefr_level_at_session
    AND b->>'input_hash' ~ '^[0-9a-f]{64}$' AND b->>'saved_hash' ~ '^[0-9a-f]{64}$'
    AND EXISTS (SELECT 1 FROM public.exercise_questions q WHERE q.session_id=s.id AND q.question_index=0
      AND ulex_evaluation_private.digest(q.question_text)=b->>'task_hash')
    AND (CASE s.skill WHEN 'writing' THEN b->'receipt'='null'::jsonb
          WHEN 'speaking' THEN
            (s.answers->'_ulex_speaking_lifecycle_v1' IS NULL OR s.answers->'_ulex_speaking_lifecycle_v1'='null'::jsonb)
            AND b->>'receipt' ~ '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$'
            AND s.answers->'_ulex_speaking_stt_v1'->>'receipt'=b->>'receipt'
            AND s.answers->'_ulex_speaking_stt_v1'->>'text_sha256'=b->>'input_hash'
            AND b->>'input_hash'=b->>'saved_hash'
            AND ulex_evaluation_private.digest(s.writing_text)=b->>'saved_hash'
          ELSE false END), false)
$$;

CREATE FUNCTION public.claim_practice_evaluation(
  p_session uuid, p_owner uuid, p_binding jsonb, p_token uuid, p_retry uuid
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE s public.practice_sessions%ROWTYPE; c ulex_evaluation_private.claims%ROWTYPE;
BEGIN
  -- All writers take the session row before touching its claim.
  SELECT * INTO s FROM public.practice_sessions WHERE id=p_session FOR UPDATE;
  IF NOT FOUND OR s.student_id IS DISTINCT FROM p_owner OR NOT ulex_evaluation_private.active_student(p_owner) THEN
    RETURN '{"status":"DENIED"}'::jsonb;
  END IF;
  IF s.skill NOT IN ('writing','speaking') THEN RETURN '{"status":"STALE"}'::jsonb; END IF;
  IF s.score IS NOT NULL THEN RETURN '{"status":"COMPLETED"}'::jsonb; END IF;
  IF p_token IS NULL OR NOT ulex_evaluation_private.valid_binding(s,p_binding) THEN
    RETURN '{"status":"STALE"}'::jsonb;
  END IF;
  SELECT * INTO c FROM ulex_evaluation_private.claims WHERE session_id=p_session FOR UPDATE;
  IF NOT FOUND THEN
    IF p_retry IS NOT NULL THEN RETURN '{"status":"STALE"}'::jsonb; END IF;
    INSERT INTO ulex_evaluation_private.claims(session_id,owner_id,binding,token,fence,state,lease_until)
    VALUES(p_session,p_owner,p_binding,p_token,1,'running',pg_catalog.clock_timestamp()+interval '120 seconds')
    RETURNING * INTO c;
  ELSE
    IF c.state='running' AND c.lease_until>pg_catalog.clock_timestamp() THEN
      RETURN '{"status":"BUSY"}'::jsonb;
    END IF;
    IF c.state='running' AND c.reserved THEN
      UPDATE ulex_evaluation_private.claims SET state='uncertain' WHERE session_id=p_session;
      RETURN '{"status":"UNCERTAIN"}'::jsonb;
    END IF;
    IF c.state IN ('uncertain','completed') OR (c.state='retryable' AND c.owner_id<>p_owner) THEN
      RETURN '{"status":"UNCERTAIN"}'::jsonb;
    END IF;
    IF c.state='retryable' AND (p_retry IS NULL OR p_retry IS DISTINCT FROM c.retry_ticket) THEN
      RETURN '{"status":"RETRY_REQUIRED"}'::jsonb;
    END IF;
    IF c.state='running' AND p_retry IS NOT NULL THEN RETURN '{"status":"STALE"}'::jsonb; END IF;
    UPDATE ulex_evaluation_private.claims
      SET owner_id=p_owner,binding=p_binding,token=p_token,fence=fence+1,state='running',
          reserved=false,retry_ticket=NULL,lease_until=pg_catalog.clock_timestamp()+interval '120 seconds'
      WHERE session_id=p_session RETURNING * INTO c;
  END IF;
  RETURN pg_catalog.jsonb_build_object('status','ACQUIRED','fence',c.fence);
END $$;

CREATE FUNCTION public.touch_practice_evaluation(
  p_session uuid, p_owner uuid, p_binding jsonb, p_token uuid, p_fence bigint, p_dispatch boolean
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE s public.practice_sessions%ROWTYPE;
BEGIN
  SELECT * INTO s FROM public.practice_sessions WHERE id=p_session FOR UPDATE;
  IF NOT FOUND OR s.student_id IS DISTINCT FROM p_owner OR NOT ulex_evaluation_private.active_student(p_owner) THEN
    RETURN '{"status":"DENIED"}'::jsonb;
  END IF;
  IF s.score IS NOT NULL OR p_dispatch IS NULL OR NOT ulex_evaluation_private.valid_binding(s,p_binding) THEN
    RETURN '{"status":"STALE"}'::jsonb;
  END IF;
  UPDATE ulex_evaluation_private.claims SET reserved=reserved OR p_dispatch,
    lease_until=pg_catalog.clock_timestamp()+interval '120 seconds'
  WHERE session_id=p_session AND owner_id=p_owner AND binding=p_binding AND token=p_token AND fence=p_fence
    AND state='running' AND lease_until>pg_catalog.clock_timestamp();
  IF NOT FOUND THEN RETURN '{"status":"LOST"}'::jsonb; END IF;
  RETURN '{"status":"TOUCHED"}'::jsonb;
END $$;

CREATE FUNCTION public.complete_claimed_evaluation(
  p_session uuid, p_owner uuid, p_binding jsonb, p_token uuid, p_fence bigint, p_payload jsonb
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE s public.practice_sessions%ROWTYPE; c ulex_evaluation_private.claims%ROWTYPE;
BEGIN
  SELECT * INTO s FROM public.practice_sessions WHERE id=p_session FOR UPDATE;
  IF NOT FOUND OR s.student_id IS DISTINCT FROM p_owner OR NOT ulex_evaluation_private.active_student(p_owner) THEN
    RETURN '{"status":"DENIED"}'::jsonb;
  END IF;
  IF s.score IS NOT NULL THEN RETURN '{"status":"COMPLETED"}'::jsonb; END IF;
  IF NOT ulex_evaluation_private.valid_binding(s,p_binding) THEN RETURN '{"status":"STALE"}'::jsonb; END IF;
  SELECT * INTO c FROM ulex_evaluation_private.claims WHERE session_id=p_session FOR UPDATE;
  IF NOT FOUND OR c.owner_id<>p_owner OR c.binding IS DISTINCT FROM p_binding OR c.token IS DISTINCT FROM p_token
     OR c.fence IS DISTINCT FROM p_fence OR c.state<>'running' OR NOT c.reserved
     OR c.lease_until<=pg_catalog.clock_timestamp() THEN RETURN '{"status":"LOST"}'::jsonb; END IF;
  IF NOT COALESCE(pg_catalog.jsonb_typeof(p_payload)='object'
      AND p_payload ?& ARRAY['score','feedback','strengths','improvements','score_breakdown','writing_text']
      AND p_payload - ARRAY['score','feedback','strengths','improvements','score_breakdown','writing_text','answers','duration_seconds']='{}'::jsonb
      AND pg_catalog.jsonb_typeof(p_payload->'score')='number'
      AND p_payload->>'score' ~ '^(0|[1-9][0-9]?|100)$'
      AND pg_catalog.jsonb_typeof(p_payload->'feedback')='string'
      AND pg_catalog.jsonb_typeof(p_payload->'writing_text')='string'
      AND ulex_evaluation_private.digest(p_payload->>'writing_text')=c.binding->>'saved_hash'
      AND (NOT p_payload ? 'answers' OR pg_catalog.jsonb_typeof(p_payload->'answers')='object')
      AND (s.skill<>'writing' OR (p_payload->'answers'->'_ulex_review_v1'->>'answer_text') IS NULL
        OR ulex_evaluation_private.digest(p_payload->'answers'->'_ulex_review_v1'->>'answer_text')=c.binding->>'input_hash')
      AND (s.skill<>'speaking' OR (p_payload ? 'answers' AND NOT p_payload ? 'duration_seconds'
        AND p_payload->'answers'->'_ulex_speaking_stt_v1'=s.answers->'_ulex_speaking_stt_v1'
        AND (p_payload->'answers'->'_ulex_speaking_lifecycle_v1') IS NOT DISTINCT FROM (s.answers->'_ulex_speaking_lifecycle_v1'))), false) THEN
    RETURN '{"status":"STALE"}'::jsonb;
  END IF;
  UPDATE public.practice_sessions SET score=(p_payload->>'score')::integer,feedback=p_payload->>'feedback',
    strengths=NULLIF(p_payload->'strengths','null'::jsonb),improvements=NULLIF(p_payload->'improvements','null'::jsonb),
    score_breakdown=NULLIF(p_payload->'score_breakdown','null'::jsonb),writing_text=p_payload->>'writing_text',
    answers=CASE WHEN p_payload ? 'answers' THEN p_payload->'answers' ELSE s.answers END,
    duration_seconds=CASE WHEN p_payload ? 'duration_seconds' THEN (p_payload->>'duration_seconds')::integer ELSE s.duration_seconds END
  WHERE id=p_session AND student_id=p_owner AND score IS NULL;
  IF NOT FOUND THEN RETURN '{"status":"LOST"}'::jsonb; END IF;
  UPDATE ulex_evaluation_private.claims SET state='completed' WHERE session_id=p_session;
  RETURN '{"status":"COMPLETED"}'::jsonb;
END $$;

CREATE FUNCTION public.finish_practice_evaluation(
  p_session uuid, p_owner uuid, p_token uuid, p_fence bigint, p_definitive boolean
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE s public.practice_sessions%ROWTYPE; c ulex_evaluation_private.claims%ROWTYPE; safe_retry boolean;
BEGIN
  SELECT * INTO s FROM public.practice_sessions WHERE id=p_session FOR UPDATE;
  IF NOT FOUND THEN RETURN '{"status":"LOST"}'::jsonb; END IF;
  SELECT * INTO c FROM ulex_evaluation_private.claims WHERE session_id=p_session FOR UPDATE;
  IF NOT FOUND OR c.owner_id IS DISTINCT FROM p_owner OR c.token IS DISTINCT FROM p_token
     OR c.fence IS DISTINCT FROM p_fence OR c.state<>'running' THEN RETURN '{"status":"LOST"}'::jsonb; END IF;
  safe_retry := c.reserved AND p_definitive IS TRUE AND c.lease_until>pg_catalog.clock_timestamp()
    AND s.student_id=p_owner AND ulex_evaluation_private.active_student(p_owner)
    AND ulex_evaluation_private.valid_binding(s,c.binding);
  UPDATE ulex_evaluation_private.claims SET lease_until=pg_catalog.clock_timestamp(),
    state=CASE WHEN s.score IS NOT NULL THEN 'completed' WHEN safe_retry THEN 'retryable'
      WHEN c.reserved THEN 'uncertain' ELSE 'running' END,
    retry_ticket=CASE WHEN s.score IS NULL AND safe_retry THEN pg_catalog.gen_random_uuid() ELSE NULL END
  WHERE session_id=p_session;
  RETURN '{"status":"FINISHED"}'::jsonb;
END $$;

CREATE FUNCTION public.read_practice_evaluation_status(p_session uuid, p_owner uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path='' AS $$
DECLARE s public.practice_sessions%ROWTYPE; c ulex_evaluation_private.claims%ROWTYPE;
BEGIN
  SELECT * INTO s FROM public.practice_sessions WHERE id=p_session;
  IF NOT FOUND OR s.student_id IS DISTINCT FROM p_owner OR NOT EXISTS (
    SELECT 1 FROM public.profiles WHERE id=p_owner AND role='student' AND status='Active'
  ) THEN RETURN '{"status":"DENIED"}'::jsonb; END IF;
  IF s.skill NOT IN ('writing','speaking') THEN RETURN '{"status":"STALE"}'::jsonb; END IF;
  IF s.score IS NOT NULL THEN RETURN '{"status":"COMPLETED"}'::jsonb; END IF;
  SELECT * INTO c FROM ulex_evaluation_private.claims WHERE session_id=p_session;
  IF NOT FOUND OR (c.state='running' AND NOT c.reserved AND c.lease_until<=pg_catalog.clock_timestamp()) THEN
    RETURN '{"status":"AVAILABLE"}'::jsonb;
  END IF;
  IF c.state='running' AND c.lease_until>pg_catalog.clock_timestamp() THEN RETURN '{"status":"BUSY"}'::jsonb; END IF;
  IF c.state='retryable' AND c.owner_id=p_owner THEN
    RETURN pg_catalog.jsonb_build_object('status','RETRY_REQUIRED','retry_ticket',c.retry_ticket);
  END IF;
  RETURN '{"status":"UNCERTAIN"}'::jsonb;
END $$;

-- Direct database operator only. Drain and confirm the old worker before use.
CREATE FUNCTION ulex_evaluation_private.reconcile(p_session uuid, p_expected_fence bigint, p_worker_drained boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE s public.practice_sessions%ROWTYPE; c ulex_evaluation_private.claims%ROWTYPE;
BEGIN
  SELECT * INTO s FROM public.practice_sessions WHERE id=p_session FOR UPDATE;
  IF NOT FOUND OR NOT ulex_evaluation_private.active_student(s.student_id) THEN RETURN '{"status":"DENIED"}'::jsonb; END IF;
  IF s.score IS NOT NULL THEN RETURN '{"status":"COMPLETED"}'::jsonb; END IF;
  SELECT * INTO c FROM ulex_evaluation_private.claims WHERE session_id=p_session FOR UPDATE;
  IF NOT FOUND OR p_worker_drained IS DISTINCT FROM true OR c.fence IS DISTINCT FROM p_expected_fence
     OR NOT c.reserved OR c.state NOT IN ('running','uncertain','retryable')
     OR (c.state='retryable' AND c.owner_id=s.student_id)
     OR c.lease_until>pg_catalog.clock_timestamp() THEN RETURN '{"status":"STALE"}'::jsonb; END IF;
  UPDATE ulex_evaluation_private.claims SET state='retryable',owner_id=s.student_id,retry_ticket=pg_catalog.gen_random_uuid()
  WHERE session_id=p_session;
  RETURN '{"status":"RETRY_REQUIRED"}'::jsonb;
END $$;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA ulex_evaluation_private FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.claim_practice_evaluation(uuid,uuid,jsonb,uuid,uuid),
  public.touch_practice_evaluation(uuid,uuid,jsonb,uuid,bigint,boolean),
  public.complete_claimed_evaluation(uuid,uuid,jsonb,uuid,bigint,jsonb),
  public.finish_practice_evaluation(uuid,uuid,uuid,bigint,boolean),
  public.read_practice_evaluation_status(uuid,uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.claim_practice_evaluation(uuid,uuid,jsonb,uuid,uuid),
  public.touch_practice_evaluation(uuid,uuid,jsonb,uuid,bigint,boolean),
  public.complete_claimed_evaluation(uuid,uuid,jsonb,uuid,bigint,jsonb),
  public.finish_practice_evaluation(uuid,uuid,uuid,bigint,boolean),
  public.read_practice_evaluation_status(uuid,uuid) TO service_role;

DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM (VALUES ('anon'),('authenticated'),('service_role')) AS r(role_name)
    WHERE pg_catalog.has_schema_privilege(r.role_name, 'ulex_evaluation_private', 'USAGE,CREATE')
       OR pg_catalog.has_table_privilege(r.role_name, 'ulex_evaluation_private.claims',
          'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
       OR pg_catalog.has_function_privilege(r.role_name, 'ulex_evaluation_private.reconcile(uuid,bigint,boolean)', 'EXECUTE')
  ) OR EXISTS (
    SELECT 1 FROM (VALUES
      ('public.claim_practice_evaluation(uuid,uuid,jsonb,uuid,uuid)'),
      ('public.touch_practice_evaluation(uuid,uuid,jsonb,uuid,bigint,boolean)'),
      ('public.complete_claimed_evaluation(uuid,uuid,jsonb,uuid,bigint,jsonb)'),
      ('public.finish_practice_evaluation(uuid,uuid,uuid,bigint,boolean)'),
      ('public.read_practice_evaluation_status(uuid,uuid)')
    ) AS f(signature)
    WHERE pg_catalog.has_function_privilege('anon', f.signature, 'EXECUTE')
       OR pg_catalog.has_function_privilege('authenticated', f.signature, 'EXECUTE')
       OR NOT pg_catalog.has_function_privilege('service_role', f.signature, 'EXECUTE')
  ) THEN RAISE EXCEPTION 'Evaluation singleflight effective privileges require review'; END IF;
END $$;

COMMIT;
