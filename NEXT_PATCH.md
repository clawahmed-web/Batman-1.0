# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- Main: `0ed1f06c8cc364247e178275e97e34ea5bf467da`.
- P089–P099 are merged.
- P096–P098 completed the saved Persona lifecycle: linked Persona visibility, safe delete-impact warning, and separately confirmed DETACH LINKS while preserving copied instructions.
- P099 PR #87 merged as `f3c89fba163c2f3f9c1c8252347fd9f1af516125`.
- P099 exact-head workflow `50633725211`: Ubuntu and Windows passed; focused delegation regressions ran three times per platform.
- P027–P030 actual Qt capture workflow `50633560108` passed three capture cycles after updating P071 to recognize the multi-recipient list.
- P034 and P067 regressions passed on both platforms for the P099 code head. P035 also passed.

## Current Persona behavior
- Persona remains separate from assistant identity, avatar/VRM, voice and memory.
- Built-in presets remain immutable; users copy them into their own library.
- Linked profiles resolve saved Persona instructions by stable ID; copied profile instructions remain the fallback when the record is unavailable.
- Manual instruction edits detach the library reference. UNLINK preserves visible instructions.
- Changes follow the existing restart-to-apply boundary.

## Current multi-assistant task behavior
- The task panel supports selecting one or more recipient assistants.
- Each selected assistant receives a separate task request and an independent consent prompt.
- Recipient task contexts and private memories remain isolated.
- Partial failures are reported without discarding successful requests. Unavailable recipients are not counted as created requests.
- Selecting no recipients blocks dispatch.
- P099 is fan-out, not shared memory, shared conversation, or automatic synthesis.

## P100 — in progress
- Add a stable opaque batch ID to one multi-recipient send action.
- Persist only the batch ID beside task metadata, keeping task text and model output out of SQLite.
- Show the shared batch ID on each recipient row and support history search by batch.
- Preserve independent task tickets, approvals and private contexts.
- Add an additive SQLite migration for existing databases; legacy rows keep NULL batch IDs.
- Metadata exports include batch_id and JSON export schema v2.
- PR #89: https://github.com/clawahmed-web/Batman-1.0/pull/89
- Exact-head Ubuntu/Windows CI is required before merge.

## Acceptance boundaries
- CI Qt/offscreen tests establish automated behavior, not visual acceptance on the owner's Windows PC.
- No owner-device visual acceptance, packaged-build acceptance, physical Android pairing/audio acceptance, or GPU/VRM acceptance is claimed without separate evidence.
- Keep implementation, CI verification, merge and owner-device acceptance as separate states.

## Next
- Complete P100 migration and batch-grouping validation.
- After P100, assess whether grouped results need a user-controlled, consent-gated share action. Never auto-forward one assistant's private output to another.
