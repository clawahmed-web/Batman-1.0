## Verified continuation — 22 December 2026
- Latest merged patch: P173 / PR #188; merge commit `3897e717cb3512d610367d952af8e246619622f3`.
- Main currently points to `f3d4e08e668efb025b3884c23f9bf7355248a785`; the final commit removes an accidentally published unmerged P203 handoff and does not integrate later stacked PRs.
- P174–P199 are an ordered interface/accessibility stack. P200–P207 add independent interactive conversation sessions and lifecycle controls.
- P208 / PR #228 adds explicit opt-in local JSON persistence, stacked on P207. Its exact-head Ubuntu/Windows workflows are queued.
- P208.1 / PR #230 hardens snapshot validation, stacked on P208. Its exact-head Ubuntu/Windows workflows are queued.
- PR #231 reconciles the post-engine backlog to P209–P230; every item remains gated until the Self-Development Engine is implemented, tested and accepted.
- The 200-patch roadmap covers the whole product, not only the interface. The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.
- Manual Windows/Linux GUI, screen-reader, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.

---

# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). BATMAN is a separate project; do not modify upstream or mix it with Abshdy AI or other assistant projects.

## Current development state

- Latest merged patch: **P172** / PR #184, merge `dc82c57c98f9f36f3f830419c8ced603ed197e20`; exact-head validation **54/54 passed**.
- P171 remains merged: PR #182, merge `3fb47aa12937e7dc2643058e70b20694e6b08149`; 52/52 checks passed.
- P173: provider settings accessibility, clean main-based branch; focused Ubuntu/Windows CI pending.
- P174: audio device panel accessibility, stacked on P173.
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
