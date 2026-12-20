# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- P100 merged: `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`.
- P101 merged: `b6100f5cd77a0bdd8dd226083dce4e9d76207f97` (PR #90).
- P102 merged: `cbc83e41ca0620477fe6bee17da1d2cb530ac17c` (PR #91).
- P103 merged: `8365c92885989549680230aa154bf32388089bfd` (PR #93).
- P104 merged: `cddf510c61c7528ca555fbb8655e40c9f518c4ae` (PR #94).
- P105 merged: `132447912472b9342ac981fe757c32e6d76d2796` (PR #95).

## P104 — verified
- Bounded FIFO consent queue (maximum 32); only the visible request can be approved.
- Queued requests can be cancelled independently. Expired queued requests fail closed when they reach the front.
- Runtime shutdown denies still-pending visible and queued requests; approved/running work is not forcibly interrupted.
- Requests are not displayed before runtime ID registration. Banner hide/promotion is serialized.
- Exact-head P104 workflow `50644767109` passed Ubuntu and Windows. P031 workflow `50644767133` and P069 workflow `50644767122` also passed both platforms.

## P105 — verified
- Exposes ephemeral active/queued/none consent state through permissions, runtime and board snapshots.
- The task panel labels the visible request `APPROVAL SHOWN` and waiting requests `QUEUED FOR APPROVAL`.
- Queue state is not stored in SQLite and is not restored from task history.
- Exact-head P105 workflow `50645271216` passed Ubuntu and Windows; Windows ran the Qt UI suite three times.
- P034 task-panel workflow `50645271255` passed Ubuntu and Windows.

## Multi-assistant safety invariants
- Each recipient has an independent task request and approval.
- Batch IDs group work; they do not merge contexts, memories or results.
- Result sharing is never automatic. Sender confirmation and recipient approval are both required.
- Task text, model output and conversation content are not persisted in task-history SQLite.
- A sender can revoke a share only while recipient approval is pending and the runtime still holds its ticket. Revocation cannot retract content after approval/execution.
- Share-audit rows contain metadata only and follow history retention/clear/delete semantics. Active events are preserved until terminal.
- Automatic share expiry is not implemented; do not claim otherwise.

## P106 — in progress: cancel queued approvals in one action
- Add an explicit CANCEL QUEUED action with confirmation.
- Cancel only requests still waiting in the FIFO queue; never cancel the currently displayed approval or approved/running work.
- Enforce queued-only cancellation atomically in the permission resolver to prevent a promotion race.
- Keep cancellation scoped to the current runtime and preserve independent per-recipient outcomes.

## Acceptance boundaries
- CI/offscreen tests are automated evidence, not owner-device visual acceptance.
- Windows Alpha and portable build CI are not proof of installation or acceptance on the owner's PC.
- Keep implementation, CI verification, merge, packaged-build validation and owner-device acceptance separate.

## Next
- Complete P106 exact-head Ubuntu/Windows runtime and Qt UI regressions.
- Verify bulk cancellation never withdraws the visible approval if a queued request is promoted concurrently.
- After P106, select P107 only after reviewing current mainline.
