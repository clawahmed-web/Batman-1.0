# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- Current main after P096 merge: `2a94fd580713c65faa553e0c16e13e3a5b4f0fd8`.
- P089–P096 Persona milestones are merged.
- P096 PR #83: linked Persona name, missing-entry fallback status, and safe UNLINK control in Customize Assistant.
- P096 exact-head CI: Ubuntu and Windows passed; the focused P096/P095/P094/P093 suites ran three times per platform.
- P097 branch: `qa/p097-persona-delete-impact`.

## Current Persona behavior
- Saved Personas are user-owned reusable behavior/instruction records.
- Built-in presets remain immutable; users copy them into the library before editing.
- Persona stays independent from assistant profile identity, avatar/VRM, voice and memory.
- Linked profiles resolve the saved Persona at runtime; profile-copied instructions remain the fallback when the saved record is unavailable.
- Manual text edits in Customize Assistant detach the library reference. UNLINK preserves the exact visible instruction text.
- P096 displays the linked Persona's name and exposes missing-reference state.
- Profile/persona changes continue to follow the existing restart-to-apply boundary. Do not claim live multi-session switching.

## P097 — candidate
- Before deleting a saved Persona, show the names of assistant profiles currently linked to it.
- Explain that deletion does not delete or rewrite those assistants; their copied instruction text remains the runtime fallback.
- Cancel leaves the saved Persona and all references untouched.
- No automatic unlink or profile migration is included.
- Exact-head Ubuntu and Windows regression suites ×3 are required before merge.
- See `handoff/P097.md`.

## Acceptance boundaries
- CI Qt/offscreen tests establish automated behavior, not visual acceptance on the owner's Windows PC.
- No owner-device visual acceptance, packaged-build acceptance, physical Android pairing/audio acceptance, or actual GPU/VRM acceptance is claimed unless separately evidenced.
- Keep implementation, CI verification, merge, and owner-device acceptance as separate states.
- The four-hour focused delivery model is a planning target for active workdays, not a claim of continuous unattended execution.

## Next
- Finish P097 review and exact-head Linux/Windows CI.
- After P097, inspect the next concrete user-facing Persona workflow gap before selecting P098.
- Preserve the separation of Persona, Avatar, voice, profile identity and memory.
