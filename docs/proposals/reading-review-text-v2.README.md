# Reading V1 — narrow compatibility, offline patch review only

Shared Python source is patched on `fix/ulex-validator-hardening`; SQL is **not
deployed**. No worker was restarted or attested. Do not serve new Python against
old SQL or leave old readers serving against new SQL.

## Approved scope

Remove only the bare provider/verifier/token substring alternatives. Ordinary
lesson terminology is allowed; internal metadata/prompts, credentials, secret/JWT
formats, private URLs, reasoning and provenance/internal-ID disclosure remain
prohibited. Only `explanation` and three private constants change in the shared
Reading contract, so Generation, snapshot recovery, Evaluation, Review and History
use one policy. The prototype `.py` is an offline facade over that same function.

Retained detectors use original text. Only NEW disclosure cues use the detector
copy `İıſK → IisK`; no stored explanation/evidence/passage is rewritten. Historical
Python strip()/Unicode ID boundaries/strict integer and SQL btrim()/locale ID
boundaries/JSONB numeric equality remain in their respective layers. Five original
parity cases and their variants remain residual differences, not claimed FIXED.

## SQL artifacts

Follow-up A preserves the retained SQL predicate **exactly** as009 minus the
three bare terms, including `step [0-9]+`. It is not translated from Python's
historical `step \d+`. Actual PG18 ICU en-US probes show these digit patterns can
differ; the production17.6/libc locale has not been probed by this task.

Follow-up B permits a bounded ordinary definition after a colon: horizontal
whitespace, `a`/`an`/`the`, at least three plain ASCII content words (1–18 letters
per word; spaces/hyphens), one terminal sentence and optional trailing horizontal
space. This accepts the water-provider, scientific-model and classroom-token
examples unchanged. It is a disclosure-format exception, not semantic approval.
All independent security/provenance/reasoning checks still apply.

`=` assignments, compact labels, non-definition values, missing punctuation,
extra trailing sentences, opaque values, and internal/runtime/credential context
on either side of the label remain rejected. Short, quoted, numeric or otherwise
ambiguous definitions can still be rejected conservatively; no unrestricted
colon bypass or universal secret classifier is claimed. PDF grounding, CEFR and
Semantic Verifier remain mandatory, including UNSUPPORTED/UNCERTAIN rejection.

- `reading-review-text-v2.forward.non-deployable.sql`: new forward migration
  candidate outside supabase/migrations. It replaces exactly ONE text predicate
  in pg_get_functiondef of the ACTUAL existing function, preserving all other
  clauses. It has an unconditional NONDEPLOYABLE exception, expected production
  definition hash, single-match requirement, attribute preconditions and postchecks
  for OID/owner/ACL/security/signature/path and other pg_proc attributes.
- `reading-review-text-v2.draft.sql`: full function reference snapshot only,
  also blocked by an unconditional exception. Never deploy it over an un-compared
  production body.
- `reading-review-text-v2.preflight.sql`: SELECT-only candidate disclosure counts,
  not complete validator equivalence. Inspect deployed function bodies before
  invoking them even through SELECT.

Full deployed-body comparison is still unavailable locally. The forward candidate
must remain nondeployable until separately reviewed/approved; no migration is
installed or executed. Historical008/009/012 and core/claim/access helpers are
unchanged. Production ownership/ACL/security cannot be inferred solely from local
reconstruction, although operator-supplied summaries cover the important clauses.

## Evidence and limitations

Operator reports PostgreSQL17.6 UTF8/en_US.UTF-8,213 Reading questions,180 old-valid
metadata/33 NULL and four candidate counts0. Reported hashes use
md5(pg_get_functiondef), including validator5cf359d57116be7bd8b7141cbff051b4. Do not
infer a behavioral mismatch from PG18 formatting/hash differences. These counts
are not full Python/SQL/native-reader equivalence or future-output guarantees.
Production deletion_state NOT NULL remains residual verification: local007 has
the constraint but the supplied production summary does not establish it.

Artifacts are under `.local-tests/v1-narrow-patch-20261103/`. Disposable PG tests
execute an explicitly identified fixture COPY with its blocker removed and hash
replaced by the local fixture hash; source drafts retain both production hash and
blocker. This proves local substitution/guard/persistence behavior, not a live
deployment or PostgreSQL17.6/libc locale equivalence. Both mixed-worker directions
are tested. Mock provider PASS is not evidence of real GPT academic quality.

Structured disclosure cues can still intersect lessons about internal prompts or
credentials. No universal secret/semantic classifier is claimed. Models, provider
budgets/retries, Semantic Verifier, scoring, metadata shape, key/evidence, Result/
History and V3 language heuristic are not changed.

See `reading-v1-narrow-rollout.md`: drain every relevant reader/writer, coordinate
the paired artifact, verify loaded code and saved reads, and never blindly restore
old Python/009 after V2-only metadata exists. READY FOR PATCH REVIEW is not
deployment, migration, restart, commit or paid-test approval.
