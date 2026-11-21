-- NONDEPLOYABLE review candidate. Use only in a verified disposable cluster.
-- Migration 012 stays immutable. Drain old workers before any future rollout.
BEGIN;

DO $$
DECLARE signature text; digest text; routine pg_catalog.pg_proc%ROWTYPE;
BEGIN
  IF current_setting('ulex.speaking_scope_disposable',true) IS DISTINCT FROM 'reviewed'
     OR to_regclass('ulex_generation_private.claims') IS NULL THEN
    RAISE EXCEPTION 'Speaking scope requires disposable review and Migration 012';
  END IF;
  FOR signature,digest IN SELECT * FROM (VALUES
    ('public.claim_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid)','d1f65ee0e177e09c70cf1f8ce12254d3'),
    ('public.touch_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid,bigint,boolean)','2b17d04bfad1544ac18d205fe9009035'),
    ('public.finish_practice_generation(uuid,uuid,uuid,text,text,uuid,bigint,text)','d623925fa7bfb1091e20a180327dc80f'),
    ('public.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint)','076dba3b935c3a54e561c5c9db57197e')
  ) AS baseline(sig,md5) LOOP
    SELECT * INTO routine FROM pg_catalog.pg_proc WHERE oid=to_regprocedure(signature);
    IF NOT FOUND OR md5(routine.prosrc) IS DISTINCT FROM digest OR NOT routine.prosecdef
       OR routine.proowner IS DISTINCT FROM (SELECT oid FROM pg_catalog.pg_roles WHERE rolname=current_user)
       OR routine.proconfig IS DISTINCT FROM ARRAY['search_path=""']
       OR NOT has_function_privilege('service_role',signature,'EXECUTE')
       OR has_function_privilege('anon',signature,'EXECUTE')
       OR has_function_privilege('authenticated',signature,'EXECUTE') THEN
      RAISE EXCEPTION 'Speaking scope Migration 012 contract mismatch: %',signature;
    END IF;
  END LOOP;
END $$;

LOCK TABLE ulex_generation_private.claims IN SHARE ROW EXCLUSIVE MODE;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM ulex_generation_private.claims WHERE skill='speaking'
             AND state='running' AND lease_until>clock_timestamp()) THEN
    RAISE EXCEPTION 'Drain active Speaking generation claims before upgrade';
  END IF;
END $$;

-- Move the exact 012 bodies behind private ACLs. Keep the public signatures
-- for other skills and for Migration 014's prerequisite.
ALTER FUNCTION public.claim_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid) SET SCHEMA ulex_generation_private;
ALTER FUNCTION public.touch_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid,bigint,boolean) SET SCHEMA ulex_generation_private;
ALTER FUNCTION public.finish_practice_generation(uuid,uuid,uuid,text,text,uuid,bigint,text) SET SCHEMA ulex_generation_private;
ALTER FUNCTION public.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint) SET SCHEMA ulex_generation_private;

