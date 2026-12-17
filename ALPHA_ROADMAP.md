# BATMAN 1.0 — Alpha-first roadmap (owner approved 2026-12-17)

This supersedes feature-first scheduling, not the existing 200-patch scope. Keep main only, imported application, original license, and all previous commits. No automation is enabled by this plan.

- A01: clean source packaging and checksums; separate installation/environment; test exclusions. Source packaging is not an EXE.
- A02: Windows CI, resolve dependency installation and actual GUI startup; capture actual screenshots, publish source package and logs.
- A03: standalone Windows executable/installer; test on clean Windows without MARK or Python installed, include required runtime assets and license.
- A04: test parity against pinned upstream: text conversation, local/online routing, microphone, speech, memory, scoped computer actions, avatar, existing extension compatibility, shutdown. Record each pass/fail and repair. Live credentials remain local, use fixtures for CI.
- A05: integrate P027/P028 candidates only after review and tests; six assistant choices, name/persona, separate memory and session isolation; do not enable live switching until safe.
- A06: resume advanced feature plan to P200, with regression and real performance evidence.

Release gates: three repeatable test runs per patch; actual clean Windows launch; screenshots from running GUI; real user/device voice and model tests separately; no unverified feature parity or EXE claim. Source package requires Python and internet and is explicitly not final standalone delivery. P027 candidate 1faa04581023adcbf1782c3f6d045a2876e2b2ba and P028 candidate 043c5e50f651bb5d31806b0d1b347395a13d60d9 remain unmerged. Review before integration, no force-push.
