-- ULex staging preflight. SELECT only. Run after separate target authorization.
-- Run each A block separately in the same approved role and read-only session as C2.
-- Require all needed columns, relation_kind = 'r', no children, and rls_applies_to_audit_role = false.
-- If a prerequisite is missing or uncertain, skip the block and record UNVERIFIED/BLOCKED.
-- All results are aggregate counts or configuration metadata. Never export matching rows.

-- A1. Optional migration ledger. Manual installs may not be recorded here.
-- Excludes names/statements and permits only numeric versions.
SELECT version::text AS recorded_version
FROM supabase_migrations.schema_migrations
WHERE version::text ~ '^[0-9]{1,14}$'
ORDER BY length(version::text) DESC, version::text DESC LIMIT 40;

-- A2. Reading question counts by metadata format. No call to the target validator.
SELECT count(*) AS reading_questions,
       count(*) FILTER (WHERE review_metadata IS NULL) AS null_legacy,
       count(*) FILTER (WHERE jsonb_typeof(review_metadata->'version') = 'number'
                         AND review_metadata->>'version' = '1') AS version_1,
       count(*) FILTER (WHERE jsonb_typeof(review_metadata->'version') = 'number'
                         AND review_metadata->>'version' = '2') AS version_2,
       count(*) FILTER (WHERE review_metadata IS NOT NULL AND
           NOT coalesce(jsonb_typeof(review_metadata->'version') = 'number'
                        AND review_metadata->>'version' IN ('1','2'), false)) AS other_metadata
FROM public.exercise_questions WHERE skill = 'reading';

-- A3. Listening snapshots by question row. Decode only known native prefixes.
-- Parse safely even if old data contains a truncated, malformed or non-jsonb payload.
WITH payloads AS (
  SELECT reading_passage AS stored,
         CASE WHEN starts_with(reading_passage, 'ULEX_LISTENING_NATIVE_V1:') THEN '1'
              WHEN starts_with(reading_passage, 'ULEX_LISTENING_NATIVE_V2:') THEN '2' END AS prefix_version
  FROM public.exercise_questions WHERE skill = 'listening'
), decoded AS (
  SELECT stored, prefix_version, CASE WHEN pg_input_is_valid(payload,'jsonb') THEN payload::jsonb END AS snapshot
  FROM (SELECT *, CASE WHEN prefix_version IS NOT NULL THEN substr(stored,length('ULEX_LISTENING_NATIVE_V1:')+1) END AS payload
        FROM payloads) p
)
SELECT count(*) AS listening_questions,
       count(*) FILTER (WHERE stored IS NULL) AS missing,
       count(*) FILTER (WHERE stored IS NOT NULL AND prefix_version IS NULL) AS legacy_plain,
       count(*) FILTER (WHERE prefix_version = '1' AND jsonb_typeof(snapshot->'version') = 'number'
                         AND snapshot->>'version' = '1') AS native_v1,
       count(*) FILTER (WHERE prefix_version = '2' AND jsonb_typeof(snapshot->'version') = 'number'
                         AND snapshot->>'version' = '2') AS native_v2,
       count(*) FILTER (WHERE prefix_version IS NOT NULL AND
         NOT coalesce(jsonb_typeof(snapshot->'version') = 'number'
                      AND snapshot->>'version' = prefix_version, false)) AS unrecognized_or_invalid_native
FROM decoded;

-- A4. Historical state markers. Counts are for compatibility planning, not validation
-- of bindings, evidence or receipt integrity. Do not query any text from the matching rows.
SELECT CASE WHEN skill IN ('reading','listening','speaking','writing') THEN skill ELSE 'other' END AS skill,
       count(*) AS sessions, count(score) AS scored,
       count(*) FILTER (WHERE cefr_level_at_session IS NULL) AS missing_cefr,
       count(*) FILTER (WHERE skill = 'reading' AND answers ? '_ulex_reading_native_v1') AS reading_binding_marker,
       count(*) FILTER (WHERE skill = 'listening' AND answers ? '_ulex_listening_audio_v1') AS listening_audio_marker,
       count(*) FILTER (WHERE skill = 'speaking' AND nullif(btrim(writing_text),'') IS NOT NULL) AS transcript_marker,
       count(*) FILTER (WHERE skill = 'speaking' AND
         jsonb_typeof(answers->'_ulex_speaking_stt_v1'->'receipt') = 'string') AS receipt_marker,
       count(*) FILTER (WHERE skill = 'speaking' AND
         answers->'_ulex_speaking_lifecycle_v1'->>'state' = 'ABANDONED') AS abandoned_marker
FROM public.practice_sessions GROUP BY 1 ORDER BY 1;

-- A5. Generation recovery ledger. Never print safe_response, owner, action or session IDs.
SELECT CASE WHEN skill IN ('reading','listening','speaking','writing') THEN skill ELSE 'other' END AS skill,
       count(*) AS durable_actions, count(*) FILTER (WHERE safe_response IS NULL) AS missing_response
FROM public.practice_generation_actions GROUP BY 1 ORDER BY 1;

-- A6. Generation in-flight and ambiguous scopes. Existing ledgers stay intact.
SELECT count(*) AS claims,
       count(*) FILTER (WHERE state = 'running' AND lease_until > statement_timestamp()) AS active,
       count(*) FILTER (WHERE state = 'running' AND lease_until <= statement_timestamp()
                         AND NOT provider_reserved) AS expired_unreserved,
       count(*) FILTER (WHERE state = 'running' AND lease_until <= statement_timestamp()
                         AND provider_reserved) AS expired_reserved,
       count(*) FILTER (WHERE state = 'uncertain') AS uncertain,
       count(*) FILTER (WHERE state = 'completed') AS completed,
       count(*) FILTER (WHERE fence IS NULL OR fence < 1) AS unexpected_fence
FROM ulex_generation_private.claims;

-- A7. Evaluation in-flight and ambiguous sessions. Do not reconcile in this preflight.
SELECT count(*) AS claims,
       count(*) FILTER (WHERE state = 'running' AND lease_until > statement_timestamp()) AS active,
       count(*) FILTER (WHERE state = 'running' AND lease_until <= statement_timestamp() AND NOT reserved) AS expired_unreserved,
       count(*) FILTER (WHERE state = 'running' AND lease_until <= statement_timestamp() AND reserved) AS expired_reserved,
       count(*) FILTER (WHERE state = 'uncertain') AS uncertain,
       count(*) FILTER (WHERE state = 'retryable') AS retryable,
       count(*) FILTER (WHERE state = 'completed') AS completed,
       count(*) FILTER (WHERE fence IS NULL OR fence < 1) AS unexpected_fence
FROM ulex_evaluation_private.claims;

-- A8. Bucket configuration only. Do not query storage.objects content or list filenames.
SELECT id AS bucket, public AS public_read, file_size_limit, allowed_mime_types
FROM storage.buckets WHERE id IN ('materials','payment-proofs') ORDER BY id;

-- A9. Registration aggregates only. Preserve pending and approved legacy data.
SELECT count(*) AS registrations,
       count(*) FILTER (WHERE status = 'Pending') AS pending,
       count(*) FILTER (WHERE status = 'Pending' AND nullif(btrim(payment_proof_url),'') IS NULL) AS pending_missing_proof,
       count(*) FILTER (WHERE status = 'Approved' AND assigned_class_id IS NULL) AS approved_without_class,
       count(*) FILTER (WHERE status = 'Approved' AND payment_status = 'Pending') AS approved_payment_pending
FROM public.registrations;
