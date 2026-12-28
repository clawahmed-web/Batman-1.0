# Current patch — P208.97

Branch: `qa/p208-97-store-lock-error-classification`, stacked on P208.96 / PR #339.

## Parent validation: P208.96
Exact-head CI passed on Ubuntu and Windows for commit `fd2ea2213003c3b22d120b0b1631fd7a6494bced`, run 51539042922.
- P208.96: 4 tests per platform.
- P208.95: 6 tests per platform; Windows correctly skipped three POSIX metadata tests.
- P208.94: 2; P208.93: 4; P208.92: 4; P208.84: 15; P208.86: 6; P208.91: 4 tests per platform.
All applicable tests and compile checks passed.

## P208.97 change
- Split lock-contention error classification by platform.
- POSIX retries only EAGAIN/EWOULDBLOCK; EACCES is treated as a real permission failure and fails immediately.
- Windows treats EACCES and Windows lock/sharing violation codes 33/36 as ordinary contention.
- Unrelated Windows I/O failures remain immediate fail-closed errors.
- Added five focused unit tests for POSIX permission denial, POSIX would-block, Windows access-denied contention, Windows lock violation and unrelated Windows I/O errors.
- Added a dedicated Ubuntu/Windows workflow with every regression group in a separate step.

## Boundaries
No new capabilities, resource mutations, Windows file access, ACL claims, or network-filesystem guarantees. P208.97 CI is pending.
# BATMAN 1.0 — current handoff (20 December 2026)