CREATE FUNCTION public.claim_practice_generation(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_class uuid,p_locator_hash text,p_token uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
BEGIN
  IF p_skill='speaking' THEN RAISE EXCEPTION 'Speaking scope RPC required' USING ERRCODE='55000'; END IF;
  RETURN ulex_generation_private.claim_practice_generation(p_action,p_owner,p_material,p_skill,p_level,p_class,p_locator_hash,p_token);
END $$;

CREATE FUNCTION public.touch_practice_generation(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_class uuid,p_locator_hash text,
  p_token uuid,p_fence bigint,p_reserve_provider boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
BEGIN
  IF p_skill='speaking' THEN RAISE EXCEPTION 'Speaking scope RPC required' USING ERRCODE='55000'; END IF;
  RETURN ulex_generation_private.touch_practice_generation(p_action,p_owner,p_material,p_skill,p_level,p_class,
    p_locator_hash,p_token,p_fence,p_reserve_provider);
END $$;

CREATE FUNCTION public.finish_practice_generation(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_token uuid,p_fence bigint,p_outcome text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
BEGIN
  IF p_skill='speaking' THEN RAISE EXCEPTION 'Speaking scope RPC required' USING ERRCODE='55000'; END IF;
  RETURN ulex_generation_private.finish_practice_generation(p_action,p_owner,p_material,p_skill,p_level,p_token,p_fence,p_outcome);
END $$;

CREATE FUNCTION public.persist_claimed_practice(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_instruction text,p_questions jsonb,p_passage text,
  p_class uuid,p_locator_hash text,p_token uuid,p_fence bigint)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
BEGIN
  IF p_skill='speaking' THEN RAISE EXCEPTION 'Speaking scope RPC required' USING ERRCODE='55000'; END IF;
  RETURN ulex_generation_private.persist_claimed_practice(p_action,p_owner,p_material,p_skill,p_level,p_instruction,
    p_questions,p_passage,p_class,p_locator_hash,p_token,p_fence);
END $$;

CREATE INDEX speaking_generation_scope_claims ON ulex_generation_private.claims (owner_id,material_id)
  WHERE skill='speaking' AND state IN ('running','uncertain');

CREATE FUNCTION ulex_generation_private.lock_speaking_scope(p_owner uuid,p_material uuid)
RETURNS void LANGUAGE plpgsql SET search_path='' AS $$
BEGIN
  IF p_owner IS NULL OR p_material IS NULL THEN RAISE EXCEPTION 'Speaking scope required' USING ERRCODE='22023'; END IF;
  -- Two-int advisory lock key space is separate from 012's single-bigint action lock.
  PERFORM pg_catalog.pg_advisory_xact_lock(194871240,pg_catalog.hashtext(p_owner::text||':'||p_material::text));
END $$;

CREATE FUNCTION ulex_generation_private.speaking_scope_blocker(p_owner uuid,p_material uuid,p_exclude uuid)
RETURNS text LANGUAGE sql VOLATILE SET search_path='' AS $$
  SELECT CASE WHEN bool_or(provider_reserved AND (state='uncertain' OR lease_until<=clock_timestamp()))
    THEN 'SCOPE_RECOVERY_REQUIRED' WHEN count(*)>0 THEN 'BUSY' END
  FROM ulex_generation_private.claims
  WHERE owner_id=p_owner AND material_id=p_material AND skill='speaking'
    AND state IN ('running','uncertain') AND (p_exclude IS NULL OR action_id<>p_exclude)
    AND (provider_reserved OR (state='running' AND lease_until>clock_timestamp()))
$$;

CREATE FUNCTION ulex_generation_private.speaking_abandoned(p_answers jsonb)
RETURNS boolean LANGUAGE plpgsql IMMUTABLE SET search_path='' AS $$
DECLARE marker jsonb := p_answers->'_ulex_speaking_lifecycle_v1';
BEGIN
  IF p_answers IS NOT NULL AND jsonb_typeof(p_answers) NOT IN ('object','null') THEN
    RAISE EXCEPTION 'Speaking lifecycle metadata invalid' USING ERRCODE='23514';
  END IF;
  IF marker IS NULL OR marker='null'::jsonb THEN RETURN false; END IF;
  IF jsonb_typeof(marker) IS DISTINCT FROM 'object' OR jsonb_typeof(marker->'version') IS DISTINCT FROM 'number'
     OR marker->>'version' IS DISTINCT FROM '1' OR marker->>'state' IS DISTINCT FROM 'ABANDONED' THEN
    RAISE EXCEPTION 'Speaking lifecycle metadata invalid' USING ERRCODE='23514';
  END IF;
  RETURN true;
END $$;

CREATE FUNCTION ulex_generation_private.check_speaking_pending(p_owner uuid,p_material uuid,p_action uuid)
RETURNS boolean LANGUAGE plpgsql SET search_path='' AS $$
DECLARE newest public.practice_sessions%ROWTYPE;
BEGIN
  -- Teacher/Admin preview keeps its existing ability to create distinct exercises.
  IF NOT EXISTS (SELECT 1 FROM public.profiles WHERE id=p_owner AND role='student') THEN RETURN false; END IF;
  IF EXISTS (SELECT 1 FROM public.practice_sessions WHERE student_id=p_owner AND material_id=p_material
             AND skill='speaking' AND score IS NULL AND NOT ulex_generation_private.speaking_abandoned(answers)) THEN
    RETURN true;
  END IF;
  SELECT * INTO newest FROM public.practice_sessions WHERE student_id=p_owner AND material_id=p_material
    AND skill='speaking' ORDER BY created_at DESC,id DESC LIMIT 1;
  RETURN FOUND AND newest.score IS NULL AND ulex_generation_private.speaking_abandoned(newest.answers)
    AND newest.answers->'_ulex_speaking_lifecycle_v1'->>'replacement_action' IS DISTINCT FROM p_action::text;
END $$;

CREATE FUNCTION public.coordinate_speaking_generation(
  p_operation text,p_action uuid,p_owner uuid,p_material uuid,p_level text,p_class uuid,p_locator_hash text,
  p_token uuid,p_fence bigint DEFAULT NULL,p_outcome text DEFAULT NULL,p_payload jsonb DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE c ulex_generation_private.claims%ROWTYPE; saved jsonb; blocked text;
BEGIN
  IF p_operation IS NULL OR p_operation NOT IN ('claim','reserve','renew','persist','finish')
     OR p_action IS NULL OR p_token IS NULL OR (p_operation<>'claim' AND p_fence IS NULL) THEN
    RAISE EXCEPTION 'Invalid Speaking coordination operation' USING ERRCODE='22023';
  END IF;
  PERFORM ulex_generation_private.lock_speaking_scope(p_owner,p_material);
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_action::text,0));

  -- Cleanup can run after enrollment changes. It may only retire its own
  -- still-running fence and never turn a reconciled/committed row back to live.
  IF p_operation<>'finish' THEN
    PERFORM ulex_generation_private.check_context(p_action,p_owner,p_material,'speaking',p_level,p_class,p_locator_hash);
  END IF;
  SELECT * INTO c FROM ulex_generation_private.claims WHERE action_id=p_action FOR UPDATE;

  IF p_operation='claim' THEN
    saved:=public.recover_generated_practice(p_action,p_owner,p_material,'speaking',p_level);
    IF saved IS NULL THEN
      IF c.provider_reserved AND (c.state='uncertain' OR (c.state='running' AND c.lease_until<=clock_timestamp())) THEN
        RETURN '{"version":1,"status":"SCOPE_RECOVERY_REQUIRED"}'::jsonb;
      END IF;
      blocked:=ulex_generation_private.speaking_scope_blocker(p_owner,p_material,p_action);
      IF blocked IS NOT NULL THEN RETURN jsonb_build_object('version',1,'status',blocked); END IF;
      IF ulex_generation_private.check_speaking_pending(p_owner,p_material,p_action) THEN
        RETURN '{"version":1,"status":"PENDING"}'::jsonb;
      END IF;
    END IF;
    RETURN ulex_generation_private.claim_practice_generation(p_action,p_owner,p_material,'speaking',p_level,p_class,p_locator_hash,p_token);
  END IF;

  IF c.action_id IS NULL OR c.state<>'running' OR c.token IS DISTINCT FROM p_token OR c.fence IS DISTINCT FROM p_fence
     OR (c.owner_id,c.material_id,c.skill,c.cefr_level,c.class_id,c.locator_hash)
        IS DISTINCT FROM (p_owner,p_material,'speaking',p_level,p_class,p_locator_hash) THEN
    RETURN '{"version":1,"status":"LOST"}'::jsonb;
  END IF;
  IF p_operation='finish' THEN
    IF c.provider_reserved AND c.lease_until<=clock_timestamp() THEN p_outcome:='uncertain'; END IF;
    RETURN ulex_generation_private.finish_practice_generation(p_action,p_owner,p_material,'speaking',p_level,p_token,p_fence,p_outcome);
  END IF;
  IF c.lease_until<=clock_timestamp() THEN RETURN '{"version":1,"status":"LOST"}'::jsonb; END IF;

  IF p_operation IN ('reserve','persist') THEN
    blocked:=ulex_generation_private.speaking_scope_blocker(p_owner,p_material,p_action);
    IF blocked IS NOT NULL THEN RETURN jsonb_build_object('version',1,'status',blocked); END IF;
    IF ulex_generation_private.check_speaking_pending(p_owner,p_material,p_action) THEN
      RETURN '{"version":1,"status":"PENDING"}'::jsonb;
    END IF;
  END IF;
  IF p_operation='reserve' AND c.provider_reserved THEN
    RETURN '{"version":1,"status":"SCOPE_RECOVERY_REQUIRED"}'::jsonb;
  END IF;
  IF p_operation IN ('reserve','renew') THEN
    RETURN ulex_generation_private.touch_practice_generation(p_action,p_owner,p_material,'speaking',p_level,p_class,
      p_locator_hash,p_token,p_fence,p_operation='reserve');
  END IF;

  IF NOT c.provider_reserved THEN RETURN '{"version":1,"status":"LOST"}'::jsonb; END IF;
  IF jsonb_typeof(p_payload) IS DISTINCT FROM 'object'
     OR NOT (p_payload ?& ARRAY['p_instruction','p_questions','p_passage'])
     OR p_payload - ARRAY['p_instruction','p_questions','p_passage'] <> '{}'::jsonb THEN
    RAISE EXCEPTION 'Invalid Speaking persistence packet' USING ERRCODE='22023';
  END IF;
  RETURN ulex_generation_private.persist_claimed_practice(p_action,p_owner,p_material,'speaking',p_level,
    p_payload->>'p_instruction',p_payload->'p_questions',p_payload->>'p_passage',p_class,p_locator_hash,p_token,p_fence);
END $$;

CREATE FUNCTION public.prepare_speaking_generation(
  p_owner uuid,p_material uuid,p_action uuid,p_expected uuid,p_fresh boolean,p_observed_head uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE p public.profiles%ROWTYPE; r public.practice_sessions%ROWTYPE; newest public.practice_sessions%ROWTYPE;
  used public.practice_generation_actions%ROWTYPE; c ulex_generation_private.claims%ROWTYPE;
  blocked text; canonical uuid; retired integer := 0; ids uuid[] := '{}'; marker_key text := '_ulex_speaking_lifecycle_v1';
  conflict jsonb := '{"version":1,"status":"CONFLICT"}'::jsonb;
BEGIN
  IF p_action IS NULL OR p_fresh IS NULL OR (p_fresh AND p_expected IS NOT NULL) THEN RETURN conflict; END IF;
  PERFORM ulex_generation_private.lock_speaking_scope(p_owner,p_material);
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_action::text,0));
  SELECT * INTO p FROM public.profiles WHERE id=p_owner AND role='student' AND status='Active';
  IF NOT FOUND THEN RAISE EXCEPTION 'Speaking access denied' USING ERRCODE='42501'; END IF;
  PERFORM public.assert_generation_access(p_owner,p_material,'speaking',p.cefr_level);
  IF NOT EXISTS (SELECT 1 FROM public.materials WHERE id=p_material AND deletion_state='active') THEN
    RAISE EXCEPTION 'Speaking material unavailable' USING ERRCODE='23514';
  END IF;

  blocked:=ulex_generation_private.speaking_scope_blocker(p_owner,p_material,NULL);
  IF blocked IS NOT NULL THEN RETURN jsonb_build_object('version',1,'status',blocked); END IF;

  SELECT * INTO used FROM public.practice_generation_actions WHERE action_id=p_action;
  IF FOUND THEN
    IF (used.owner_id,used.material_id,used.skill) IS DISTINCT FROM (p_owner,p_material,'speaking') OR NOT p_fresh THEN
      RETURN conflict;
    END IF;
    SELECT * INTO r FROM public.practice_sessions WHERE id=used.session_id AND student_id=p_owner
      AND material_id=p_material AND skill='speaking' FOR UPDATE;
    IF NOT FOUND OR r.score IS NOT NULL OR ulex_generation_private.speaking_abandoned(r.answers) THEN RETURN conflict; END IF;
    RETURN jsonb_build_object('version',1,'status','READY','action_id',p_action,'retired',0);
  END IF;
  SELECT * INTO c FROM ulex_generation_private.claims WHERE action_id=p_action;
  IF FOUND AND ((c.owner_id,c.material_id,c.skill,c.cefr_level) IS DISTINCT FROM (p_owner,p_material,'speaking',p.cefr_level)
                OR c.provider_reserved) THEN RETURN conflict; END IF;

  -- Lock rows to preserve concurrent STT data and to avoid retiring a
  -- completed evaluation. No external request takes place in this transaction.
  FOR r IN SELECT * FROM public.practice_sessions WHERE student_id=p_owner AND material_id=p_material
      AND skill='speaking' AND score IS NULL AND NOT ulex_generation_private.speaking_abandoned(answers)
      ORDER BY created_at DESC,id DESC LIMIT 2001 FOR UPDATE LOOP
    ids:=array_append(ids,r.id);
  END LOOP;
  IF cardinality(ids)>2000 THEN RETURN conflict; END IF;
  SELECT * INTO newest FROM public.practice_sessions WHERE student_id=p_owner AND material_id=p_material
    AND skill='speaking' ORDER BY created_at DESC,id DESC LIMIT 1;

  canonical:=p_action;
  IF cardinality(ids)>0 THEN
    IF NOT p_fresh AND (p_expected IS NULL OR NOT p_expected=ANY(ids)
        OR (p_expected<>ids[1] AND p_observed_head IS DISTINCT FROM ids[1])) THEN RETURN conflict; END IF;
    UPDATE public.practice_sessions SET answers=jsonb_set(
      COALESCE(NULLIF(answers,'null'::jsonb),'{}'::jsonb),ARRAY[marker_key],
      jsonb_build_object('version',1,'state','ABANDONED','replacement_action',canonical))
    WHERE id=ANY(ids) AND score IS NULL;
    GET DIAGNOSTICS retired=ROW_COUNT;
    IF retired<>cardinality(ids) THEN RAISE EXCEPTION 'Speaking practice changed' USING ERRCODE='23514'; END IF;
  ELSIF newest.id IS NOT NULL AND newest.score IS NULL AND ulex_generation_private.speaking_abandoned(newest.answers) THEN
    canonical:=(newest.answers->marker_key->>'replacement_action')::uuid;
    IF canonical IS NULL THEN RETURN conflict; END IF;
    IF p_expected IS NOT NULL AND p_expected<>newest.id AND NOT EXISTS (
        SELECT 1 FROM public.practice_sessions WHERE id=p_expected AND student_id=p_owner AND material_id=p_material
          AND skill='speaking' AND score IS NULL AND ulex_generation_private.speaking_abandoned(answers)
          AND answers->marker_key->>'replacement_action'=canonical::text) THEN RETURN conflict; END IF;
    -- An explicit fresh action may replace a terminal canonical attempt only.
    -- This is how Start New proceeds after definitive failure or reconciliation.
    IF EXISTS (SELECT 1 FROM ulex_generation_private.claims WHERE action_id=canonical AND owner_id=p_owner
               AND material_id=p_material AND skill='speaking' AND state='failed') THEN
      canonical:=p_action;
      UPDATE public.practice_sessions SET answers=jsonb_set(answers,ARRAY[marker_key,'replacement_action'],to_jsonb(canonical))
      WHERE id=newest.id AND score IS NULL;
    END IF;
  ELSIF p_expected IS NOT NULL THEN
    RETURN conflict;
  END IF;
  RETURN jsonb_build_object('version',1,'status','READY','action_id',canonical,'retired',retired);
END $$;

-- Operator only. Retain the 012 ledger as a tombstone and preserve any
-- durable result. The operator must confirm the previous worker was drained.
CREATE FUNCTION ulex_generation_private.reconcile_speaking_generation(
  p_owner uuid,p_material uuid,p_action uuid,p_fence bigint,p_worker_drained boolean)
RETURNS jsonb LANGUAGE plpgsql SET search_path='' AS $$
DECLARE c ulex_generation_private.claims%ROWTYPE; saved public.practice_generation_actions%ROWTYPE;
BEGIN
  PERFORM ulex_generation_private.lock_speaking_scope(p_owner,p_material);
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_action::text,0));
  SELECT * INTO c FROM ulex_generation_private.claims WHERE action_id=p_action FOR UPDATE;
  IF NOT FOUND OR (c.owner_id,c.material_id,c.skill,c.fence)
      IS DISTINCT FROM (p_owner,p_material,'speaking',p_fence) THEN RETURN '{"version":1,"status":"LOST"}'::jsonb; END IF;
  SELECT * INTO saved FROM public.practice_generation_actions WHERE action_id=p_action;
  IF FOUND THEN
    IF (saved.owner_id,saved.material_id,saved.skill,saved.cefr_level)
       IS DISTINCT FROM (c.owner_id,c.material_id,c.skill,c.cefr_level) THEN
      RAISE EXCEPTION 'Speaking durable result binding mismatch' USING ERRCODE='23514';
    END IF;
    UPDATE ulex_generation_private.claims SET state='completed',updated_at=clock_timestamp() WHERE action_id=p_action;
    RETURN '{"version":1,"status":"COMPLETED"}'::jsonb;
  END IF;
  IF p_worker_drained IS DISTINCT FROM true OR c.lease_until>clock_timestamp()
     OR NOT c.provider_reserved OR c.state NOT IN ('running','uncertain') THEN
    RETURN '{"version":1,"status":"CONFLICT"}'::jsonb;
  END IF;
  UPDATE ulex_generation_private.claims SET state='failed',updated_at=clock_timestamp() WHERE action_id=p_action;
  RETURN '{"version":1,"status":"RECONCILED"}'::jsonb;
