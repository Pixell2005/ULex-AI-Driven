-- REVIEW ONLY. NOT automatic. Drain ALL generation workers before rollback.
-- Restores the previous duplicate-provider vulnerability; requires approval.
-- Never discard unresolved reservations just to make this script pass.
BEGIN;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM ulex_generation_private.claims WHERE state IN ('running','uncertain')) THEN
    RAISE EXCEPTION 'Resolve/drain all running or uncertain generation claims before rollback';
  END IF;
END $$;
DROP FUNCTION public.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint);
DROP FUNCTION public.claim_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid);
DROP FUNCTION public.touch_practice_generation(uuid,uuid,uuid,text,text,uuid,text,uuid,bigint,boolean);
DROP FUNCTION public.finish_practice_generation(uuid,uuid,uuid,text,text,uuid,bigint,text);
DROP FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text);
ALTER FUNCTION ulex_generation_private.persist_core(uuid,uuid,uuid,text,text,text,jsonb,text) RENAME TO persist_generated_practice;
ALTER FUNCTION ulex_generation_private.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) SET SCHEMA public;
REVOKE ALL ON FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text) TO service_role;
-- Private claims/helper deliberately remain inaccessible and preserved for
-- investigation. Re-application needs a new reviewed forward migration.
NOTIFY pgrst, 'reload schema';
COMMIT;
