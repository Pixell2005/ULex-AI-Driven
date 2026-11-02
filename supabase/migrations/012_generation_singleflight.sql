-- LOCAL REVIEW ONLY. Requires coordinated drain/upgrade of ALL generation workers.
-- Never run automatically. Preserve the deployed persistence body rather than
-- replacing it with a copy of migration 008. Old unclaimed writes fail closed.
BEGIN;

DO $$
DECLARE core oid := pg_catalog.to_regprocedure('public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text)');
BEGIN
  IF core IS NULL OR pg_catalog.to_regnamespace('ulex_generation_private') IS NOT NULL
     OR pg_catalog.to_regprocedure('pg_catalog.sha256(bytea)') IS NULL
     OR (SELECT count(*) FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
         WHERE n.nspname='public' AND p.proname='persist_generated_practice')<>1 THEN
    RAISE EXCEPTION 'Singleflight prerequisites/version require review';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_catalog.pg_depend d WHERE d.refclassid='pg_catalog.pg_proc'::regclass
      AND d.refobjid=core AND d.deptype IN ('n','a')) THEN
    RAISE EXCEPTION 'Review dependencies on original persistence before wrapping';
  END IF;
END $$;

CREATE SCHEMA ulex_generation_private;
REVOKE ALL ON SCHEMA ulex_generation_private FROM PUBLIC,anon,authenticated,service_role;
CREATE TABLE ulex_generation_private.claims (
  action_id uuid PRIMARY KEY,
  -- Identity snapshots, NOT restrictive/cascading FKs. A pre-provider claim
  -- must not block unused-material deletion, and deleting that material must
  -- not erase the fencing tombstone or permit reuse of this action ID.
  owner_id uuid NOT NULL,
  material_id uuid NOT NULL,
  class_id uuid NOT NULL,
  locator_hash text NOT NULL CHECK (locator_hash ~ '^[0-9a-f]{64}$'),
  skill text NOT NULL CHECK (skill IN ('reading','listening','speaking','writing')),
  cefr_level text NOT NULL,
  token uuid NOT NULL,
  fence bigint NOT NULL CHECK (fence>0),
  state text NOT NULL CHECK (state IN ('running','available','uncertain','failed','completed')),
  provider_reserved boolean NOT NULL DEFAULT false,
  lease_until timestamptz NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
ALTER TABLE ulex_generation_private.claims ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON ulex_generation_private.claims FROM PUBLIC,anon,authenticated,service_role;

CREATE FUNCTION ulex_generation_private.check_context(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_class uuid,p_locator_hash text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE m public.materials%ROWTYPE; c ulex_generation_private.claims%ROWTYPE;
BEGIN
  IF p_action IS NULL THEN RAISE EXCEPTION 'Action required' USING ERRCODE='22023'; END IF;
  PERFORM public.assert_generation_access(p_owner,p_material,p_skill,p_level);
  SELECT * INTO m FROM public.materials WHERE id=p_material;
  IF p_class IS NULL OR p_locator_hash IS NULL OR m.class_id IS DISTINCT FROM p_class
     OR pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(m.file_url,'UTF8')),'hex') IS DISTINCT FROM p_locator_hash
     OR m.deletion_state<>'active' THEN
    RAISE EXCEPTION 'Generation material context changed' USING ERRCODE='23514';
  END IF;
  SELECT * INTO c FROM ulex_generation_private.claims WHERE action_id=p_action;
  IF FOUND THEN
    IF c.owner_id<>p_owner THEN RAISE EXCEPTION 'Action unavailable' USING ERRCODE='42501'; END IF;
    IF (c.material_id,c.skill,c.cefr_level,c.class_id,c.locator_hash)
       IS DISTINCT FROM (p_material,p_skill,p_level,p_class,p_locator_hash) THEN
      RAISE EXCEPTION 'Generation action context changed' USING ERRCODE='23514';
    END IF;
  END IF;
END $$;

