# BATMAN 1.0 — verified continuation (22 December 2026)

## Integrated mainline
- Latest merged patch: P173 / PR #188, merge commit 3897e717cb3512d610367d952af8e246619622f3.
- P174–P199 remain unmerged in an ordered PR stack. See the PR list below and preserve each dependency.

## Active ordered development
- P190: PR #205, qa/p190-task-history-accessibility.
- P191: PR #207, qa/p191-task-action-availability-v2.
- P192: PR #208, qa/p192-holo-panel-accessibility.
- P193: PR #209, qa/p193-profile-restart-accessibility.
- P194: PR #210, qa/p194-persona-source-accessibility.
- P195: PR #211, qa/p195-persona-library-row-accessibility.
- P196: PR #212, qa/p196-persona-search-accessibility.
- P197: PR #213, qa/p197-permission-revoke-feedback.
- P198: PR #218, qa/p198-avatar-studio-live-status-v3.
- P199: PR #219, qa/p199-first-run-setup-feedback-v3.
- P200: this branch, qa/p200-independent-assistant-sessions, stacked on P199 v3. See handoff/P200.md.
- PRs #206 and #214–#217 are superseded attempts, closed unmerged.

## P200 — independent interactive sessions
- Adds a bounded in-memory session registry with a unique ID and isolated message history per conversation.
- Requires the owning profile ID for reads, listing, writes, close and delete; cross-profile access is rejected.
- Accepts only user/assistant messages and enforces session, message-count, title and content limits.
- Eight focused tests and a dedicated Ubuntu/Windows CI workflow are included.
- This is a backend foundation only. Interactive desktop UI/provider wiring and simultaneous desktop acceptance remain future work.

## Verification and acceptance
- Latest P190–P199 branch-head workflow reruns were queued/pending at the last check. No green exact-head claim is made.
- P200 CI must also pass on its exact head before it is considered verified.
- Physical Windows GUI/screen-reader, audio, Android pairing and browser/WebGL/VRM acceptance remain separate.
- The 200-patch plan covers the entire product, not only UI.
- Autonomous Self-Development Engine remains deferred until the interface is complete and user-accepted. P200 is not the engine.
