# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- Current main after P098 merge: `8da5e8ac0d2da6946d38f2dc0cbf2049ac58781d`.
- P089–P098 Persona milestones are merged.
- P097: deleting a saved Persona first identifies linked assistants; their copied instructions remain a fallback.
- P098 PR #85 merged as `8da5e8ac0d2da6946d38f2dc0cbf2049ac58781d`; exact-head dedicated Ubuntu and Windows workflow passed.
- P098 adds a separately confirmed DETACH LINKS action. It clears only each selected assistant's saved Persona reference, preserves its copied instruction text, and leaves the Persona library entry intact.

## Current Persona behavior
- Persona remains separate from assistant identity, avatar/VRM, voice and memory.
- Built-in presets remain immutable; users copy them into their own library.
- Linked profiles resolve saved Persona instructions by stable ID; copied profile instructions remain the fallback when the record is unavailable.
- Manual instruction edits detach the library reference. UNLINK preserves visible instructions.
- Changes follow the existing restart-to-apply boundary. Do not claim live multi-session switching.

## P099 — candidate
- Replace the single-recipient task picker with a multi-select recipient list.
- One task submission can be sent to multiple assistants as separate task envelopes.
- Each recipient still passes through its own consent prompt and isolated task context.
- Partial failure must not cancel successful submissions to other recipients.
- No checked recipient means no dispatch.
- Exact-head Ubuntu and Windows regression suites ×3 are required before merge.
- See `handoff/P099.md`.

## Acceptance boundaries
- CI Qt/offscreen tests establish automated behavior, not visual acceptance on the owner's Windows PC.
- No owner-device visual acceptance, packaged-build acceptance, physical Android pairing/audio acceptance, or GPU/VRM acceptance is claimed without separate evidence.
- Keep implementation, CI verification, merge and owner-device acceptance as separate states.
- Four-hour focused delivery is a planning target for active workdays, not a claim of continuous unattended execution.

## Next
- Finish P099 review and exact-head Ubuntu/Windows CI.
- After P099, inspect the next user-facing multi-assistant coordination gap before selecting P100.
- Preserve explicit per-recipient consent and profile-private context.
