# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- Main: `f3c89fba163c2f3f9c1c8252347fd9f1af516125`.
- P089–P099 are merged.
- P096–P098 completed the saved Persona lifecycle: linked Persona visibility, safe delete-impact warning, and separately confirmed DETACH LINKS while preserving copied instructions.
- P099 PR #87 merged as `f3c89fba163c2f3f9c1c8252347fd9f1af516125`.
- P099 adds multi-recipient task delegation. One task creates separate requests for selected assistants; every request still requires that recipient's own approval and uses isolated context/memory.
- P099 exact-head workflow `50633725211`: Ubuntu and Windows passed; focused UI/board/dispatcher/runtime/hub regressions ran three times per platform.
- P027–P030 actual Qt capture workflow `50633560108` passed three capture cycles, including the P071 custom-assistant task-list check.
- P034 and P067 regression runs passed on both platforms for the same P099 code head. P035 also passed.
- Several older broad Linux workflows (P037–P040) still show a separate runner dependency issue (`libEGL.so.1` missing); do not attribute those environment failures to P099.

## Current Persona behavior
- Persona remains separate from assistant identity, avatar/VRM, voice and memory.
- Built-in presets remain immutable; users copy them into their own library.
- Linked profiles resolve saved Persona instructions by stable ID; copied profile instructions remain the fallback when the record is unavailable.
- Manual instruction edits detach the library reference. UNLINK preserves visible instructions.
- Changes follow the existing restart-to-apply boundary. Do not claim live multi-session switching.

## Current multi-assistant task behavior
- The task panel supports selecting one or more recipient assistants.
- Each selected assistant receives a separate task request and an independent consent prompt.
- Recipient task contexts and private memories remain isolated.
- Partial failures are reported without discarding successful requests. Unavailable recipients are not counted as created requests.
- Selecting no recipients blocks dispatch.
- This is fan-out, not shared memory, shared conversation, or automatic synthesis of answers.

## Acceptance boundaries
- CI Qt/offscreen tests establish automated behavior, not visual acceptance on the owner's Windows PC.
- No owner-device visual acceptance, packaged-build acceptance, physical Android pairing/audio acceptance, or GPU/VRM acceptance is claimed without separate evidence.
- Keep implementation, CI verification, merge and owner-device acceptance as separate states.

## Next
- Inspect the next user-facing multi-assistant coordination gap before defining P100.
- Candidate area: a batch overview that groups independent task results and lets the user explicitly choose whether to share selected results with another assistant through a fresh consent request.
- Preserve per-recipient consent, profile-private context and explicit data sharing. Do not introduce shared memory or blanket approvals.
