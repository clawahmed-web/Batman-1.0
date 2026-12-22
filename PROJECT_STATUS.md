# BATMAN 1.0 — current verified status

Date: 22 December 2026

## Mainline
- Branch: `main`
- Commit: `0a1ac86c0297d1ffbeb9be778bc29242d7b394db`
- Latest merged patch: P162
- P162 PR #173 merged; all 46 exact-head pull-request workflows passed.
- P106 PR #172 merged after all 62 exact-head pull-request workflows passed.

## Active work
- Patch: P163 — detect edits to the active assistant profile.
- Branch: `qa/p163-profile-edits-apply-restart`
- Objective: compare the full persisted Profile record against the process-frozen Profile, not only the stable assistant ID. Refresh APPLY & RESTART after profile selection and after editing the running assistant's name/Persona/reference.
- Exact-head CI is pending; do not merge until Ubuntu/Windows focused and relevant compatibility checks pass.

## Interface and acceptance
- P162 provides a confirmed graceful APPLY & RESTART path through the existing runtime shutdown and process handoff boundary.
- Persona, Avatar and assistant identity remain separate.
- Profile/Persona changes remain restart-to-apply. No live profile switching or independent simultaneous desktop chat sessions are claimed.
- Multi-recipient delegation is not shared memory, shared conversation or automatic result forwarding.
- Full end-to-end interface acceptance is not complete. The approved roadmap is 200 patches; no fixed interface-only patch count is verified.
- Owner-device Windows installation, physical audio, Android pairing, and browser/WebGL/VRM visual quality remain separate acceptance checks.
- Autonomous Self-Development Engine remains deferred until the interface is complete and accepted.

## Next
1. Complete exact-head P163 Ubuntu/Windows and compatibility CI.
2. Merge P163 only after all required checks pass.
3. Continue source/test-based interface work; keep owner-device acceptance distinct from CI.
