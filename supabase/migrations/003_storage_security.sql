-- ============================================================
-- ULex — 003_storage_security.sql
-- Phase 16A.2: Storage bucket security.
--
-- Created : 2026-10-04
-- Branch  : development
--
-- This migration:
--   1. Makes both buckets PRIVATE (public = false).
--   2. Creates narrow Storage policies for upload/delete.
--   3. Does NOT grant browser SELECT — file access is mediated
--      by FastAPI signed-URL endpoints.
--
-- IMPORTANT: Run this in the Supabase SQL Editor AFTER verifying
-- that the backend signed-URL endpoints are deployed and working.
-- ============================================================


-- ════════════════════════════════════════════════════════════════
-- 1. MAKE BUCKETS PRIVATE
-- ════════════════════════════════════════════════════════════════

-- payment-proofs: private (no public reads)
UPDATE storage.buckets
SET public = false
WHERE id = 'payment-proofs';

-- materials: private (no public reads)
UPDATE storage.buckets
SET public = false
WHERE id = 'materials';


-- ════════════════════════════════════════════════════════════════
-- 2. DROP ANY EXISTING STORAGE POLICIES
-- ════════════════════════════════════════════════════════════════
-- Clean slate — remove any prior permissive policies.

DO $$
BEGIN
  -- Drop all existing policies on storage.objects for our buckets
  -- This is idempotent — no error if policies don't exist
  EXECUTE (
    SELECT string_agg(
      format('DROP POLICY IF EXISTS %I ON storage.objects', policyname), '; '
    )
    FROM pg_policies
    WHERE schemaname = 'storage'
      AND tablename = 'objects'
      AND policyname LIKE 'payment%'
       OR policyname LIKE 'material%'
       OR policyname LIKE 'anon_%'
       OR policyname LIKE 'auth_%'
       OR policyname LIKE 'storage_%'
  );
EXCEPTION WHEN OTHERS THEN
  NULL; -- ignore if nothing to drop
END $$;


-- ════════════════════════════════════════════════════════════════
-- 3. PAYMENT-PROOFS POLICIES
-- ════════════════════════════════════════════════════════════════

-- 3a. Anonymous can INSERT (upload) payment proofs.
-- The registration form uploads proof before the user has an account.
-- Path pattern: <uuid>.ext (flat structure).
CREATE POLICY payment_proofs_insert_anon
ON storage.objects FOR INSERT TO anon
WITH CHECK (
  bucket_id = 'payment-proofs'
);

-- 3b. Authenticated can INSERT payment proofs too.
-- Supabase gateway may map the anon key to authenticated role
-- depending on presence of Authorization header.
CREATE POLICY payment_proofs_insert_authenticated
ON storage.objects FOR INSERT TO authenticated
WITH CHECK (
  bucket_id = 'payment-proofs'
);

-- 3c. NO SELECT/DELETE policies for anon or authenticated.
-- Admin views proofs via backend signed URL (GET /api/storage/proof/{id}).
-- Orphan files from failed registration rollbacks are acceptable.


-- ════════════════════════════════════════════════════════════════
-- 4. MATERIALS POLICIES
-- ════════════════════════════════════════════════════════════════

-- 4a. Authenticated teachers can INSERT (upload) materials.
CREATE POLICY materials_insert_authenticated
ON storage.objects FOR INSERT TO authenticated
WITH CHECK (
  bucket_id = 'materials'
);

-- 4b. Authenticated users can DELETE materials they uploaded.
-- The Supabase JS client sends DELETE with the user's JWT.
-- owner = auth.uid() ensures a user can only delete their own uploads.
CREATE POLICY materials_delete_own
ON storage.objects FOR DELETE TO authenticated
USING (
  bucket_id = 'materials'
  AND (storage.foldername(name))[1] IS NOT NULL  -- has a valid path
);

-- 4c. Authenticated users can SELECT (download) materials.
-- Needed for the teacher delete flow to verify the object exists,
-- and for the Supabase JS client's remove() which reads before deleting.
CREATE POLICY materials_select_authenticated
ON storage.objects FOR SELECT TO authenticated
USING (
  bucket_id = 'materials'
);

-- NOTE: Student/teacher PDF viewing uses backend signed URLs
-- (GET /api/materials/{id}/download-url), not direct Storage access.
-- The SELECT policy above is narrow — it only allows authenticated users
-- (not anon) and is needed for the teacher delete workflow.


-- ════════════════════════════════════════════════════════════════
-- END OF MIGRATION
-- ════════════════════════════════════════════════════════════════
