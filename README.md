# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). BATMAN is a separate project; do not modify upstream or mix it with Abshdy AI or other assistant projects.

## Current development state

- Avatar Studio stack in flight, unnumbered: PR #342 bundles the studio into the build, PR #343
  adds the live studio rounds, PR #344 adds camera views and profile controls. #344 is the head
  of the stack. Owner-device visual acceptance of the rendered avatar is not claimed.
- Latest merged patch: **P173** / PR #188, merge `3897e717cb3512d610367d952af8e246619622f3`; exact-head validation **34/34 passed**.
- P172 / PR #184 remains merged with **54/54** checks passed.
- P174 / PR #189: audio device panel accessibility; correct AudioDeviceOverlay ownership is asserted by focused tests, exact-head CI running.
- P175 / PR #190: Persona Library and assistant profile dialog accessibility.
- P176 / PR #191: Customize Assistant accessibility and keyboard-operated hue wheel.
- P177 / PR #192: Plugin Manager accessibility and state-aware toggles.
- P178 / PR #193: permission prompts, sensitive-action confirmation and grant manager accessibility.
- P179 / PR #194: profile-scoped memory viewer and fact-specific removal accessibility.
- P180 / PR #195: clipboard quick actions and transformation descriptions.
- The approved **200-patch roadmap covers the complete BATMAN 1.0 product**, not only the interface.
- Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance remain deferred and distinct from automated CI.
- The interface remains under development. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

Extract the full portable package outside the original MARK installation and open `BATMAN.exe`. The desktop is branded BATMAN 1.0. ALFRED is the default assistant; JARVIS and other assistant profiles remain independently selectable. A provider or separately installed model is required for conversation.

The Alpha is not full product acceptance. Profile/Persona changes remain restart-to-apply; live desktop profile switching and multiple independent interactive desktop sessions are not claimed. Physical microphone/speaker, Android pairing, browser/WebGL VRM rendering and owner-device performance require separate acceptance. See [the approved roadmap](ALPHA_ROADMAP.md).

## Project rules and history

Read [AGENTS.md](AGENTS.md), [HANDOFF.md](HANDOFF.md), [PATCHES.md](PATCHES.md) and [NEXT_PATCH.md](NEXT_PATCH.md) before changing the application. See [the upstream import](handoff/UPSTREAM-IMPORT.md), [contents checklist](CONTENTS_CHECKLIST.md), [original verification](handoff/IMPORT-VERIFICATION.md) and [current status](PROJECT_STATUS.md).

Keep BATMAN, assistant identities (including ALFRED and JARVIS), Personas and Avatars separate. Sensitive actions require explicit approval. Never claim CI proves owner-device, physical audio, Android or visual VRM acceptance. The Autonomous Self-Development Engine is deferred until the user-facing interface is complete and accepted.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can choose another accent in Appearance. The default background includes a quiet Gotham skyline, with grid, hex, stars and plain alternatives.
