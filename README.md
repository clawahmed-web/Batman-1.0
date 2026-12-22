## Current development state

- Latest merged patch: **P165** on `main`.
- Verified main commit: `386a376498ec685f891530a70607a02c93f8bd88`.
- P164 passed all 49 exact-head workflows and is merged.
- P165 passed all 25 exact-head workflows and is merged.
- P166 is active on `qa/p166-customize-validation-recovery`, PR #177. It keeps the Customize form open after rejected profile edits, preserving unsaved Persona/name fields for correction. Focused Ubuntu/Windows tests passed; broader exact-head compatibility checks remain in progress.
- Manual Windows GUI acceptance for P166 remains outstanding.

## Current development state

- Latest merged patch: **P164** on `main`.
- Verified main commit: `2df79340707655737df84f2a38d618a735f716ad`.
- P164 PR #175 passed all 49 exact-head workflows and is merged.
- P165 PR #176 is retargeted to `main`; it adds registry-level assistant display-name uniqueness. Focused CI passed on its prior stacked base; retargeted exact-head checks remain pending.
- P166 is active on `qa/p166-customize-validation-recovery`, stacked on P165. It keeps the Customize form open after rejected profile edits, preserving unsaved Persona/name fields for correction. CI is pending.
- Required order: P165, then P166. Do not merge either before exact-head checks pass.
# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). BATMAN is a separate project; do not modify upstream or mix it with Abshdy AI or other assistant projects.

## Current development state

- Latest merged patch: **P163** on `main`.
- Verified main commit: `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`.
- P163 exact-head CI passed all 48 pull-request workflows.
- P164 is under review on [PR #175](https://github.com/clawahmed-web/Batman-1.0/pull/175); its dedicated Ubuntu/Windows workflow passed, while one of 49 exact-head compatibility workflows was still running at the latest audit.
- P165 is stacked on P164 in [PR #176](https://github.com/clawahmed-web/Batman-1.0/pull/176); registry-level name uniqueness is implemented and its Ubuntu job passed while Windows was still running. Do not merge P165 before P164.
- The Windows x64 portable Alpha and A02 source acceptance have passed CI packaging/clean-launch gates. Owner-device installation and physical hardware acceptance remain separate.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

Extract the full portable package outside the original MARK installation and open `BATMAN.exe`. The desktop is branded BATMAN 1.0. ALFRED is the default assistant; JARVIS and other assistant profiles remain independently selectable. A provider or separately installed model is required for conversation.

The Alpha is not full product acceptance. Profile/Persona changes remain restart-to-apply; live desktop profile switching and multiple independent interactive desktop sessions are not claimed. Physical microphone/speaker, Android pairing, browser/WebGL VRM rendering and owner-device performance require separate acceptance. See [the approved roadmap](ALPHA_ROADMAP.md).

## Project rules and history

Read [AGENTS.md](AGENTS.md), [HANDOFF.md](HANDOFF.md), [PATCHES.md](PATCHES.md) and [NEXT_PATCH.md](NEXT_PATCH.md) before changing the application. See [the upstream import](handoff/UPSTREAM-IMPORT.md), [contents checklist](CONTENTS_CHECKLIST.md), [original verification](handoff/IMPORT-VERIFICATION.md) and [current status](PROJECT_STATUS.md).

Keep BATMAN, assistant identities (including ALFRED and JARVIS), Personas and Avatars separate. Sensitive actions require explicit approval. Never claim CI proves owner-device, physical audio, Android or visual VRM acceptance. The Autonomous Self-Development Engine is deferred until the user-facing interface is complete and accepted.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can choose another accent in Appearance. The default background includes a quiet Gotham skyline, with grid, hex, stars and plain alternatives.
