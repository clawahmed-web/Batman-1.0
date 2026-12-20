# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- Main: `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`.
- P089–P100 are merged.
- P099 multi-recipient dispatch preserves separate recipient tickets, consent prompts and private contexts.
- P100 PR #89 merged as `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`; exact-head Ubuntu and Windows task-batch regressions passed.

## Current multi-assistant behavior
- Each recipient has a separate task request and approval.
- A multi-recipient send has one opaque batch UUID, searchable and visible in task history.
- Retry and interrupted-task resubmission retain batch lineage but require fresh approval.
- Task prompts, private assistant output and conversation content are not persisted in task-history SQLite.

## P101 — candidate, not merged
- Branch: `qa/p101-batch-overview-sharing`.
- Batch Overview groups recipients and shows independent status counts.
- Individual task rows retain their own result and status.
- SHARE RESULT requires exactly one selected recipient and a separate user confirmation.
- The share creates a new task through the normal recipient approval flow; no automatic cross-assistant forwarding.
- Audit storage records only IDs, sender/recipient, status and timestamps, never result text.
- Focused Ubuntu/Windows workflow runs all relevant tests three times. Merge only after the exact latest head passes.

## Acceptance boundaries
- CI/offscreen Qt tests verify automated behavior, not visual acceptance on the owner's Windows PC.
- No packaged-build, Android pairing/audio, GPU/VRM, or owner-device acceptance is claimed without separate evidence.
- Keep implementation, CI verification, merge and owner-device acceptance as separate states.

## Next
- Complete P101 regression validation and review.
- After P101, continue with richer batch drill-down and share revocation/expiry semantics only after verifying the current consent lifecycle supports them safely.
