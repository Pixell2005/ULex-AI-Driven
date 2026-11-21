# Reading V1 narrow compatibility — review runbook, not execution permission

## Prerequisites for a separately approved rollout

1. Preserve checkpoint3d227428271e76fbef4ea681229a3e9695db9036 and reviewed source
   artifact fingerprints; the uncommitted patch is not represented by HEAD alone.
   Capture old validator definition/OID/owner/ACL/security/path before any change.
2. Compare full deployed body to the ONE-predicate substitution. The expected
   production hash is md5(pg_get_functiondef) on PG17; PG18 formatting differences
   are not behavioral proof. Reconfirm hash, exactly one matching predicate,
   invoker/immutable/return/path, CHECK/core call and preserved attributes. Never
   replace persist_core or claim/authorization logic from a local migration copy.
3. Accept narrow compatibility: inherited whitespace, ID boundary and JSON type
   differences remain. Candidate counts0 on180 records do not prove complete V2
   or saved-reader compatibility. Obtain narrowly scoped aggregate/full-contract
   and saved-read evidence without exporting private Student content.
4. Verify production materials.deletion_state NOT NULL using catalog evidence.
   Local007 declares it; supplied production summaries do not. Keep UNVERIFIED
   until checked; no out-of-scope security refactor is justified by missing proof.
5. Review and separately approve a real forward migration derived from
   reading-review-text-v2.forward.non-deployable.sql. It is NOT runnable as-is.
   Do not remove its blocker until body/guards/attributes have been reviewed.
   Historical008/009/012 and all rows remain unchanged.

## Coordinated maintenance window — not performed here

1. Temporarily stop serving ALL relevant Reading writers AND readers: Generation,
   action recovery, pending/saved native task access, Evaluation, Result and
   Review/History projections, on every worker/host. Frontend button disable alone
   is insufficient. Drain in-flight requests and resolve claims safely; never
   clear reservations, create duplicate Generation or force persistence recovery.
2. Apply only approved SQL and load paired reviewed Python while paths remain
   drained. Neither new Python+old SQL nor old Python+new SQL may be served.
3. Verify SQL OID/owner/ACL/security/volatility/path and retained clauses/constraint/
   helper identity. Verify loaded Python artifact and explanation fingerprint,
   plus effective existing Singleflight settings. Disk hashes, HEAD or a fresh
   Python subprocess are not worker proof. Existing startup attestation may not
   fingerprint this function; obtain an approved runtime check if needed, never
   claim loaded-code VERIFIED without evidence.
4. Before reopening writes, perform authorized read-only recovery, saved Result
   and History checks for non-NULL reviews and genuine legacy NULL sessions.
   Preserve native anti-downgrade checks and visible errors. No paid Generation
   is required to prove this filter change; a paid smoke needs separate approval.

## Conditional rollback / forward recovery

- Before V2-only metadata exists, coordinated old-Python/old-SQL rollback may be
  considered only after compatibility checks and the same read/write drain.
- After V2-only ordinary-term reviews are stored, NO blind rollback. Old Python
  rejects snapshot/history; old SQL rejects later CHECK updates. Both hazards
  have offline evidence. Metadata.version1 does not identify text-policy version.
- Prefer a reviewed forward correction compatible with already accepted reviews,
  retaining strict structural/key/evidence/provenance/security checks. Do not
  invent a trustworthy discriminator or catch-and-accept malformed records.
- Never delete/rewrite/re-evaluate sessions or History, regenerate exercises,
  recalculate scores, change evidence, clear claims or spend API calls to make
  rollback succeed. Any compatibility reader/schema design needs separate review.

This runbook grants no production migration/write, restart, deployment, paid API,
commit, push or merge permission. V3 and existing V2/V4/V5 work remain unchanged.
