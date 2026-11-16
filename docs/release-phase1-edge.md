# ULex release phase 1 Edge provenance

The packaged Approval handler is the reviewed opaque-key staging build pinned to
`f0361a57b62cc9d24c8b449b720cd32953e67f99525c3048be9ae13a155f1de9`. The handler is pinned to staging and starts closed.
It verifies the caller with Supabase Auth and requires an active Admin and manual
payment review before using the service-role RPC client.

Use three separate Edge workspaces. Copy each function entry and its listed
shared modules byte-for-byte, placing its file from `supabase/release/` at
`supabase/config.toml` within that workspace. The gateway configuration is part
of the Approval digest. Preserve the packaged LF and CRLF bytes as recorded,
including the shared source with mixed line endings.

| Function | verify_jwt | Shared module names |
|---|---|---|
| approve-registration | true | account-validation, auth-users, registration-approval, registration-issues |
| create-teacher | true | account-validation, auth-users |
| submit-registration | false | account-validation, registration-intake, registration-submit |

Keep Registration Intake and Approval closed during verification. Compare hosted
source hashes, JWT settings, and RPC permissions against the intended target
before a deployment is approved. This release adds no SQL and does not
authorize applying any NONDEPLOYABLE artifact or repinning another project.
