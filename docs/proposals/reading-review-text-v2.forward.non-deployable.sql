-- FORWARD MIGRATION CANDIDATE / NONDEPLOYABLE REVIEW DRAFT.
-- Intentionally outside supabase/migrations. No helper/core/CHECK replacement.
-- Requires full deployed-body review and coordinated Reading reader/writer drain.
BEGIN;
DO $v1_narrow$
DECLARE
    target oid := pg_catalog.to_regprocedure('public.valid_semantic_review(jsonb,text,integer)');
    prior pg_catalog.pg_proc%ROWTYPE;
    after_proc pg_catalog.pg_proc%ROWTYPE;
    definition text;
    old_predicate text := $old$IF t ~* 'correct_index|evidence[_ -]?ids?|reason[_ -]?code|stored (correct )?answer|provider|verifier|scratchpad|chain.of.thought|hidden reasoning|reasoning steps|internal (analysis|deliberation|reasoning)|step [0-9]+|let me think|my reasoning|\m[RSPE][0-9]+\M|https?://|jwt|token|[A-Z]+_[A-Z_]+'$old$;
    new_predicate text := $new$IF t ~* 'correct_index|evidence[_ -]?ids?|reason[_ -]?code|stored (correct )?answer|scratchpad|chain.of.thought|hidden reasoning|reasoning steps|internal (analysis|deliberation|reasoning)|step [0-9]+|let me think|my reasoning|\m[RSPE][0-9]+\M|https?://|jwt|[A-Z]+_[A-Z_]+' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(provider|verifier|model)[ \t]*(=|:(?![ \t]+(a|an|the)[ \t]+[A-Za-z]{1,18}([ -][A-Za-z]{1,18}){2,}[.!?][ \t]*$))' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(provider|verifier|model)[ _-]+(metadata|response|request|verdict|configuration)($|[^A-Za-z0-9_])' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(system|developer|internal)[ _-]+(prompt|instructions?)($|[^A-Za-z0-9_])' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(password|passwd|credential|secret|API[ _-]?key)[ \t]*[:=]' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(access[ _-]?token|refresh[ _-]?token|service[ _-]?role[ _-]?key)[ \t]*(:|=|is[ \t])' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* 'Authorization[ \t]*:[ \t]*(Bearer|Basic)' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(^|[^A-Za-z0-9_])token[ \t]*(=|:(?![ \t]+(a|an|the)[ \t]+[A-Za-z]{1,18}([ -][A-Za-z]{1,18}){2,}[.!?][ \t]*$))' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(^|[^A-Za-z0-9_])sk-(proj-|svcacct-)?[A-Za-z0-9_-]{16,}' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(^|[^A-Za-z0-9_])sb_secret_[A-Za-z0-9_-]{16,}' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* 'eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* 'internal (provider|verifier|model) (analysis|reasoning|deliberation)' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(provider|verifier|model|token)[ \t]*:[^\r\n.!?]*(^|[^A-Za-z0-9_])(internal|private|backend|runtime|api|metadata|configuration|credential|credentials|secret|password|authentication|authorization|bearer|access|refresh|session)($|[^A-Za-z0-9_])' OR translate(t, U&'\0130\0131\017F\212A', 'IisK') ~* '(internal|private|backend|runtime|api|credential|authentication|authorization|access|refresh|session)[ _-]+(provider|verifier|model|token)[ \t]*:'$new$;
BEGIN
    RAISE EXCEPTION 'NONDEPLOYABLE DRAFT: full deployed-body comparison and approval required';
    IF target IS NULL THEN RAISE EXCEPTION 'Existing validator required'; END IF;
    SELECT * INTO STRICT prior FROM pg_catalog.pg_proc WHERE oid=target;
    IF prior.prosecdef OR prior.provolatile<>'i' OR prior.prorettype<>'pg_catalog.bool'::pg_catalog.regtype
       OR prior.proretset OR prior.proconfig IS DISTINCT FROM ARRAY['search_path=""']::text[] THEN
        RAISE EXCEPTION 'Unexpected validator contract';
    END IF;
    definition := pg_catalog.pg_get_functiondef(target);
    IF pg_catalog.md5(definition) <> '5cf359d57116be7bd8b7141cbff051b4' THEN
        RAISE EXCEPTION 'Deployed definition changed; review required';
    END IF;
    IF (pg_catalog.length(definition)-pg_catalog.length(pg_catalog.replace(definition,old_predicate,'')))
       <> pg_catalog.length(old_predicate) THEN
        RAISE EXCEPTION 'Expected exactly one reviewed text predicate';
    END IF;
    EXECUTE pg_catalog.replace(definition,old_predicate,new_predicate);
    SELECT * INTO STRICT after_proc FROM pg_catalog.pg_proc WHERE oid=target;
    IF (prior.oid,prior.proowner,prior.proacl,prior.prosecdef,prior.provolatile,prior.proconfig,
        prior.prorettype,prior.proargtypes,prior.proargnames,prior.prolang,prior.proisstrict,
        prior.proleakproof,prior.proparallel,prior.procost,prior.prorows)
       IS DISTINCT FROM
       (after_proc.oid,after_proc.proowner,after_proc.proacl,after_proc.prosecdef,after_proc.provolatile,after_proc.proconfig,
        after_proc.prorettype,after_proc.proargtypes,after_proc.proargnames,after_proc.prolang,after_proc.proisstrict,
        after_proc.proleakproof,after_proc.proparallel,after_proc.procost,after_proc.prorows) THEN
        RAISE EXCEPTION 'Validator attributes changed unexpectedly';
    END IF;
END $v1_narrow$;
COMMIT;
