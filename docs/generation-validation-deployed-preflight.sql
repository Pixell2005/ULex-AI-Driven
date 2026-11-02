-- OPTIONAL OPERATOR-ONLY READ-ONLY inspection. Do not run automatically.
-- No Student data, credentials, PDF content or questions are selected.
-- Marker absence alone is not a complete validation of the deployed contract.
WITH validator AS (
  SELECT pg_get_functiondef(to_regprocedure(
    'public.valid_semantic_review(jsonb,text,integer)')) AS body
)
SELECT body IS NOT NULL AS validator_exists,
       position('suggest|infer|clue|' in coalesce(body,'')) > 0 AS old_inference_keyword_pattern_present,
       position('overall|whole|main|' in coalesce(body,'')) > 0 AS old_main_idea_keyword_pattern_present,
       position('because|leads?' in coalesce(body,'')) > 0 AS old_cause_keyword_pattern_present,
       position('passage (directly )?(states|says)' in coalesce(body,'')) > 0 AS old_inference_style_pattern_present,
       position('PARTIAL_OR_TOO_NARROW' in coalesce(body,'')) > 0 AS status_rule_present,
       position('passage_sha256' in coalesce(body,'')) > 0 AS provenance_rule_present
FROM validator;

SELECT conname, pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = to_regclass('public.exercise_questions')
  AND conname = 'exercise_questions_semantic_review_valid';

-- Full schema definitions are needed to assess semantics, not just markers.
-- Compare validator against local 009: bounded explanations, sole supported key,
-- allowed status/type pairs, exact offsets/hash/scope, generic/privacy guards.
SELECT pg_get_functiondef(to_regprocedure(
  'public.valid_semantic_review(jsonb,text,integer)')) AS validator_definition,
       pg_get_functiondef(to_regprocedure(
  'public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text)')) AS persistence_definition;

-- If remaining 008 style gates are present, STOP before a paid Reading retest.
-- No migration is executed by this file. Plan a separate reviewed forward
-- migration only after drift is demonstrated; never edit historical 008/009.
