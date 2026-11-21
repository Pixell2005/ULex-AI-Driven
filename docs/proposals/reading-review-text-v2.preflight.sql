-- SELECT ONLY, for later approved live review. Tested on disposable PostgreSQL only.
-- Metadata only; no credentials, row identities or explanation contents returned.
SELECT p.oid::pg_catalog.regprocedure AS signature, pg_catalog.pg_get_userbyid(p.proowner) AS owner,
       p.prosecdef, p.provolatile, p.proacl, p.proconfig, pg_catalog.pg_get_functiondef(p.oid) AS definition
FROM pg_catalog.pg_proc p WHERE p.oid = pg_catalog.to_regprocedure('public.valid_semantic_review(jsonb,text,integer)');

SELECT c.conname, pg_catalog.pg_get_constraintdef(c.oid) AS definition
FROM pg_catalog.pg_constraint c WHERE c.conrelid = 'public.exercise_questions'::pg_catalog.regclass
AND pg_catalog.pg_get_constraintdef(c.oid) LIKE '%valid_semantic_review%';

SELECT p.oid::pg_catalog.regprocedure AS signature, pg_catalog.pg_get_functiondef(p.oid) AS definition
FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname IN ('public','ulex_generation_private') AND p.proname IN
('persist_generated_practice','persist_core','persist_claimed_practice');

WITH text_values AS (
 SELECT q.id AS question_id, public.valid_semantic_review(q.review_metadata,q.reading_passage,q.correct_index) AS previously_valid, v.t,
   pg_catalog.translate(v.t, U&'\0130\0131\017F\212A', 'IisK') AS security_t
 FROM public.exercise_questions q CROSS JOIN LATERAL (
   SELECT q.review_metadata->>'correct_explanation' AS t
   UNION ALL SELECT value->>'explanation' FROM pg_catalog.jsonb_array_elements(
     CASE WHEN pg_catalog.jsonb_typeof(q.review_metadata->'options')='array' THEN q.review_metadata->'options' ELSE '[]'::jsonb END)
 ) v WHERE q.skill='reading' AND q.review_metadata IS NOT NULL
), flags AS (SELECT question_id, previously_valid,
 (t ~* 'correct_index|evidence[_ -]?ids?|reason[_ -]?code|stored (correct )?answer|provider|verifier|scratchpad|chain.of.thought|hidden reasoning|reasoning steps|internal (analysis|deliberation|reasoning)|step [0-9]+|let me think|my reasoning|\m[RSPE][0-9]+\M|https?://|jwt|token|[A-Z]+_[A-Z_]+') AS old_blocked,
 (t ~* 'correct_index|evidence[_ -]?ids?|reason[_ -]?code|stored (correct )?answer|scratchpad|chain.of.thought|hidden reasoning|reasoning steps|internal (analysis|deliberation|reasoning)|step [0-9]+|let me think|my reasoning|\m[RSPE][0-9]+\M|https?://|jwt|[A-Z]+_[A-Z_]+' OR security_t ~* '(provider|verifier|model)[ \t]*(=|:(?![ \t]+(a|an|the)[ \t]+[A-Za-z]{1,18}([ -][A-Za-z]{1,18}){2,}[.!?][ \t]*$))' OR security_t ~* '(provider|verifier|model)[ _-]+(metadata|response|request|verdict|configuration)($|[^A-Za-z0-9_])' OR security_t ~* '(system|developer|internal)[ _-]+(prompt|instructions?)($|[^A-Za-z0-9_])' OR security_t ~* '(password|passwd|credential|secret|API[ _-]?key)[ \t]*[:=]' OR security_t ~* '(access[ _-]?token|refresh[ _-]?token|service[ _-]?role[ _-]?key)[ \t]*(:|=|is[ \t])' OR security_t ~* 'Authorization[ \t]*:[ \t]*(Bearer|Basic)' OR security_t ~* '(^|[^A-Za-z0-9_])token[ \t]*(=|:(?![ \t]+(a|an|the)[ \t]+[A-Za-z]{1,18}([ -][A-Za-z]{1,18}){2,}[.!?][ \t]*$))' OR security_t ~* '(^|[^A-Za-z0-9_])sk-(proj-|svcacct-)?[A-Za-z0-9_-]{16,}' OR security_t ~* '(^|[^A-Za-z0-9_])sb_secret_[A-Za-z0-9_-]{16,}' OR security_t ~* 'eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}' OR security_t ~* 'internal (provider|verifier|model) (analysis|reasoning|deliberation)' OR security_t ~* '(provider|verifier|model|token)[ \t]*:[^\r\n.!?]*(^|[^A-Za-z0-9_])(internal|private|backend|runtime|api|metadata|configuration|credential|credentials|secret|password|authentication|authorization|bearer|access|refresh|session)($|[^A-Za-z0-9_])' OR security_t ~* '(internal|private|backend|runtime|api|credential|authentication|authorization|access|refresh|session)[ _-]+(provider|verifier|model|token)[ \t]*:') AS proposed_blocked FROM text_values)
SELECT count(DISTINCT question_id) AS reviewed_questions,
 count(DISTINCT question_id) FILTER (WHERE previously_valid AND proposed_blocked AND NOT old_blocked) AS existing_valid_questions_newly_blocked,
 count(DISTINCT question_id) FILTER (WHERE old_blocked AND NOT proposed_blocked) AS questions_with_relaxed_term_match
FROM flags;
