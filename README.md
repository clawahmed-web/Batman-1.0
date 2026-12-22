# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). BATMAN is a separate project; do not modify upstream or mix it with Abshdy AI or other assistant projects.

## Current development state

- Latest merged patch: **P169** on `main`.
- Verified merge commit: `993acc42cf1cdde5ddc1df7a09c373f406b34f97`.
- P169 adds guarded audio-device/provider reconnect handling and truthful UI feedback when the runtime reconnect callback is missing, invalid or raises.
- Exact-head PR validation: **52/52 workflows passed**, zero failures and zero pending, including A02 Windows source, A03 Windows x64 portable packaging/clean-launch and P106 regressions.
- Dedicated P169 Ubuntu/Windows workflow passed.
- Physical microphone/speaker recovery, owner-device GUI acceptance, Android pairing and browser/WebGL VRM quality remain separate acceptance gates; CI does not prove them.
- Continue the approved 200-patch roadmap through A06, selecting each next patch from a verified source/test gap. There is no fixed, verified interface-only patch count.
- The Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and accepted.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

Extract the full portable package outside the original MARK installation and open `BATMAN.exe`. The desktop is branded BATMAN 1.0. ALFRED is the default assistant; JARVIS and other assistant profiles remain independently selectable. A provider or separately installed model is required for conversation.

The Alpha is not full product acceptance. Profile/Persona changes remain restart-to-apply; live desktop profile switching and multiple independent interactive desktop sessions are not claimed. Physical microphone/speaker, Android pairing, browser/WebGL VRM rendering and owner-device performance require separate acceptance. See [the approved roadmap](ALPHA_ROADMAP.md).

## Project rules and history

Read [AGENTS.md](AGENTS.md), [HANDOFF.md](HANDOFF.md), [PATCHES.md](PATCHES.md) and [NEXT_PATCH.md](NEXT_PATCH.md) before changing the application. See [the upstream import](handoff/UPSTREAM-IMPORT.md), [contents checklist](CONTENTS_CHECKLIST.md), [original verification](handoff/IMPORT-VERIFICATION.md) and [current status](PROJECT_STATUS.md).

Keep BATMAN, assistant identities (including ALFRED and JARVIS), Personas and Avatars separate. Sensitive actions require explicit approval. Never claim CI proves owner-device, physical audio, Android or visual VRM acceptance. The Autonomous Self-Development Engine is deferred until the user-facing interface is complete and accepted.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can choose another accent in Appearance. The default background includes a quiet Gotham skyline, with grid, hex, stars and plain alternatives.
