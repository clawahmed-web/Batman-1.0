# BATMAN 1.0 development rules
- Target repository: clawahmed-web/Batman-1.0. Treat main as the integration baseline, but continue ordinary work on scoped development branches and preserve open PRs; never overwrite unrelated branches or modify upstream/other projects.
- Start by reading README.md, HANDOFF.md, PATCHES.md, NEXT_PATCH.md and the last patch's source/test report. Check the actual branch head. Preserve the installed app and all previous extensions.
- Store every new patch as a separately identifiable commit with source, tests, test evidence, limitations, rollback instructions, and handoff/NNN.md; update PATCHES.md, NEXT_PATCH.md and HANDOFF.md. Build cumulative ZIP installers at tested batch boundaries. Do not mark Windows tests passed without execution evidence.
- No secrets, actual API keys, personal chat data, local machine settings or proprietary Academy code in Git. Use example config. Respect upstream license; independently implement alternatives.
- Historical P021–P040 identity/profile foundation is complete in the current mainline; do not restart or duplicate it. Follow NEXT_PATCH.md and the newest accepted handoff for the next numbered patch. Maintain stable assistant IDs, separate Persona and Avatar data, scoped permissions, and independent task/memory contexts.
- Avoid unrestricted computer control; explicit consent for sensitive actions, local scoped permissions and honest results. Use test fixtures and reversible installers. Never assume previous Windows acceptance.
- Review CONTENTS_CHECKLIST.md and handoff/IMPORT-VERIFICATION.md before changing code. Maintain exact path and Git blob hash manifest, distinguish source import from Windows/live acceptance, and preserve the original archives.


## Release and roadmap priority
See ALPHA_ROADMAP.md and the verified continuation block at the top of NEXT_PATCH.md. A01–A04 are completed automation gates; A05 is implemented with restart-to-apply limits; A06 resumes the approved 200-patch feature plan. Preserve the distinction between CI, packaged-build, and owner-device acceptance. Do not start the Autonomous Self-Development Engine before the user-facing interface is complete and accepted.
- **مفيش جدول تواريخ ميت:** أي جدول مواعيد في الريبو بيتحدّث في نفس اليوم اللي يتغير فيه المعدل اللي اتحسب عليه، أو بيتشال. الجدول snapshot مش وعد.
