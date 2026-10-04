-- Phase 16E.2A: browser material writes move to authorized backend endpoints.
-- Apply atomically. Service-role bypasses RLS; payment-proof policies are untouched.
BEGIN;
UPDATE storage.buckets SET public = false WHERE id = 'materials';
DROP POLICY IF EXISTS materials_select_authenticated ON storage.objects;
DROP POLICY IF EXISTS materials_insert_authenticated ON storage.objects;
DROP POLICY IF EXISTS materials_delete_own ON storage.objects;

-- Restrictive guards also prevent unknown/stale permissive policies from granting
-- direct material access. Other buckets retain their existing permissive policies.
CREATE POLICY materials_browser_select_guard ON storage.objects AS RESTRICTIVE
  FOR SELECT TO anon, authenticated USING (bucket_id <> 'materials');
CREATE POLICY materials_browser_insert_guard ON storage.objects AS RESTRICTIVE
  FOR INSERT TO anon, authenticated WITH CHECK (bucket_id <> 'materials');
CREATE POLICY materials_browser_update_guard ON storage.objects AS RESTRICTIVE
  FOR UPDATE TO anon, authenticated USING (bucket_id <> 'materials')
  WITH CHECK (bucket_id <> 'materials');
CREATE POLICY materials_browser_delete_guard ON storage.objects AS RESTRICTIVE
  FOR DELETE TO anon, authenticated USING (bucket_id <> 'materials');

-- A browser must not forge a material locator consumed by service-role Storage.
DROP POLICY IF EXISTS materials_insert_teacher ON public.materials;
DROP POLICY IF EXISTS materials_delete_teacher ON public.materials;
CREATE POLICY materials_browser_insert_guard ON public.materials AS RESTRICTIVE
  FOR INSERT TO anon, authenticated WITH CHECK (false);
CREATE POLICY materials_browser_update_guard ON public.materials AS RESTRICTIVE
  FOR UPDATE TO anon, authenticated USING (false) WITH CHECK (false);
CREATE POLICY materials_browser_delete_guard ON public.materials AS RESTRICTIVE
  FOR DELETE TO anon, authenticated USING (false);

DROP POLICY IF EXISTS level_recommendations_insert_teacher ON public.level_recommendations;
CREATE POLICY level_recommendations_insert_teacher ON public.level_recommendations
  FOR INSERT TO authenticated WITH CHECK (
    public.rls_is_teacher() AND teacher_id = auth.uid()
    AND public.rls_teacher_sees_student(student_id) AND status = 'Pending'
  );
CREATE POLICY level_recommendations_insert_guard ON public.level_recommendations AS RESTRICTIVE
  FOR INSERT TO anon, authenticated WITH CHECK (
    public.rls_is_teacher() AND teacher_id = auth.uid()
    AND public.rls_teacher_sees_student(student_id) AND status = 'Pending'
  );
-- Existing CEFR foreign keys, read policies and Admin review UPDATE remain intact.
COMMIT;
