# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- P100 merged: `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`.
- P101 merged: `b6100f5cd77a0bdd8dd226083dce4e9d76207f97` (PR #90).
- P102 merged: `cbc83e41ca0620477fe6bee17da1d2cb530ac17c` (PR #91).
- P102 exact-head `92e2a01bef2fa2737212298d915727a150d1fbb9`: Ubuntu and Windows both passed. Each platform ran 7 UI tests, 18 board tests, and 14 SQLite-history tests three times.
- P102 regression workflows for P034–P040, P069, P099, P100, P101, P027–P030 UI capture, Windows Alpha and Windows x64 portable package/clean-launch all passed on that exact head.

## Multi-assistant safety invariants
- Each recipient has an independent task request and approval.
- Batch IDs group work; they do not merge contexts, memories or results.
- Result sharing is never automatic. Sender confirmation and recipient approval are both required.
- Task text, model output and conversation content are not persisted in task-history SQLite.
- A sender can revoke a share only while recipient approval is pending and the runtime still holds its ticket. Revocation cannot retract content after approval/execution.
- Share-audit rows contain metadata only and follow history retention/clear/delete semantics. Active events are preserved until terminal.
- Automatic share expiry is not implemented; do not claim otherwise.

## P103 — in progress: approval/revocation race safety
- Harden the real runtime approval/revocation boundary using the consent gate's atomic request resolution.
- Release resolved permission-request IDs when execution completes to avoid stale in-memory mappings.
- Add real threaded tests for simultaneous approve/revoke, duplicate revoke and failed cancellation resolution.
- Preserve the rule that approval wins OR revocation wins, never both; running work is not forcibly interrupted.
- Keep share content out of SQLite and keep sender audit separate from recipient task state.
- Do not add timer-based expiry until cancellation, restart recovery and user-visible expiry policy are reliable.

## Acceptance boundaries
- CI/offscreen tests are automated evidence, not owner-device visual acceptance.
- Windows Alpha and portable build CI are not proof of installation or acceptance on the owner's PC.
- Keep implementation, CI verification, merge, packaged-build validation and owner-device acceptance separate.

## Next
- P103: inspect and harden approval/revocation state transitions.
