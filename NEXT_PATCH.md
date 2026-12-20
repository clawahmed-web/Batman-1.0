# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- P100 is merged as `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`.
- P101 is merged as `b6100f5cd77a0bdd8dd226083dce4e9d76207f97` (PR #90).
- P101 adds selectable batch grouping, per-recipient status visibility, explicit user-approved result sharing, recipient re-approval, and metadata-only audit records.
- P101 exact-head CI passed on Ubuntu and Windows; actual Qt capture and Windows Alpha/portable packaging workflows passed.

## Multi-assistant safety invariants
- Each recipient has an independent task request and approval.
- Batch IDs group work; they do not merge contexts, memories or results.
- Result sharing is never automatic. Sender confirmation and recipient approval are both required.
- Task text, model output and conversation content are not persisted in task-history SQLite.
- Revocation is supported only while the share request is awaiting recipient approval; once approval/execution begins, the sender cannot retract content already delivered.
- No automatic share expiry is implemented in P102. Expiry needs a reliable scheduler and clear user-visible policy, so it remains deferred.

## P102 — candidate
- Branch: `qa/p102-share-revocation`.
- Add a separately confirmed REVOKE PENDING SHARE action.
- A successful revocation cancels the recipient's pending approval request and records `revoked` in the metadata-only audit trail.
- Revocation is blocked after the request enters running or any terminal state, and after the in-memory ticket is no longer available.
- Share-audit metadata follows history retention and clear/delete actions; active share requests are preserved until terminal.
- Ubuntu and Windows focused tests run three repetitions. Merge only after exact-head CI passes.

## Acceptance boundaries
- CI/offscreen tests are automated evidence, not owner-device visual acceptance.
- Windows Alpha and portable build CI are not proof of installation or acceptance on the owner's PC.
- Keep implementation, CI verification, merge, packaged-build validation and owner-device acceptance as separate states.

## Next
- Complete P102 exact-head regression and review.
- After P102, evaluate durable expiry only if the task runtime provides a safe scheduling and cancellation contract.
