# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- Current main after P097 merge: `c9ab25dc715c1e06c171256cccb930e07a0f3c6b`.
- P089–P097 Persona milestones are merged.
- P096: linked Persona name, missing-entry fallback state, and UNLINK control in Customize Assistant.
- P097 PR #84 merged as `c9ab25dc715c1e06c171256cccb930e07a0f3c6b`; exact-head Ubuntu and Windows jobs passed.
- P097 confirms which assistant profiles use a saved Persona before deleting the library entry. Existing copied instructions remain the fallback.

## Current Persona behavior
- Persona is separate from assistant identity, avatar/VRM, voice and memory.
- Built-in presets are immutable; users copy them into their own library.
- Linked profiles resolve saved Persona instructions by stable ID; copied profile instructions remain the fallback if the entry is unavailable.
- Manual instruction edits detach the library reference. UNLINK preserves visible instructions.
- Profile/persona changes follow the existing restart-to-apply boundary. Do not claim live multi-session switching.

## P098 — candidate
- Add an explicit DETACH LINKS action to the Persona Library.
- Show linked assistant names and require confirmation before detaching.
- Clear only the saved Persona reference from those profiles; preserve each profile's own copied instruction text.
- Do not delete the saved Persona, or change assistant identity, avatar, voice or memory.
- Cancellation leaves all profile links untouched.
- Exact-head Ubuntu and Windows regression suites ×3 are required before merge.
- See `handoff/P098.md`.

## Acceptance boundaries
- CI Qt/offscreen tests establish automated behavior, not visual acceptance on the owner's Windows PC.
- No owner-device visual acceptance, packaged-build acceptance, physical Android pairing/audio acceptance, or GPU/VRM acceptance is claimed without separate evidence.
- Keep implementation, CI verification, merge and owner-device acceptance as separate states.
- Four-hour focused delivery is a planning target for active workdays, not a claim of continuous unattended execution.

## Next
- Finish P098 review and exact-head Ubuntu/Windows CI.
- Inspect the next user-facing multi-assistant workflow gap before selecting P099.
- Preserve Persona, Avatar, voice, identity and memory separation.
