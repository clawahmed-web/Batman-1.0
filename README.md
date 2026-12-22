# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). BATMAN is a separate project; do not modify upstream or mix it with Abshdy AI or other assistant projects.

## Current development state

- Latest merged patch: **P167** on `main`.
- Verified main commit: `e0e8c1e260623b41373f64a69795435c21144d09`.
- P164 and P165 enforce unique assistant display names at both edit and registry-persistence boundaries.
- P166 keeps the Customize form open after rejected profile edits, preserving unsaved fields for correction.
- P167 keeps Customize open after voice or general-settings persistence failures and reports partial saves. It passed 49 exact-head GitHub Actions workflows, including the Windows x64 portable package and three clean `BATMAN.exe` launches; one unrelated workflow was cancelled and no failures remained.
- P168 is active on `qa/p168-customize-save-outcome-summary`, [PR #179](https://github.com/clawahmed-web/Batman-1.0/pull/179). It consolidates partial-save warnings, suppresses success logs on partial outcomes, catches unexpected profile/voice persistence exceptions, and defers accent persistence after voice failure to preserve Cancel rollback.
- P168 exact-head Ubuntu/Windows and compatibility workflows are queued; do not treat them as passed until they complete.
- Manual Windows GUI acceptance for P166–P168 remains outstanding.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

Extract the full portable package outside the original MARK installation and open `BATMAN.exe`. The desktop is branded BATMAN 1.0. ALFRED is the default assistant; JARVIS and other assistant profiles remain independently selectable. A provider or separately installed model is required for conversation.

The Alpha is not full product acceptance. Profile/Persona changes remain restart-to-apply; live desktop profile switching and multiple independent interactive desktop sessions are not claimed. Physical microphone/speaker, Android pairing, browser/WebGL VRM rendering and owner-device performance require separate acceptance. See [the approved roadmap](ALPHA_ROADMAP.md).

## Project rules and history

Read [AGENTS.md](AGENTS.md), [HANDOFF.md](HANDOFF.md), [PATCHES.md](PATCHES.md) and [NEXT_PATCH.md](NEXT_PATCH.md) before changing the application. See [the upstream import](handoff/UPSTREAM-IMPORT.md), [contents checklist](CONTENTS_CHECKLIST.md), [original verification](handoff/IMPORT-VERIFICATION.md) and [current status](PROJECT_STATUS.md).

Keep BATMAN, assistant identities (including ALFRED and JARVIS), Personas and Avatars separate. Sensitive actions require explicit approval. Never claim CI proves owner-device, physical audio, Android or visual VRM acceptance. The Autonomous Self-Development Engine is deferred until the user-facing interface is complete and accepted.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can choose another accent in Appearance. The default background includes a quiet Gotham skyline, with grid, hex, stars and plain alternatives.