CREATE FUNCTION public.claim_practice_generation(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_class uuid,p_locator_hash text,p_token uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE c ulex_generation_private.claims%ROWTYPE; existing jsonb;
BEGIN
  IF p_token IS NULL THEN RAISE EXCEPTION 'Claim required' USING ERRCODE='22023'; END IF;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_action::text,0));
  PERFORM ulex_generation_private.check_context(p_action,p_owner,p_material,p_skill,p_level,p_class,p_locator_hash);
  SELECT * INTO c FROM ulex_generation_private.claims WHERE action_id=p_action FOR UPDATE;
  existing:=public.recover_generated_practice(p_action,p_owner,p_material,p_skill,p_level);
  IF existing IS NOT NULL THEN
    UPDATE ulex_generation_private.claims SET state='completed',updated_at=clock_timestamp() WHERE action_id=p_action;
    RETURN jsonb_build_object('version',1,'status','COMPLETED','response',existing);
  END IF;
  IF c.action_id IS NULL THEN
    INSERT INTO ulex_generation_private.claims(action_id,owner_id,material_id,class_id,locator_hash,skill,cefr_level,token,fence,state,lease_until)
      VALUES(p_action,p_owner,p_material,p_class,p_locator_hash,p_skill,p_level,p_token,1,'running',clock_timestamp()+interval '120 seconds')
      RETURNING * INTO c;
  ELSIF c.state='running' AND c.token=p_token AND NOT c.provider_reserved AND c.lease_until>clock_timestamp() THEN
    NULL; -- Safe replay of a lost claim acknowledgement BEFORE provider reservation.
  ELSIF (c.state='available' OR (c.state='running' AND c.lease_until<=clock_timestamp())) AND NOT c.provider_reserved THEN
    UPDATE ulex_generation_private.claims SET token=p_token,fence=fence+1,state='running',
      lease_until=clock_timestamp()+interval '120 seconds',updated_at=clock_timestamp() WHERE action_id=p_action RETURNING * INTO c;
  ELSIF c.state='running' AND c.lease_until>clock_timestamp() THEN
    RETURN jsonb_build_object('version',1,'status','BUSY');
  ELSIF c.state='failed' THEN
    RETURN jsonb_build_object('version',1,'status','FAILED');
  ELSE
    UPDATE ulex_generation_private.claims SET state='uncertain',updated_at=clock_timestamp() WHERE action_id=p_action;
    RETURN jsonb_build_object('version',1,'status','RECOVERY_REQUIRED');
  END IF;
  RETURN jsonb_build_object('version',1,'status','ACQUIRED','fence',c.fence,'lease_seconds',120);
END $$;

CREATE FUNCTION public.touch_practice_generation(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_class uuid,p_locator_hash text,
  p_token uuid,p_fence bigint,p_reserve_provider boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE c ulex_generation_private.claims%ROWTYPE;
BEGIN
  IF p_reserve_provider IS NULL THEN RAISE EXCEPTION 'Operation required' USING ERRCODE='22023'; END IF;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_action::text,0));
  PERFORM ulex_generation_private.check_context(p_action,p_owner,p_material,p_skill,p_level,p_class,p_locator_hash);
  SELECT * INTO c FROM ulex_generation_private.claims WHERE action_id=p_action FOR UPDATE;
  IF c.action_id IS NULL OR c.token IS DISTINCT FROM p_token OR c.fence IS DISTINCT FROM p_fence
     OR c.state<>'running' OR c.lease_until<=clock_timestamp() THEN
    RETURN jsonb_build_object('version',1,'status','LOST');
  END IF;
  UPDATE ulex_generation_private.claims SET provider_reserved=provider_reserved OR p_reserve_provider,
    lease_until=clock_timestamp()+interval '120 seconds',updated_at=clock_timestamp() WHERE action_id=p_action;
  RETURN jsonb_build_object('version',1,'status',CASE WHEN p_reserve_provider THEN 'STARTED' ELSE 'RENEWED' END);
END $$;

CREATE FUNCTION public.finish_practice_generation(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_token uuid,p_fence bigint,p_outcome text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE c ulex_generation_private.claims%ROWTYPE;
BEGIN
  IF p_outcome IS NULL OR p_outcome NOT IN ('failed','uncertain') THEN
    RAISE EXCEPTION 'Outcome required' USING ERRCODE='22023';
  END IF;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_action::text,0));
  SELECT * INTO c FROM ulex_generation_private.claims WHERE action_id=p_action FOR UPDATE;
  IF c.action_id IS NULL OR c.token IS DISTINCT FROM p_token OR c.fence IS DISTINCT FROM p_fence
     OR (c.owner_id,c.material_id,c.skill,c.cefr_level) IS DISTINCT FROM (p_owner,p_material,p_skill,p_level) THEN
    RETURN jsonb_build_object('version',1,'status','LOST');
  END IF;
  -- Cleanup remains possible after authorization is revoked. It cannot authorize
  -- provider work or disclose results; identity + unguessable claim are required.
  IF EXISTS (SELECT 1 FROM public.practice_generation_actions WHERE action_id=p_action) THEN
    UPDATE ulex_generation_private.claims SET state='completed',updated_at=clock_timestamp() WHERE action_id=p_action;
  ELSE
    UPDATE ulex_generation_private.claims SET state=CASE WHEN provider_reserved THEN p_outcome ELSE 'available' END,
      lease_until=clock_timestamp(),updated_at=clock_timestamp() WHERE action_id=p_action;
  END IF;
  RETURN jsonb_build_object('version',1,'status','FINISHED');
END $$;

-- Keep the EXACT deployed persistence implementation, including review checks.
ALTER FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) SET SCHEMA ulex_generation_private;
ALTER FUNCTION ulex_generation_private.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) RENAME TO persist_core;

