# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). Never modify upstream or other projects.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

The portable x64 Windows Alpha has passed automated clean-launch acceptance on earlier exact heads; the current P160 A02/A03 retest is tracked separately and must pass before that result is refreshed. To try the portable Alpha, extract the full package outside your original MARK installation and open BATMAN.exe. The desktop is branded BATMAN 1.0 with a bat-shield emblem, matching title-bar/task-switcher icon and branded desktop shortcut icon; the active assistant profile appears separately in the header. ALFRED is the new default assistant; JARVIS and the other existing profiles remain available under their existing identities. After setup, select **LOOK → FACE → DONE** for the existing animated head. A provider or separately installed model is required for conversation.

This unsigned Alpha covers startup and packaging, not full product acceptance. Seven built-in assistant profiles are stored on disk; ALFRED is the default and JARVIS remains independently selectable. P029 provides assistant-scoped memory/session isolation, while P089–P098 provide a saved Persona Library and linked-Persona lifecycle. Profile/persona changes remain restart-to-apply; live interactive profile switching and multiple independent desktop sessions are not claimed. Physical microphone/speaker, Android pairing, browser/WebGL VRM rendering and owner-device performance still require separate acceptance. See [the approved roadmap](ALPHA_ROADMAP.md).

## Development and import history

Read AGENTS.md, HANDOFF.md, PATCHES.md and NEXT_PATCH.md before changing the application. The complete pinned public source is in app/ with the original license, portable path changes and profile additions. See [the upstream import](handoff/UPSTREAM-IMPORT.md) and UPSTREAM_MANIFEST.json. Previous extension sources and release archives remain preserved separately. See [the contents checklist](CONTENTS_CHECKLIST.md) and [original verification](handoff/IMPORT-VERIFICATION.md). Extension integration requires separate acceptance.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can still choose a different accent colour in Appearance.
The default background now includes a quiet Gotham skyline; grid, hex, stars and plain remain selectable in Appearance.
The BATMAN header adapts to compact desktop widths while keeping assistant, task and permission controls available.
