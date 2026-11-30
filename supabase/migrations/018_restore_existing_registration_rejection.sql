BEGIN;

-- Repair projects where the combined draft of 017 was applied.
-- The level-only 017 has no registration changes to repair on a fresh install.
DO $$
BEGIN
  IF pg_catalog.to_regprocedure('public.reject_registration(uuid,text)') IS NULL THEN
    RETURN;
  END IF;

  DROP FUNCTION public.reject_registration(uuid, text);
  DROP POLICY IF EXISTS registrations_keep_rejected_record ON public.registrations;
  ALTER TABLE public.registrations DROP CONSTRAINT IF EXISTS registrations_rejection_reason_required;

  -- Restore access to the original fields under the existing Admin-only RLS policy.
  -- Keep any draft email delivery metadata intact without adding browser write access to it.
  GRANT UPDATE (id, name, email, nim, phone, payment_proof_url, payment_status,
                status, notes, assigned_class_id, reject_reason, created_at)
    ON public.registrations TO authenticated;
END;
$$;

NOTIFY pgrst, 'reload schema';
COMMIT;
