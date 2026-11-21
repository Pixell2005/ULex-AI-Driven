-- PREPARED ONLY. Do not execute without separate authorization for live Supabase reads.
-- Run in an authorized operator's SQL editor. Catalog SELECTs only: no application
-- rows, PDF/Storage, generation RPC, writes, migrations, or validator execution.
-- Inspect the complete deployed function, not migration filenames alone.
SELECT pg_get_functiondef(to_regprocedure('public.valid_semantic_review(jsonb,text,integer)'))
    AS deployed_validator_definition;

WITH f AS (
    SELECT pg_get_functiondef(to_regprocedure('public.valid_semantic_review(jsonb,text,integer)')) AS body
)
SELECT body IS NOT NULL AS validator_exists,
       md5(body) AS definition_fingerprint,
       position('context|sentence|phrase|used|means|refers|meaning' IN body) > 0
           AS vocabulary_008_keyword_pattern_present
FROM f;

SELECT conname, pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = to_regclass('public.exercise_questions')
  AND conname = 'exercise_questions_semantic_review_valid';

SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'exercise_questions'
  AND column_name = 'review_metadata';

SELECT pg_get_functiondef(to_regprocedure(
    'public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text)'))
    AS deployed_persistence_definition;

-- Interpretation: a missing vocabulary pattern is necessary but insufficient.
-- Compare the function body to local 009: retain bounded explanations, exact
-- passage provenance/hash/scope, sole supported key, status/type compatibility,
-- prohibited/generic-text rejection and semantic-review constraint enforcement.
-- A missing function/constraint, drift or remaining 008 vocabulary predicate
-- means the proposed vocabulary patch must NOT be activated without review.