END $$;

REVOKE ALL ON FUNCTION
  ulex_generation_private.claim_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid),
  ulex_generation_private.touch_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid,bigint,boolean),
  ulex_generation_private.finish_practice_generation(uuid,uuid,uuid,text,text,uuid,bigint,text),
  ulex_generation_private.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint),
  ulex_generation_private.lock_speaking_scope(uuid,uuid),
  ulex_generation_private.speaking_scope_blocker(uuid,uuid,uuid),
  ulex_generation_private.speaking_abandoned(jsonb),
  ulex_generation_private.check_speaking_pending(uuid,uuid,uuid),
  ulex_generation_private.reconcile_speaking_generation(uuid,uuid,uuid,bigint,boolean)
FROM PUBLIC,anon,authenticated,service_role;
DO $$
DECLARE sig text; p oid; caller text; name text;
BEGIN
  FOREACH sig IN ARRAY ARRAY[
    'claim_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid)',
    'touch_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid,bigint,boolean)',
    'finish_practice_generation(uuid,uuid,uuid,text,text,uuid,bigint,text)',
    'persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint)',
    'coordinate_speaking_generation(text,uuid,uuid,uuid,text,uuid,text,uuid,bigint,text,jsonb)',
    'prepare_speaking_generation(uuid,uuid,uuid,uuid,boolean,uuid)'
  ] LOOP
    name:='public.'||sig;
    EXECUTE 'REVOKE ALL ON FUNCTION '||name||' FROM PUBLIC,anon,authenticated,service_role';
    EXECUTE 'GRANT EXECUTE ON FUNCTION '||name||' TO service_role';
    IF has_function_privilege('anon',name,'EXECUTE') OR has_function_privilege('authenticated',name,'EXECUTE')
       OR NOT has_function_privilege('service_role',name,'EXECUTE') THEN
      RAISE EXCEPTION 'Unexpected effective Speaking RPC ACL: %',name;
    END IF;
  END LOOP;
  FOREACH caller IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
    IF has_schema_privilege(caller,'ulex_generation_private','USAGE,CREATE')
       OR has_table_privilege(caller,'ulex_generation_private.claims','SELECT,INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES,MAINTAIN') THEN
      RAISE EXCEPTION 'Unexpected effective private Speaking scope ACL';
    END IF;
    FOR p IN SELECT oid FROM pg_catalog.pg_proc WHERE pronamespace='ulex_generation_private'::regnamespace LOOP
      IF has_function_privilege(caller,p,'EXECUTE') THEN RAISE EXCEPTION 'Unexpected effective private Speaking function ACL'; END IF;
    END LOOP;
  END LOOP;
END $$;

NOTIFY pgrst, 'reload schema';
COMMIT;
