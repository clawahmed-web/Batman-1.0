# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). Never modify upstream or other projects.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

Windows CI verified three launches and clean exits of BATMAN.exe at 938eb10 with its bundled runtime. To try the portable Alpha, extract the full package outside your original MARK installation and open BATMAN.exe. The desktop is branded BATMAN 1.0 with a bat-shield emblem, matching title-bar/task-switcher icon and branded desktop shortcut icon; the active assistant profile appears separately in the header. ALFRED is the new default assistant; JARVIS and the other existing profiles remain available under their existing identities. After setup, select **LOOK → FACE → DONE** for the existing animated head. A provider or separately installed model is required for conversation.

This unsigned Alpha covers startup. Hardware compatibility, real microphone, speech, model responses, provider and dashboard behaviour are pending. Seven built-in assistant profiles are stored on disk; ALFRED is the default and JARVIS remains selectable. Live persona switching and memory isolation remain future work. See [the approved roadmap](ALPHA_ROADMAP.md).

## Development and import history

Read AGENTS.md, HANDOFF.md, PATCHES.md and NEXT_PATCH.md before changing the application. The complete pinned public source is in app/ with the original license, portable path changes and profile additions. See [the upstream import](handoff/UPSTREAM-IMPORT.md) and UPSTREAM_MANIFEST.json. Previous extension sources and release archives remain preserved separately. See [the contents checklist](CONTENTS_CHECKLIST.md) and [original verification](handoff/IMPORT-VERIFICATION.md). Extension integration requires separate acceptance.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can still choose a different accent colour in Appearance.
The default background now includes a quiet Gotham skyline; grid, hex, stars and plain remain selectable in Appearance.
The BATMAN header adapts to compact desktop widths while keeping assistant, task and permission controls available.
