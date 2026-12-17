# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). Never modify upstream or other projects.

Read AGENTS.md, HANDOFF.md, PATCHES.md and NEXT_PATCH.md first. Latest prepared batch: 001–020; Windows acceptance pending. Next: 021–040, multi-assistant engine and custom names.

## Import status
Source import completed: all 35 original manifest files match their expected Git blob IDs, and handoff/020.md restored. See [CONTENTS_CHECKLIST.md](CONTENTS_CHECKLIST.md) and [import report](handoff/IMPORT-VERIFICATION.md). 46 local regression tests passed; Windows and live integration acceptance remains pending. Original local Git history is recorded but not imported. No P021 development started.


## Application baseline
The complete pinned public MARK LVIII source is in app/. See UPSTREAM_MANIFEST.json and handoff/UPSTREAM-IMPORT.md. Prior patches remain in patches/ and must be integrated and tested before claiming a finished BATMAN application.


## Alpha-first priority (owner approved)
See ALPHA_ROADMAP.md. A01 clean source package builder and fixture tests (6/6 three runs); full package/Windows launch pending. Next A02 Windows CI and actual GUI smoke. P027/P028 remain unmerged until reviewed. Preserve the 200-patch scope. See handoff/A01.md.