## Verified mainline
- P100 merged: `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`.
- P101 merged: `b6100f5cd77a0bdd8dd226083dce4e9d76207f97` (PR #90).
- P102 merged: `cbc83e41ca0620477fe6bee17da1d2cb530ac17c` (PR #91).
- P103 merged: `8365c92885989549680230aa154bf32388089bfd` (PR #93).
- P104 merged: `cddf510c61c7528ca555fbb8655e40c9f518c4ae` (PR #94).

## P104 — verified
- Exact-head workflow `50644767109` passed on Ubuntu and Windows. P030, P031, P032, P034 task-board and P103 runtime regressions each ran three repetitions per platform.
- P031 agent communication hub workflow `50644767133` passed on Ubuntu and Windows.
- P069 cross-assistant concurrency workflow `50644767122` passed on Ubuntu and Windows.
- Consent requests now use a bounded FIFO queue (maximum 32). Only the visible request can be approved; queued requests can be cancelled independently.
- Requests are not displayed until the runtime has registered their IDs. Runtime shutdown denies its still-pending visible and queued requests, while approved/running work is not forcibly interrupted.
- Queue promotion and banner hiding are serialized. Expired queued requests fail closed when they reach the front.
- Task/result content remains in memory and is not added to SQLite. Queue state is not persisted.

## Multi-assistant safety invariants
- Each recipient has an independent task request and approval.
- Batch IDs group work; they do not merge contexts, memories or results.
- Result sharing is never automatic. Sender confirmation and recipient approval are both required.
- Task text, model output and conversation content are not persisted in task-history SQLite.
- A sender can revoke a share only while recipient approval is pending and the runtime still holds its ticket. Revocation cannot retract content after approval/execution.
- Share-audit rows contain metadata only and follow history retention/clear/delete semantics. Active events are preserved until terminal.
- Automatic share expiry is not implemented; do not claim otherwise.

## P105 — in progress: approval queue visibility
- Show which task currently owns the visible consent banner and which tasks are waiting in the FIFO queue.
- Keep queue position/state ephemeral; do not persist it as task history or infer approval from a queued state.
- Preserve independent request IDs, consent decisions and cancellation behavior.
- Add runtime/board/UI tests for active-to-queued promotion and queue cancellation.

## Acceptance boundaries
- CI/offscreen tests are automated evidence, not owner-device visual acceptance.
- Windows Alpha and portable build CI are not proof of installation or acceptance on the owner's PC.
- Keep implementation, CI verification, merge, packaged-build validation and owner-device acceptance separate.

## Next
- Complete P105 exact-head Ubuntu/Windows UI and runtime regressions.
- Verify the task list clearly distinguishes the visible approval from queued requests.
- After P105, select P106 only after reviewing current mainline and the next real user-facing gap.


## Current continuation — 20 December 2026
- P111 responsive BATMAN header is merged on main (PR #101, exact-head Ubuntu/Windows checks passed).
- P112 makes Alfred the default assistant and defines the Batman user/assistant role boundary; merged on main (PR #102, focused Ubuntu/Windows tests passed three times).
- P113 is open as PR #103. It adds the live Microsoft Edge multilingual voice catalogue, a British English voice default and PCM synthesis; validate live 100+ voice/audio smoke and all profile/UI compatibility checks before merge.
- Next after P113: per-assistant pipeline voice routing and voice preview/test controls, followed by the larger BATMAN interface redesign and Persona/Avatar experience.

- P111 responsive header PR #101 remains open pending its GitHub Actions run; do not mark merged until Ubuntu and Windows checks pass.
- P112 Alfred default assistant candidate is on `qa/p112-alfred-default-identity`; validate exact-head Ubuntu/Windows tests before merge.
- P113 adds a live Microsoft Edge TTS catalogue with a British English default and multilingual voice metadata. Next: add per-assistant voice routing and a unified voice preview/test workflow; preserve the current Gemini Live, Piper, system and ElevenLabs paths.
- Then complete the full BATMAN interface redesign, including persona/avatar separation and the user-facing assistant selector.


## Latest continuation — 20 December 2026
- P111 responsive BATMAN header is merged on main (PR #101; Ubuntu/Windows CI passed).
- P112 makes Alfred the default assistant and defines the Batman user/assistant role boundary; merged on main (PR #102; focused Ubuntu/Windows tests passed three times).
- P113 is open as PR #103. It adds the live Microsoft Edge multilingual voice catalogue, a British English voice default and PCM synthesis. Validate live 100+ voice/audio smoke and all profile/UI compatibility checks before merge.
- Next after P113: per-assistant pipeline voice routing and voice preview/test controls, followed by the larger BATMAN interface redesign and Persona/Avatar experience.


## P113 continuation — 20 December 2026
- PR #103 remains open on `qa/p113-multilingual-edge-voices`; latest reviewed head before this note: `9f779562d19eec0862f11388ca16a6ee7300690e`.
- Live voice fallback now prefers Ryan while published and selects a current en-GB voice if Ryan is retired. It does not silently send a stale ID when the live catalogue has no British voice.
- Current edge-tts constructor API is used; provider dependency checks/install include `edge-tts`, `av`, and `numpy`.
- P113 Ubuntu/Windows workflow is still queued at last inspection. Do not merge until the exact current head has successful live catalogue + synthesis smoke and focused regression checks on both platforms.
- P103 and P109 workflows on that reviewed head completed successfully; unrelated P104/P105/P107/P108 and Windows portable packaging workflows were still queued/in progress. They are not P113 acceptance evidence.
- Next after P113: inspect actual provider/assistant lifecycle and implement per-assistant voice preferences only where the current runtime supports a safe, testable switch; add a real speech preview action. Keep Persona and Avatar data models separate.

## P116 — candidate in progress
- Branch: `qa/p116-rocky-persona-refinement`.
- Refines the existing Rocky Persona preset toward an inventive nonhuman engineer and collaborative problem-solver, preserving the stable `rocky-inspired` ID.
- Adds focused regression coverage for Rocky's traits and for importing/editing/saving Zero Two, Shrek, Rocky and Darwin as user-owned Personas; saved records remain separate from Avatar state.
- Validate P072 plus P067 and P089–P098 regressions before merge.
- P106 and P114 exact-head CI remain independent pending gates; do not merge this candidate ahead of its own checks.
