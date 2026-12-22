## P191 — active development
- P191: selection-aware enablement and accessible guidance for task actions (cancel, retry, interrupted resubmission, result share, record delete, pending-share revoke, queued-approval cancel).
- Branch: qa/p191-task-action-availability; PR #206 stacked on P190 / PR #205. Preserve the P174–P190 dependency chain.
- Focused status-gating tests and Ubuntu/Windows three-repeat CI are committed; exact-head CI is pending.
- UI gating is not a security boundary: existing handlers retain their final validation and confirmation requirements.

## P190 — predecessor
- P190 adds accessible text and descriptions for dynamic task batches, task-history rows and result-sharing audit entries.
- PR #205 remains open and stacked on P189 / PR #204. Its exact-head workflows are queued; no pass is claimed.
- Metadata excludes task instructions and result contents.

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). BATMAN is a separate project; do not modify upstream or mix it with Abshdy AI or other assistant projects.

## Current development state

- Latest merged patch: **P173** / PR #188; exact-head validation **34/34 passed**.
- P174–P181: PRs #189–#196; P182–P186: PRs #197–#201.
- P187 / PR #202: keyboard accessibility for icon actions, routines, tasks and application tiles.
- P188 / PR #203: first-run setup accessibility; exact-head CI pending.
- P189: content, quiz, camera/video and runtime recovery accessibility; stacked on P188.
- The approved **200-patch roadmap covers the complete BATMAN 1.0 product**, not only the interface.
- Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance remain deferred and distinct from CI.
- The interface remains under development. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

Extract the full portable package outside the original MARK installation and open `BATMAN.exe`. The desktop is branded BATMAN 1.0. ALFRED is the default assistant; JARVIS and other assistant profiles remain independently selectable. A provider or separately installed model is required for conversation.

The Alpha is not full product acceptance. Profile/Persona changes remain restart-to-apply; live desktop profile switching and multiple independent interactive desktop sessions are not claimed. Physical microphone/speaker, Android pairing, browser/WebGL VRM rendering and owner-device performance require separate acceptance. See [the approved roadmap](ALPHA_ROADMAP.md).

## Project rules and history

Read [AGENTS.md](AGENTS.md), [HANDOFF.md](HANDOFF.md), [PATCHES.md](PATCHES.md) and [NEXT_PATCH.md](NEXT_PATCH.md) before changing the application. See [the upstream import](handoff/UPSTREAM-IMPORT.md), [contents checklist](CONTENTS_CHECKLIST.md), [original verification](handoff/IMPORT-VERIFICATION.md) and [current status](PROJECT_STATUS.md).

Keep BATMAN, assistant identities (including ALFRED and JARVIS), Personas and Avatars separate. Sensitive actions require explicit approval. Never claim CI proves owner-device, physical audio, Android or visual VRM acceptance. The Autonomous Self-Development Engine is deferred until the user-facing interface is complete and accepted.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can choose another accent in Appearance. The default background includes a quiet Gotham skyline, with grid, hex, stars and plain alternatives.
