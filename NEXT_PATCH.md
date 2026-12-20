# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- P100 merged: `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`.
- P101 merged: `b6100f5cd77a0bdd8dd226083dce4e9d76207f97` (PR #90).
- P102 merged: `cbc83e41ca0620477fe6bee17da1d2cb530ac17c` (PR #91).
- P103 merged: `8365c92885989549680230aa154bf32388089bfd` (PR #93).
- P103 exact-head workflow `50642498139`: Ubuntu and Windows passed; each ran the real runtime approval/revocation race suite and permission regressions three times.

## Multi-assistant safety invariants
- Each recipient has an independent task request and approval.
- Batch IDs group work; they do not merge contexts, memories or results.
- Result sharing is never automatic. Sender confirmation and recipient approval are both required.
- Task text, model output and conversation content are not persisted in task-history SQLite.
- A sender can revoke a share only while recipient approval is pending and the runtime still holds its ticket. Revocation cannot retract content after approval/execution.
- Share-audit rows contain metadata only and follow history retention/clear/delete semantics. Active events are preserved until terminal.
- Automatic share expiry is not implemented; do not claim otherwise.

## P103 — merged
- Approval and revocation compete for the same atomic pending permission request; exactly one may win.
- Runtime releases resolved permission-request mappings after completion.
- Real-runtime tests cover 40 synchronized approval/revocation races per invocation, duplicate revoke, and failed cancellation recovery.
- Approved/running work is not forcibly interrupted.

## P104 — in progress: queued independent consent requests
- Replace the old global single-pending-request rejection with a bounded FIFO consent queue.
- Each recipient retains a separate request ID, scope, payload callback, approval and cancellation outcome.
- Only the request currently shown in the permission banner can be approved; queued requests cannot be approved early.
- The next live request is shown after the active request is resolved. A queued request can be revoked without hiding or changing the active prompt.
- Expired queued requests fail closed when they reach the front; the queue is capped at 32 requests.
- Runtime shutdown revokes all still-pending consent requests, including queued requests, while leaving already-approved/running work unforced.
- A request is not displayed until its runtime has registered the request ID, closing the shutdown-before-registration race.
- Payloads remain in memory and are not persisted. No permission is granted by queueing.

## Acceptance boundaries
- CI/offscreen tests are automated evidence, not owner-device visual acceptance.
- Windows Alpha and portable build CI are not proof of installation or acceptance on the owner's PC.
- Keep implementation, CI verification, merge, packaged-build validation and owner-device acceptance separate.

## Next
- Complete P104 exact-head Ubuntu/Windows regression ×3.
- Review queue promotion, queued cancellation, expiry, and overflow behavior before merge.
- After P104, inspect the task panel's multi-recipient status reporting and continue with P105 only after reviewing current mainline.
