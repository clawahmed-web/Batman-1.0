# BATMAN 1.0 development rules
- Target repository: clawahmed-web/Batman-1.0. Treat main as the integration baseline, but continue ordinary work on scoped development branches and preserve open PRs; never overwrite unrelated branches or modify upstream/other projects.
- Start by reading README.md, HANDOFF.md, PATCHES.md, NEXT_PATCH.md and the last patch's source/test report. Check the actual branch head. Preserve the installed app and all previous extensions.
- Store every new patch as a separately identifiable commit with source, tests, test evidence, limitations, rollback instructions, and handoff/NNN.md; update PATCHES.md, NEXT_PATCH.md and HANDOFF.md. Build cumulative ZIP installers at tested batch boundaries. Do not mark Windows tests passed without execution evidence.
- No secrets, actual API keys, personal chat data, local machine settings or proprietary Academy code in Git. Use example config. Respect upstream license; independently implement alternatives.
- Next target: 021–040 multi-assistant identity, profile manager, rename/display/self-identification, per-persona prompt, engine sharing, isolation and basic selection. Wake word support depends on installed detector. Maintain stable IDs. Multi-user isolation and task orchestration remain future acceptance milestones.
- Avoid unrestricted computer control; explicit consent for sensitive actions, local scoped permissions and honest results. Use test fixtures and reversible installers. Never assume previous Windows acceptance.
- Review CONTENTS_CHECKLIST.md and handoff/IMPORT-VERIFICATION.md before changing code. Maintain exact path and Git blob hash manifest, distinguish source import from Windows/live acceptance, and preserve the original archives.


## Alpha-first priority (owner approved)
See ALPHA_ROADMAP.md. A01 clean source package builder and fixture tests (6/6 three runs); full package/Windows launch pending. Next A02 Windows CI and actual GUI smoke. P027/P028 remain unmerged until reviewed. Preserve the 200-patch scope. See handoff/A01.md.
