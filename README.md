## Development status — 22 December 2026
- Latest merged mainline: P173 / PR #188.
- P174–P199 remain an ordered, unmerged PR stack; exact-head CI reruns are pending.
- P200 / PR #220 adds a bounded, profile-scoped interactive assistant session registry foundation. It is not yet wired to multiple desktop chat windows or provider conversations.
- Delegated multi-assistant tasks, profile-specific memory, and independent interactive desktop sessions are distinct capabilities.
- Manual Windows GUI/screen-reader, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance remain outstanding.
- The Autonomous Self-Development Engine remains deferred until the interface is complete and explicitly accepted.

---

# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). BATMAN is a separate project; do not modify upstream or mix it with Abshdy AI or other assistant projects.

## Current development state

- Latest merged patch on `main`: **P173** / PR #188.
- Active ordered development: **P174–P199**; current top is P199 / [PR #219](https://github.com/clawahmed-web/Batman-1.0/pull/219).
- P190–P199 remain unmerged and stacked. See [PATCHES.md](PATCHES.md) and [HANDOFF.md](HANDOFF.md) for exact branch/PR state.
- Latest-head CI reruns are pending after identified test/workflow fixes. Earlier results do not certify the current heads.
- The approved **200-patch roadmap covers the complete BATMAN 1.0 product**, not only the interface.
- Multiple delegated assistant tasks are supported; multiple independent simultaneous interactive desktop sessions are not yet claimed.
- Physical Windows GUI/screen-reader, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

Extract the full portable package outside the original MARK installation and open `BATMAN.exe`. The desktop is branded BATMAN 1.0. ALFRED is the default assistant; JARVIS and other assistant profiles remain independently selectable. A provider or separately installed model is required for conversation.

The Alpha is not full product acceptance. Profile/Persona changes remain restart-to-apply; live desktop profile switching and multiple independent interactive desktop sessions are not claimed. Physical microphone/speaker, Android pairing, browser/WebGL VRM rendering and owner-device performance require separate acceptance. See [the approved roadmap](ALPHA_ROADMAP.md).

## Project rules and history

Read [AGENTS.md](AGENTS.md), [HANDOFF.md](HANDOFF.md), [PATCHES.md](PATCHES.md) and [NEXT_PATCH.md](NEXT_PATCH.md) before changing the application. See [the upstream import](handoff/UPSTREAM-IMPORT.md), [contents checklist](CONTENTS_CHECKLIST.md), [original verification](handoff/IMPORT-VERIFICATION.md) and [current status](PROJECT_STATUS.md).

Keep BATMAN, assistant identities (including ALFRED and JARVIS), Personas and Avatars separate. Sensitive actions require explicit approval. Never claim CI proves owner-device, physical audio, Android or visual VRM acceptance. The Autonomous Self-Development Engine is deferred until the user-facing interface is complete and accepted.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can choose another accent in Appearance. The default background includes a quiet Gotham skyline, with grid, hex, stars and plain alternatives.