CREATE FUNCTION public.persist_claimed_practice(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_instruction text,p_questions jsonb,p_passage text,
  p_class uuid,p_locator_hash text,p_token uuid,p_fence bigint)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE c ulex_generation_private.claims%ROWTYPE; existing jsonb; result jsonb;
BEGIN
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_action::text,0));
  PERFORM ulex_generation_private.check_context(p_action,p_owner,p_material,p_skill,p_level,p_class,p_locator_hash);
  SELECT * INTO c FROM ulex_generation_private.claims WHERE action_id=p_action FOR UPDATE;
  existing:=public.recover_generated_practice(p_action,p_owner,p_material,p_skill,p_level);
  IF existing IS NOT NULL THEN RETURN existing; END IF;
  IF c.action_id IS NULL OR c.token IS DISTINCT FROM p_token OR c.fence IS DISTINCT FROM p_fence
     OR NOT c.provider_reserved OR c.state NOT IN ('running','uncertain') THEN
    RAISE EXCEPTION 'Generation claim lost' USING ERRCODE='42501';
  END IF;
  -- A verified result from the original owner may commit after lease expiry:
  -- reserved actions NEVER transfer to another worker. Recheck access above.
  result:=ulex_generation_private.persist_core(p_action,p_owner,p_material,p_skill,p_level,p_instruction,p_questions,p_passage);
  UPDATE ulex_generation_private.claims SET state='completed',updated_at=clock_timestamp() WHERE action_id=p_action;
  RETURN result;
END $$;

CREATE FUNCTION public.persist_generated_practice(
  p_action uuid,p_owner uuid,p_material uuid,p_skill text,p_level text,p_instruction text,p_questions jsonb,p_passage text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE existing jsonb;
BEGIN
  existing:=public.recover_generated_practice(p_action,p_owner,p_material,p_skill,p_level);
  IF existing IS NOT NULL THEN RETURN existing; END IF;
  RAISE EXCEPTION 'Generation worker upgrade/claim required' USING ERRCODE='55000';
END $$;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA ulex_generation_private FROM PUBLIC,anon,authenticated,service_role;
REVOKE ALL ON FUNCTION public.claim_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid) FROM PUBLIC,anon,authenticated;
REVOKE ALL ON FUNCTION public.touch_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid,bigint,boolean) FROM PUBLIC,anon,authenticated;
REVOKE ALL ON FUNCTION public.finish_practice_generation(uuid,uuid,uuid,text,text,uuid,bigint,text) FROM PUBLIC,anon,authenticated;
REVOKE ALL ON FUNCTION public.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint) FROM PUBLIC,anon,authenticated;
REVOKE ALL ON FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.claim_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid) TO service_role;
GRANT EXECUTE ON FUNCTION public.touch_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid,bigint,boolean) TO service_role;
GRANT EXECUTE ON FUNCTION public.finish_practice_generation(uuid,uuid,uuid,text,text,uuid,bigint,text) TO service_role;
GRANT EXECUTE ON FUNCTION public.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint) TO service_role;
GRANT EXECUTE ON FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) TO service_role;

-- Direct REVOKE does not remove privileges inherited through a parent role or
-- default ACL. Do not silently weaken that parent role; abort this transaction.
DO $$
DECLARE signature text; browser_role text;
BEGIN
  FOREACH signature IN ARRAY ARRAY[
    'public.claim_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid)',
    'public.touch_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid,bigint,boolean)',
    'public.finish_practice_generation(uuid,uuid,uuid,text,text,uuid,bigint,text)',
    'public.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint)',
    'public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text)'
  ] LOOP
    FOREACH browser_role IN ARRAY ARRAY['anon','authenticated'] LOOP
      IF pg_catalog.has_function_privilege(browser_role,signature,'EXECUTE') THEN
        RAISE EXCEPTION 'Inherited browser RPC privilege remains: %',signature USING ERRCODE='42501';
      END IF;
    END LOOP;
    IF NOT pg_catalog.has_function_privilege('service_role',signature,'EXECUTE') THEN
      RAISE EXCEPTION 'Backend RPC permission missing: %',signature USING ERRCODE='42501';
    END IF;
  END LOOP;
  FOREACH browser_role IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
    IF pg_catalog.has_schema_privilege(browser_role,'ulex_generation_private','USAGE,CREATE') THEN
      RAISE EXCEPTION 'Unexpected direct private schema privilege: %',browser_role USING ERRCODE='42501';
    END IF;
  END LOOP;
END $$;
-- PostgreSQL delivers NOTIFY only after the successful COMMIT. This reloads
-- PostgREST's schema cache; it does not restart the backend or authorize traffic.
NOTIFY pgrst, 'reload schema';
COMMIT;
