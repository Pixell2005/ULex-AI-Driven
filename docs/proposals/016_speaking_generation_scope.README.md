# Speaking Generation scope coordination

**NONDEPLOYABLE.** The SQL beside this document is a review candidate outside automatic migration discovery. It has an explicit disposable-only opt-in. No staging or production execution is authorized by this checkpoint.

## Contract

- Speaking claim, provider reservation, heartbeat, save, cleanup, and Start New serialize short transactions by owner and material. The advisory lock uses a separate key space from Migration 012 action locks. The same 012 ledger retains the action UUID, token, monotonically increasing fence, lease, and reservation state. No transaction remains open while the provider runs.
- The old four public 012 RPC signatures still serve Reading, Listening, and Writing via the original private bodies. They reject Speaking. The backend must use the new Speaking RPCs. With Generation Singleflight OFF, or with the new claim RPC missing, new Speaking Generation fails before PDF download or provider dispatch. Pending and completed read routes remain available.
- A live claim returns BUSY to other requests for that scope. An expired unreserved claim can be taken over. A reserved claim that is expired or uncertain returns SCOPE_RECOVERY_REQUIRED to same-action retries, other actions, and Start New. Only a matching live fence can persist a new result. Success saves the session, question, action, and completion state atomically through the 012 core. A lost response can recover the same committed action without calling the provider.
- Start New rechecks Student, enrollment and material in SQL. It locks pending rows, keeps their transcript, receipt and score state, and marks them abandoned in one transaction. For legacy data with several pending rows, the route can identify an older resumable row. The database verifies its observed latest row before retiring the group. Retries converge on the recorded replacement action. Fresh mode retains its explicit retire-and-replace behavior. A terminal failed or operator-reconciled replacement may be superseded through a new explicit Start New. Start New itself calls no provider.
- Models, schemas, maximum four Generation calls and zero SDK retries are unchanged. STT, Evaluation 014, and saved review/score contracts are unchanged. The new lock does not coordinate STT or substitute for Evaluation Singleflight.

## Recovery and failure handling

For an uncertain scope, keep ingress for that scope closed to new attempts. Check the durable action and session first. A committed result should be recovered from the same action or the existing saved-result routes. If no result is durable, wait for lease expiry and verify the previous worker cannot resume. An authorized database operator can then call the private reconciliation routine with the exact owner, material, action and fence, and explicit worker-drained confirmation. The routine retains the tombstone, refuses a stale fence, and preserves a committed result. A fresh action requires an explicit new attempt after reconciliation. The runtime service role has no access to the private routine.

Reservation is write-ahead permission. It does not prove that a request reached the provider. Provider charges cannot be guaranteed exactly once if an acknowledgement is lost or a new attempt is explicitly started after an ambiguous upstream request.

## Offline checkpoint evidence

The baseline at `ce043adb09c33b27df43a3411a3e62eeccae0a13` reproduced two HTTP 200 responses, four mock provider calls and two pending sessions from distinct actions in two processes. The candidate returned one HTTP 200, one HTTP 409, two mock calls and one pending session in the same scope. A contender with the same action also received 409 with zero calls. An independent Student and an independent material remained usable.

PostgreSQL 17.6 Windows disposable with UTF-8 and libc `en_US.UTF-8` passed 66 checks. Cases include two independent Start New requests, legacy duplicate retirement, receipt preservation, lost acknowledgements, pre-reservation and post-reservation crashes, expiry, reconciliation, stale fence denial, effective ACLs, and A1–C2 Generation and Evaluation with Migration 014 and provider mocks. This evidence does not establish staging parity or provider quality.

The focused backend run had 146 passing tests and six failures. The same six test IDs fail on the archived parent, including five historical preservation assertions and an older Speaking Evaluation fixture with an HTTP 500. The isolated commit candidate passed 50 focused tests. The frontend passed 37 tests and TypeScript noEmit. No baseline assertions or pins were changed.

## Future staging activation

1. Keep all changes outside the target until approval. Verify PostgreSQL version, actual 012 routine bodies and owners, table/RLS state, effective grants including role inheritance, private schema exposure and dependencies on the four public routines. Keep 014/015 approvals independent.
2. Close Speaking Generation and Start New ingress and drain every old worker. Preserve the ledger and saved rows. Reconcile ambiguous scopes as appropriate and take a verified backup. In particular, the old Start New REST path must not run beside the new one.
3. Only after review, prepare an approved migration from the candidate, verify schema cache and effective ACLs, and deploy compatible workers with Generation Singleflight ON. Require zero uncoordinated legacy workers. Verify real endpoint configuration without paid calls first. Reopen ingress after the authorized smoke gate.

## Rollback

Close Speaking Generation and Start New and drain in-flight workers. Keep the scoped SQL protections, ledger, sessions and results in place during app rollback. The old application may serve saved read paths. Keep its Speaking Generation and Start New ingress closed. Removing the SQL wrappers would restore the old cross-worker defect, so it requires a separate reviewed database rollback with traffic still closed. Reconcile uncertain fences after drain. Do not remove ledger rows, reset fences or rewrite History.
