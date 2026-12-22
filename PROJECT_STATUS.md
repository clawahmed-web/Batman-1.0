# BATMAN 1.0 — current verified status

Date: 22 December 2026

## Mainline
- Branch: `main`
- Commit: `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`
- Latest merged patch: P163
- P163 PR #174 merged; all 48 exact-head pull-request workflows passed with zero failures, including dedicated Ubuntu/Windows tests, A02 Windows source Alpha, A03 portable Alpha and P027–P030 actual UI capture.

## Active work
- Patch: P164 — enforce unique assistant display names during edits.
- Branch: `qa/p164-profile-edit-name-uniqueness`
- Verified gap: `create_profile()` rejects case-insensitive duplicate display names, while `edit_profile()` previously allowed a rename to collide with another built-in or custom assistant.
- Planned correction: apply the same uniqueness rule to edits, excluding the profile being edited; reject before persistence and prove failed edits leave the registry unchanged.
- Dedicated Ubuntu/Windows workflow repeats P164, P071, P067 and P163 profile regressions three times.

## Interface and acceptance
- P162 provides confirmed graceful APPLY & RESTART through the existing runtime shutdown and process handoff.
- P163 ensures edits to the active profile's display name, Persona instructions and saved Persona reference expose the restart action; identity remains frozen until restart.
- Persona, Avatar and assistant identity remain separate.
- Profile/Persona changes remain restart-to-apply. No live profile switching or independent simultaneous desktop chat sessions are claimed.
- Multi-recipient delegation is not shared memory, shared conversation or automatic result forwarding.
- Full end-to-end interface acceptance is not complete. The approved roadmap is 200 patches; no fixed interface-only patch count is verified.
- Owner-device Windows installation, physical audio, Android pairing, and browser/WebGL/VRM visual quality remain separate acceptance checks.
- Autonomous Self-Development Engine remains deferred until the interface is complete and accepted.

## Next
1. Complete exact-head P164 Ubuntu/Windows tests and compatibility regressions.
2. Merge P164 only after all required checks pass.
3. Continue source/test-based interface work; keep owner-device acceptance distinct from CI.
