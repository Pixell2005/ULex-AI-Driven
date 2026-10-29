-- READ-ONLY before/after fingerprints. No row values, identities or paths returned.
-- Save BEFORE deploying 010, repeat IMMEDIATELY AFTER, before manual new operations.
-- Use DB owner with complete reads, on the same PostgreSQL version/configuration.
-- One SELECT provides a consistent statement snapshot across all target tables.
-- All counts/digests must match; changed data requires investigation, not restoration
-- by deleting/reparenting anything. These MD5 equality checks are not a backup.
SELECT '010_preservation' AS section,
 (SELECT count(*) FROM public.chapters) AS chapter_count,
 (SELECT md5(coalesce(string_agg(md5(to_jsonb(t)::text),'' ORDER BY t.id),'')) FROM public.chapters t) AS chapter_digest,
 (SELECT count(*) FROM public.materials) AS material_count,
 (SELECT md5(coalesce(string_agg(md5(to_jsonb(t)::text),'' ORDER BY t.id),'')) FROM public.materials t) AS material_digest,
 (SELECT count(*) FROM public.practice_sessions) AS session_count,
 (SELECT md5(coalesce(string_agg(md5(to_jsonb(t)::text),'' ORDER BY t.id),'')) FROM public.practice_sessions t) AS session_digest,
 (SELECT count(*) FROM public.exercise_questions) AS question_count,
 (SELECT md5(coalesce(string_agg(md5(to_jsonb(t)::text),'' ORDER BY t.id),'')) FROM public.exercise_questions t) AS question_digest,
 (SELECT count(*) FROM storage.objects WHERE bucket_id='materials') AS storage_object_count,
 (SELECT md5(coalesce(string_agg(md5(to_jsonb(t)::text),'' ORDER BY t.id),'')) FROM storage.objects t WHERE bucket_id='materials') AS storage_metadata_digest;

