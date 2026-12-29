## P208.87 — Trusted runtime assistant identity context
Pass the process-frozen stable assistant profile ID from `core.runtime_identity.runtime_profile_id()` through MainWindow's Live action dispatch, plugin dispatch and plugin-orchestrated tool dispatch. Extend action/plugin signature introspection while preserving legacy handlers. Reject missing/invalid identity; never accept model arguments or display names as authority. No OS adapter is connected. Ten focused tests and Ubuntu/Windows CI added; exact-head validation pending. See `handoff/P208.87-trusted-action-profile-context.md`.

## P208.86 — Resource Permission Manager
Adds a distinct resource access manager overlay and Quick Drawer entry, separate from P030 data-sharing grants. Shows persistent exact-resource assistant/type/operation/identity records with per-grant revocation. One-time approvals are excluded. Invalid/stale grant rows fail closed and are preserved without rewrite. Real Qt and cross-platform CI pending. No resource adapter is connected. See handoff/P208.86-resource-permission-manager.md.

## P208.85 — OS-resource permission request broker and UI
Adds a separate FIFO human-approval broker and accessible resource permission banner. Exact request IDs, one visible prompt, 90-second expiry, bounded queue, cancellation, stale-ID protection, no-UI default-deny and execution-time re-authorization. ALWAYS ALLOW is offered only for exact-resource read/list capabilities; mutations, links and app launches are once-only. Adds thread-safe MainWindow signals and runtime binding. No OS adapters are wired yet. CI pending. See handoff/P208.85-resource-permission-ui.md.

## P208.84 — OS-resource capability policy
Introduces `core.resource_capabilities.ResourceCapabilityManager`, a dedicated default-deny policy separate from P030 cross-assistant data-sharing consent. Grants are scoped to assistant profile, resource type, operation and exact resource identity. One-time approvals expire after 90 seconds and are atomically consumed; persistent approvals are limited to exact-resource file reads and folder listing/reading. Mutations, link opens and phone-app launches are one-time only. Adds versioned atomic persistence, fail-closed corrupt-store behavior, exact revocation, and privacy-minimized audit events. This patch is policy-only: it does not yet connect UI approval or OS adapters, and path adapters must re-check for symlink/TOCTOU races. Exact code/test commit `8b2bb44ce8b5a66157a6633ccc35890376db740a` passed [run 51374861192](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51374861192) on Ubuntu and Windows: compileall plus 43 tests per platform (12 P208.84, 15 P030, 6 P031, 4 P178, 6 P197). See handoff/P208.84-resource-capability-policy.md.

## P208.83 — Parallel assistant conversation windows
Adds integration coverage for the production `MainWindow._open_assistant_conversation` path and real `AssistantConversationWindow` dialogs. Uses the real profile-scoped registry/store with temporary storage and a deterministic fake provider. Proves JARVIS/EDITH provider calls overlap, provider construction remains lazy/shared, windows/transcripts remain isolated, reopening reuses a window, and a deleted session cannot send another message. Ubuntu/Windows CI includes P202/P206/P208.1 and the P208.82/P208.81/P208.80/P208.79/P208.3/P208.10 regressions. Expanded GitHub Actions run [51370784002](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51370784002) passed on Ubuntu and Windows: 95 tests per platform across P208.83 (1), P208.82 (3), P202 (13), P206 (3), P208.1 (11), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16); compileall passed. Not a live external model or owner-device acceptance. Upstream integration risk: P208.1 / PR #230 still reports `mergeable=false` against P208 / PR #228 despite its P202/P206 test fixes and passing CI. It is five commits behind the parent branch; no force-push or merge was performed. Reconcile this history before integrating the full stack.
See handoff/P208.83-parallel-assistant-conversations.md.

## P208.82 — Conversations initialization integration
Adds real offscreen integration tests around the production `MainWindow._open_assistant_conversations` entry method. Uses the actual Qt hub, storage settings, quota managers, session store and registry under temporary roots. Covers session creation/persistence/reload, JARVIS/EDITH isolation, lazy provider construction, corrupt settings fail-closed behavior and first-run cancellation without default-root creation. Ubuntu/Windows CI includes P208.81/P208.80/P208.79/P208.3/P208.10 regressions. Corrected implementation/workflow head `5a26d5a0fb476bf781fdcae8f6c57bfac3e38094` passed Ubuntu/Windows in run 51365381640: P208.82 (3), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16) tests per platform, plus compileall. The first attempt exposed a missing CI-only psutil dependency; it was added and the corrected run passed. Not a full MainWindow startup or owner-device acceptance. See handoff/P208.82-conversations-temp-root-integration.md.

## P208.81 — Offscreen Qt recovery-review interaction harness
Added real PyQt6 offscreen interaction coverage around the production profile-removal review method. The harness exercises selection, unavailable-store messaging, No-default cancellation, confirmed retry with a fresh scan, stale journal fingerprint rejection, and the empty state. All paths use temporary config/avatar roots and controlled lifecycle dependencies. Added Ubuntu/Windows Python 3.12 CI including P208.80, P208.79, P208.77, P208.71 and P208.10 regressions. Exact-head commit `50327503e85eb4d707bbc61b1e5b477bb16cbd29` passed Ubuntu and Windows in runs 51363885792 (push) and 51363896326 (PR); the P208.58–P208.69 inherited workflow passed both platforms in run 51363896957. Five P208.81 Qt tests passed on each OS. Windows correctly skipped one P208.77 capability-dependent cleanup test because descriptor-safe `shutil.rmtree` is unavailable; fail-closed retention coverage passed. Full application startup and owner-device acceptance remain separate. See handoff/P208.81-recovery-review-qt-harness.md. See handoff/P208.81-recovery-review-qt-harness.md.

## P208.79 — Confirmed and revalidated recovery retry
Added an explicit, No-by-default recovery action for eligible pending-removal rows. Before calling the guarded lifecycle service, the UI rebuilds stores and re-scans the inventory, then compares the selected row's journal fingerprint, state, quarantine, registry and archive evidence. The lifecycle service independently rejects a journal fingerprint mismatch. Failure preserves the journal for review. Added preflight, lifecycle and GUI regressions and Ubuntu/Windows CI; exact-head validation pending. See handoff/P208.79-confirmed-recovery-retry.md.

## P208.78 — Platform-aware recovery review guidance
Added a pure read-only guidance classifier and surfaced runtime cleanup capability, recommended next step, and rationale in the pending-removal review UI. Retry guidance is blocked for unsafe journals/paths, retained registry entries, and uninspected or incomplete archive evidence. The UI remains read-only. Seven classifier tests and Ubuntu/Windows CI added; exact-head validation pending. See handoff/P208.78-recovery-review-guidance.md.

## P208.77 — Recovery retry and evidence-retention contract
Added four recovery lifecycle regressions: repeated fail-closed attempts preserve the journal and quarantine, transient filesystem cleanup errors retain all evidence, already-missing quarantine permits committed recovery completion, and successful retry is idempotent where descriptor-safe recursive cleanup exists. Added Ubuntu/Windows CI; exact-head validation pending. See handoff/P208.77-recovery-retry-contract.md.

## P208.76 — Platform-safe recursive profile cleanup
Audited `_remove_path` and gated recursive directory deletion on `shutil.rmtree.avoids_symlink_attacks`, the runtime capability indicating descriptor-relative symlink-resistant deletion. Unsupported platforms fail closed and retain recovery evidence. Single-file/symlink unlink remains supported; special entries are rejected. Four tests and Ubuntu/Windows CI added. Exact-head CI pending; see handoff/P208.76-platform-safe-cleanup.md.

## P208.75 — Recovery journal no-follow reads and quarantine path revalidation
Added shared filesystem path-safety helpers, refactored the read-only inventory to reuse them, and hardened recover_pending_cleanup with bounded descriptor reads, no-follow/fstat identity checks, parent-chain validation and quarantine-root revalidation. Five regression tests and Ubuntu/Windows CI added. Recursive shutil.rmtree remains path-based and is explicitly not claimed race-proof; see P208.76.

## P208.74 — Deterministic profile-removal path race tests
Added deterministic injected changes at journal and avatar path-chain checkpoints, including a parent-directory symlink swap between journal lstat and open. Confirms opened-file identity mismatch blocks fdopen/JSON decoding, review classification fails closed, and journal/quarantine data remains unchanged. Ubuntu/Windows regression workflow added; CI pending.

## P208.73 — Complete profile-removal path-chain validation
Added portable ancestor-chain snapshots for journal and avatar roots, rejecting symlink/non-directory ancestors and detecting identity changes during read-only inventory. Missing path suffixes are pinned in the snapshot. Six focused regression tests and Ubuntu/Windows CI added; exact-head validation pending. No recovery or data mutation.

## P208.72 — Profile-removal conversation archive evidence
Added optional profile-scoped archive-store cross-checking for pending removal journals. The read-only review now distinguishes verified schema/identity matches, missing archive records, ambiguous duplicate/foreign identities, not-initialized and unreadable evidence. Classification fails closed when evidence is unavailable or incomplete. Six focused tests and Ubuntu/Windows CI added; exact-head validation pending. No archive or journal mutation.

## P208.71 — Read-only profile-removal journal review

Added a read-only desktop review surface for pending removal journals, including registry state, validated lifecycle state, archived-ID count, quarantine status and exact safe paths. The scanner rejects malformed identities and unsafe paths without following symlinks. No destructive or recovery action is exposed. Focused tests and Ubuntu/Windows CI added; exact-head validation pending.

## P208.70 status update — 23 December 2026

P208.70 adds read-only classification of interrupted profile removal and accurate UI messaging for committed removal, retained profile, rollback-incomplete and cleanup-pending states. No automatic journal replay or cleanup is introduced. Branch: `qa/p208-70-profile-removal-ui-status`, stacked on P208.69 / PR #305. Exact-head CI is pending; owner-device GUI acceptance is not claimed.

# BATMAN 1.0 — verified continuation (23 December 2026)

## P208.69 — Profile removal transition failure integration
- Branch: `qa/p208-69-removal-transition-failure-tests`, PR #305, Draft and unmerged.
- Four integration tests use the real profile lifecycle, session registry/store, and conversation archive store.
- Verify HUD-stage failure restores the active avatar, HUD state and profile registry; cleanup failure after registry commit leaves a recoverable journal; post-commit journal publication failure preserves the prior staged journal/quarantine for operator review; rollback failure preserves a `rollback_incomplete` journal and the verified conversation archive.
- Exact code/test head `a45cd7e1bdf539a3074df93c6de8e47f494a4e54` passed [GitHub Actions run 51334957705](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51334957705) on Ubuntu and Windows. Both passed compileall and all four P208.69 tests (4/4 per OS), plus inherited profile/avatar safety suites.
- No retained VRM backup deletion or automatic recovery that guesses destructive intent was added.
- Next: P208.70 inspects the operator-facing profile-removal review UI for pre-commit and `rollback_incomplete` states, without adding automatic destructive recovery.

## P208.68 — Interrupted profile cleanup journal hardening
- Branch: `qa/p208-68-cleanup-journal-hardening`, PR #304, Draft and unmerged.
- `recover_pending_cleanup` now requires a regular non-symlink journal, strict integer schema version, exact committed state `registry_removed_cleanup_pending`, and a correctly scoped quarantine path and supported filesystem entry type.
- Five tests cover successful committed cleanup, rejection of pre-commit journal state, boolean schema rejection, journal symlink rejection, and safe removal of an owned quarantine symlink without touching its external target.
- Exact code/test head `c7bb80a2819ae56772bd2c7932cc0ee319986698` passed [GitHub Actions run 51334527024](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51334527024) on Ubuntu and Windows. Both passed compileall and all five P208.68 tests, plus inherited profile and avatar safety suites.
- No retained VRM backup archives are deleted. Cleanup remains scoped to transaction-owned active-avatar quarantine after registry commit.
- Next: P208.70 inspects the operator-facing profile-removal review UI for pre-commit and rollback_incomplete states, without automatic destructive recovery.

## P208.67 — Profile removal and retained VRM archive lifecycle integration
- Branch: `qa/p208-67-profile-avatar-archive-integration`, stacked on P208.66 / PR #302. PR #303 is Draft and unmerged.
- Adds two integration tests using the real `AssistantProfileLifecycle`, `AvatarModelStore`, VRM import/backup service, and retained archive APIs.
- Verifies custom-assistant removal preserves its owned VRM backup, lists it as belonging to a removed assistant, blocks restore while the original ID is absent, and permits restore after reactivating that same ID.
- Verifies a retained backup cannot be reassigned to another assistant and remains intact after rejection.
- Exact code/workflow head `5c3662b94d39278e77374237c9ea04bd800d3542` passed GitHub Actions run **51332780916** on Ubuntu and Windows. Both passed compileall and both P208.67 integration tests (2/2 per OS), plus inherited avatar safety suites.
- No backup deletion or cross-assistant restore was added. Owner-device acceptance remains outstanding.
- Next: P208.69 injects failures at profile-removal transitions and verifies rollback or preserved operator-review journals.

## P208.66 — Persona and VRM asset UI flow regressions
- Branch: `qa/p208-66-persona-avatar-ui-flows`, stacked on P208.65 / PR #301. PR #302 is Draft and unmerged.
- Adds seven offscreen Qt interaction tests for Persona export cancellation at selection/destination; Persona import No-default confirmation; avatar export destination cancellation; new VRM import No-default confirmation; existing VRM replacement No-default confirmation; and avatar backup restore No-default confirmation.
- Uses synthetic source files and mocked domain services. Cancel/No paths must not call import/export/restore; source files and existing profile directories remain intact.
- Exact PR code/test head `b03b265e59014f7a57024fd0ebc0329b82f37f3d` passed GitHub Actions run **51332119855** on Ubuntu and Windows. Both passed compileall and all seven P208.66 tests (7/7 per OS), plus inherited avatar safety suites.
- No destructive actions were added. Owner-device GUI and screen-reader acceptance remain outstanding.
- Next: P208.68 audits rollback and pending-cleanup recovery with real avatar backups, preserving explicit backup disposition and no-auto-delete behavior. Autonomous Self-Development Engine remains deferred until interface completion and explicit approval.

## P208.65 — Assistant Asset Review inventory-state integration tests
- Branch: `qa/p208-65-asset-inventory-state-tests`, stacked on P208.64 / PR #300. PR #301 is Draft and unmerged.
- Adds accessible status-label description and an accessible name for the introductory instructions.
- Adds six offscreen Qt tests: not-created config root remains uncreated; unavailable inventory clears stale rows while scoped actions remain available; scanner exceptions clear stale rows and explain the action boundary; symlink entries are visible but non-actionable; refresh replaces rather than appends snapshots; and inventory status accessibility metadata is present.
- Exact final PR code/test head `cccfe9c304da0ebc500fa3ed17045de7e910af90` passed GitHub Actions run **51331658662** on Ubuntu and Windows. Both runners passed compileall and all six P208.65 tests (6/6 per OS), plus inherited avatar backup safety suites.
- No generic file export, move, or delete behavior was added. Inventory remains read-only. Owner-device and screen-reader acceptance remain outstanding.
- Next: P208.66 audits Persona/avatar import/export/restore paths and cross-screen consistency; continue to defer Autonomous Self-Development Engine until interface completion and explicit approval.

## P208.64 — Assistant Asset Review accessibility and keyboard navigation
- Branch: `qa/p208-64-asset-review-accessibility`, stacked on P208.63 / PR #299. PR #300 is Draft and unmerged.
- Adds accessible names/descriptions to the review dialog, read-only inventory, Persona/avatar/archive controls, refresh and close actions.
- Defines deterministic keyboard tab order from inventory through asset actions and Close.
- Adds offscreen Qt tests for accessible names/descriptions and keyboard focus traversal.
- Exact final PR head `c1cb8e1a473c87eed293bfb1b97c46b86572cfb9` passed GitHub Actions run **51331172121** on Ubuntu and Windows. Both passed compileall and both P208.64 tests (2/2 per OS), alongside inherited safety suites.
- Owner-device and screen-reader acceptance remain outstanding; automated offscreen tests do not replace them.
- Next: P208.65 covers inventory state and refresh behavior.

## P208.63 — Retained VRM archive integrity and rollback regressions
- Branch: `qa/p208-63-vrm-archive-integrity-rollback`, stacked on P208.62 / PR #298. PR #299 is Draft and unmerged.
- Adds four isolated regression tests covering corrupted VRM bytes blocking inventory/export/restore without changing the active model; tampered SHA-256 metadata rejection; successful restore preserving both the selected historical backup and the replaced current model as separate verified backups; and cleanup after simulated atomic export publication failure.
- Extends the P208.58–P208.63 Ubuntu/Windows workflow with the new suite.
- Exact code/workflow head `e348702e4809aa64a8b4beaa09d9db0502f2c945` passed GitHub Actions run **51330377769** on Ubuntu and Windows. Both runners passed compileall and all four P208.63 tests (4/4 per OS), alongside the inherited avatar backup safety suites.
- No archive deletion, overwrite, or cross-assistant restore behavior was added. Corrupt backups remain retained for review. No owner-device GUI acceptance is claimed.
- P208.64 and P208.65 completed accessibility, keyboard-navigation and inventory-state coverage. Next: P208.67 reviews profile removal, Avatar Studio and retained archive workflows as one lifecycle. Keep Autonomous Self-Development Engine deferred until the interface is complete and explicitly approved.

## P208.62 — Retained VRM archive Qt interaction tests
- Branch: `qa/p208-62-vrm-archive-qt-interaction-tests`, stacked on P208.61 / PR #297. Draft and unmerged.
- Adds offscreen PyQt6 interaction tests for backup-selection cancellation, removed-assistant export destination cancellation, restore confirmation defaulting to No, and export-error reporting.
- Tests instantiate the actual `ProfileAssetReviewDialog`; archive services are controlled so tests do not modify real retained backups.
- CI installs PyQt6 and the Linux Qt runtime libraries, then runs the suite on Ubuntu and Windows.
- Final PR head `3de8114d6df1ed85eaf0e3bfcc801c666abfeefb` passed GitHub Actions run **51329891958** on Ubuntu and Windows. Automated offscreen interactions are not owner-device GUI acceptance.
- Next: P208.63 strengthens archive integrity and rollback behavior.

## P208.60 — Independent retained VRM archive inventory and export
- Branch: `qa/p208-60-independent-vrm-archive-export`, stacked on P208.59 / PR #295. Draft and unmerged.
- Adds `core.avatar_backup_archive` to enumerate integrity-checked backups under `.backups/<original_profile_id>/<backup_id>`, including backups whose assistant no longer exists in the active profile registry.
- Inventory requires the caller to supply the current active profile IDs and reports `profile_active`; it never changes the original `profile_id` ownership.
- Adds single-file ZIP export containing only `manifest.json`, `metadata.json`, and `avatar.vrm`. The manifest preserves original assistant ID, backup ID, content SHA-256, byte size, and timestamps.
- Export validates VRM and metadata integrity, rejects symlinked storage/destination paths, uses fixed archive member names, and publishes with no-clobber hard-link semantics. Existing destination files are never overwritten.
- Adds same-owner restore wrapper: the original assistant identity must be active again before restore. The existing restore service enforces profile allowlisting and metadata ownership; cross-assistant restore is rejected.
- Adds eight focused tests for orphaned inventory, active status, empty non-mutating inventory, export integrity/ownership, no-overwrite behavior, symlink rejection, same-owner reactivation restore, and symlinked archive owner rejection.
- Ubuntu/Windows CI now includes P208.60 tests. Exact head `6d330c079d321509fa46952f6817df3f19821694` passed Ubuntu and Windows in GitHub Actions run 51328210409, including compileall and P208.58–P208.59 regression suites. No local test execution or owner-device GUI acceptance is claimed. This is a backend capability; P208.61 adds the UI.
- Next: P208.61 adds an archive review/export surface in the app, with explicit original-owner labeling and no permanent-delete action. Keep backups recoverable by default.

## P208.59 — Safe VRM backup disposition during assistant removal
- Branch: `qa/p208-59-vrm-backup-profile-removal-guard`, stacked on P208.58 / PR #294. PR #295 is Draft and unmerged.
- Extends assistant-removal inventory to report whether `.backups/<profile_id>` exists, its owned byte count, and its exact path.
- Adds VRM backup directories to the mandatory `backups_disposed` gate, while keeping them separate from conversation recovery snapshots. Only conversation snapshots are parsed as session JSON.
- A negative disposition result blocks removal before conversation archival, session deletion, avatar staging, or profile-registry mutation.
- VRM backup containers and descendants are checked without following symlinks. Symlinked or non-directory profile backup entries and unsafe descendants fail closed.
- The profile-removal transaction does not move VRM backups into active-avatar quarantine and never deletes retained VRM backups. A positive callback is the caller's explicit disposition confirmation; retained-in-place backup bytes remain untouched after profile removal.
- Adds regression coverage for inventory, mandatory refusal, retained backup survival, malformed non-directory entries, and symlink escape.
- CI initially exposed two defects: VRM backup directories were mistakenly fed into conversation snapshot JSON parsing, and a file in place of the per-profile backup directory was not rejected at the container boundary. Both were corrected.
- Exact final code/test head `004266a74d73376857f1d4513661a78db307819d` passed the dedicated Ubuntu and Windows jobs in GitHub Actions run **51327520292**. Compileall and P208.58/P208.57/P208.56/AvatarModelStore/profile-lifecycle suites all passed on both runners. No local test execution or owner-device GUI acceptance is claimed.
- Next: P208.60 adds a profile-independent inventory/export path for retained VRM backups after assistant removal. Preserve original ownership metadata, block cross-assistant restore, and require explicit confirmation before permanent deletion. No automatic cleanup.

## P208.58 — Safe legacy AvatarModelStore API (active)
- Branch: `qa/p208-58-safe-legacy-avatar-api`, stacked on P208.57 / PR #293; this patch remains unmerged and must not be retargeted directly to main.
- Closes the legacy destructive compatibility gap: `AvatarModelStore.save()` delegates to the transactional P208.56 importer and retains each valid replaced model in a unique profile-scoped backup; `delete()` archives rather than permanently removes the active model.
- Unsafe/corrupt active models block replacement. Deleting an absent model is a no-op and preserves existing backups. Compatibility return shapes are retained.
- Adds five focused regressions and a dedicated Ubuntu/Windows workflow covering P208.58, P208.57, P208.56, and AvatarModelStore tests.
- Exact-head CI run 51325979743 passed on Ubuntu and Windows; no local execution or owner-device GUI acceptance is claimed.
- Next: P208.59 protects retained VRM backups during profile removal; P208.60 adds an independent archive inventory/export path. Autonomous Self-Development Engine remains deferred until interface completion and owner acceptance.


## P208.57 — Avatar Studio safe model lifecycle (active)
- Branch: qa/p208-57-avatar-creator-safe-lifecycle, stacked on P208.56 / PR #292; PR #293 is Draft and unmerged.
- Source audit found Avatar Studio still used AvatarModelStore.save() and delete(), bypassing P208.56's transactional backup flow.
- Adds archive_avatar_model(): validates the active model, moves it to a unique per-profile backup, clears HUD selection, and rolls back if the HUD update fails.
- Migrates Avatar Studio IMPORT VRM to import_vrm_model() with explicit No-default import/replacement confirmation. Migrates REMOVE VRM to reversible archive, not permanent deletion. Adds RESTORE BACKUP directly in Avatar Studio for the selected assistant, with a verified backup picker and No-default confirmation.
- Adds five focused lifecycle/UI tests and Ubuntu/Windows CI, plus Avatar Creator dialog and P208.56 regressions. Exact-head CI is pending; no owner-device GUI acceptance is claimed.
- Next: P208.58 hardens the legacy save/delete compatibility API; then audit custom-profile removal for orphaned VRM backup directories.


## P208.56 — transactional VRM import and backup restore (active)
- Branch: `qa/p208-56-safe-vrm-import-restore`, stacked on P208.55 / PR #291. PR #291 remains open, draft and unmerged; PR #292 is also open, draft and unmerged, with all nine exact-head check runs green. This child is kept separate from `main`.
- Adds `core.avatar_model_restore`: one-file VRM import with bounded regular-file input, symlink/path checks, GLB/VRM validation, staged writes, metadata/hash verification and per-assistant storage isolation.
- Replacing an existing avatar requires explicit opt-in. The old model is moved into a unique retained backup; no existing backup is overwritten or deleted. Publication failure attempts to restore the prior directory.
- Adds verified backup listing and selected-backup restore. A restore preserves the selected backup and retains the current model as another backup. Cross-profile IDs, malformed/tampered metadata, unsafe paths and symlinked backup entries fail closed.
- Assistant Asset Review adds IMPORT VRM MODEL FOR ASSISTANT and RESTORE AVATAR MODEL BACKUP. Both require explicit confirmation defaulting to No; replacement and restore explain that current data remains recoverable.
- Adds 13 domain tests and one UI wiring test. Exact code/documentation head `051d9bf6d637f5fd804f4b41f990d1eea2717399` passed P208.56 (14 total), AvatarModelStore, P208.54 (20), P208.55 (18), P208.53 (5) and compileall on Ubuntu and Windows (run 51306054851; inherited workflows 51306054978, 51306054979 and 51306055134). All nine exact-head PR check runs are green. No owner-device GUI acceptance is claimed.
- P208.58 closes the legacy save/delete destructive behavior: save retains unique backups and delete archives the active model.
- Next: run exact-head Ubuntu/Windows CI, fix any failures, then inspect all legacy avatar model save/delete call sites and migrate them only after a separately tested safe lifecycle. Keep Autonomous Self-Development Engine deferred until interface completion and explicit owner acceptance.


## Integration baseline and active stack
- `main` latest merged source patch: P173 / PR #188 (`3897e717cb3512d610367d952af8e246619622f3`). Current main HEAD `19418052013f87eefbd8f20e3b82ae92ec49d635` is a documentation-only P208.45 handoff commit; P208.43–P208.45 source implementations remain in the unmerged stacked PR chain.
- P208.52 is active on `qa/p208-52-unified-storage-audit-summary` / PR #288, stacked on P208.51 / PR #287. Its six focused tests and inherited memory/storage regression workflow passed on code head `7906fdffa802bb9b61910d323e18741881634c18` (run 51295277199). The PR remains draft and unmerged.
- P208.53 is active on `qa/p208-53-profile-asset-review` / PR #289, stacked on P208.52. Its read-only item-level review is the base for P208.54; all seven exact-head PR workflows passed on `a019d951ba5a0ec248176ddab23c4ea6fd850987`.
- P208.54 is active on `qa/p208-54-safe-profile-asset-export` / PR #290, stacked on P208.53 / PR #289. It adds explicit, no-overwrite export for one saved Persona and one validated per-assistant VRM model. Exact PR-head `1d47f592110973d12b1459617f0e06bd95b240d8` passed P208.54 Ubuntu/Windows (run 51301813987) and P208.53 Ubuntu (run 51301813874). The preceding code-head run passed 20 P208.54 + 5 P208.53 + 5 P208.46 + 6 P208.47 tests and compileall on both operating systems (run 51301302318). Generic profile/config/credential export and all delete/move actions remain disabled. No owner-device GUI acceptance is claimed.
- P208.55 is active on `qa/p208-55-persona-import-restore` / PR #291, stacked on P208.54 / PR #290. It restores one versioned Persona export without overwriting existing records, preserving stable identity and source-preset provenance. Code-bearing head `883e5a2124ca4095727a2c8002ec9f31b84a001f` passed 18 P208.55, 9 P089, 20 P208.54 and 5 P208.53 tests plus compileall on Ubuntu and Windows (run 51302935671). PR #291 documentation head `ed95adcd6ea97289904e503275749435959d6947` then passed P208.55 (51303957553), P208.54 (51303957592) and P208.53 (51303957758) PR workflows; push run 51303950681 also passed. Later changes are documentation-only; no owner-device GUI acceptance is claimed.
- Preserve the stack; do not merge children before parents or retarget the stack directly to main.

## Verified interface boundary
- The approved P001–P200 roadmap covers the whole product, not an interface-only patch count. There is no verified fixed number of interface patches remaining.
- P174–P199 add broad accessibility/feedback coverage; P200–P207 build independent interactive sessions and conversation management; P208 continues storage and retention safeguards.
- P200 session registry and P201 provider routing are foundations; P202 adds multiple modeless conversation windows. Profile/Persona changes remain restart-to-apply, and owner-device GUI acceptance is still outstanding.
- The interface is not accepted as complete. Autonomous Self-Development Engine remains deferred until code-level interface requirements and owner acceptance are complete.

## Acceptance boundaries
- Keep CI, Windows portable build, owner-device Windows GUI, physical microphone/speaker, Android pairing and browser/WebGL/VRM visual acceptance separate.
- Never infer real-device acceptance from Ubuntu/Windows automated tests.
- Keep BATMAN independent from Abshdy AI and Mark LVIII; keep assistant identity, Persona and Avatar data separate.


## P208.54 — safe per-item assistant asset export
- Branch: `qa/p208-54-safe-profile-asset-export`, stacked on P208.53 / PR #289.
- Adds explicit export for exactly one saved Persona as versioned `batman.saved-persona.v1` JSON, using the Persona domain API and a strict field allowlist.
- Adds export for exactly one assistant's VRM model through `AvatarModelStore`; validates VRM bytes, profile ownership, metadata size and SHA-256 before publishing.
- Both actions require an absolute path in an existing folder, correct extension, no symlink components, destination outside managed config storage, and atomic no-replace publication. Existing files are never overwritten; originals remain in place.
- Assistant Asset Review exposes two domain-scoped export actions. Generic profile/config/credential/appearance/accessory export, move, delete and import remain unavailable.
- Adds 20 focused tests covering schema, identifiers, owner checks, integrity, malformed VRM, symlinks, no-overwrite, managed-root boundaries and UI wiring.
- Dedicated Ubuntu/Windows workflow compiles app/tests and runs P208.54 plus P208.53/P208.46/P208.47 regressions. An earlier 16-test P208.54 run passed on both operating systems; expanded 20-test exact-head run is pending.
- No Windows owner-device GUI or user acceptance is claimed.
- Next: design a separate VRM import/restore transaction with staging, validation, backup and rollback. Do not reuse AvatarModelStore's current destructive replace behavior.


## P208.55 — safe saved Persona import and restore
- Branch: `qa/p208-55-persona-import-restore`, stacked on P208.54 / PR #290; PR #291 remains draft and unmerged.
- Adds strict import of the versioned `batman.saved-persona.v1` JSON emitted by P208.54. Preserves the stable Persona ID and source-preset provenance.
- The domain API rejects duplicate IDs/names and full libraries before writing; no existing Persona is overwritten. Optional ID/name overrides must be explicit.
- Rejects duplicate JSON keys, unsupported schemas, unknown fields, malformed data, invalid IDs/provenance, oversized files, non-regular files and symlinked paths.
- Adds an import action with a second confirmation defaulting to No. The source export file remains unchanged; no profile or Avatar state is automatically edited.
- Adds 18 focused tests, including refusal of a symlinked Persona library store and a maximum-length Unicode Persona round trip. The import bound is 24 KiB so every schema-valid Persona emitted by P208.54 can be restored.
- Exact code head `883e5a2124ca4095727a2c8002ec9f31b84a001f` passed P208.55 (18), P089 (9), P208.54 (20) and P208.53 (5) tests plus compileall on Ubuntu and Windows (run 51302935671). The later documentation-only commits are being revalidated.
- No owner-device GUI acceptance is claimed.
- Next: a separate VRM import/restore transaction with staging, validation, backup and rollback. Do not reuse AvatarModelStore's current destructive replace behavior without a new transaction.

---

# P208.48 — memory retention without silent deletion
- Branch: `qa/p208-48-memory-retention-no-silent-trim`, stacked on P208.47 / PR #283.
- Replaces oldest-entry trimming at the 200,000-character guard with a non-destructive capacity refusal. The existing memory file is preserved byte-for-byte when a write is rejected.
- Removes silent truncation of saved facts at 380 characters and removes automatic pruning of session summaries to the newest three entries.
- Session summaries use the same capacity guard; failed shutdown-summary writes restore the captured session log for retry.
- The save-memory tool now returns an explicit `not_saved` response and user-visible reason on capacity refusal.
- Adds seventeen focused tests and extends the inherited P208.47 workflow for P208.48, P208.47, P208.46 and P179 regressions.
- Exact-head CI pending. Memory export, configurable memory quota and full review/delete controls remain follow-up work.


# P208.28 continuation documentation reconciliation

- Reconciles the current continuation state across README.md, PATCHES.md, PROJECT_STATUS.md, HANDOFF.md and NEXT_PATCH.md.
- Records the actual integration baseline separately from the newer unmerged development stack.
- Adds a regression test and focused Ubuntu documentation-consistency workflow.
- Does not merge, retarget, rewrite or otherwise alter the P208.27 / PR #260 history.
- Validation is pending on the exact P208.28 head; no test pass is claimed.

## P208.27 — CI documentation-trigger isolation
- Branch: `qa/p208-27-ci-doc-trigger-scope`; PR #260 (Draft).
- Exact head: `7bbd976ace114b069df7f8b5a09bb33e743341c6`; stacked on P208.26 / PR #259.
- Removed shared `PATCHES.md`, `NEXT_PATCH.md`, `HANDOFF.md` and `PROJECT_STATUS.md` path filters from 24 unrelated P133–P156/P106 workflows while retaining their runtime/test/workflow triggers.
- Added a focused audit for shared-document trigger isolation and duplicate push/PR execution.
- Exact-head snapshot: 24 workflow runs queued; no success is claimed.

## P208.5 — manual recovery-backup cleanup (22 December 2026)
- Manage Storage lists active conversations, external recovery snapshots and legacy same-folder recovery copies by assistant and size. Verified legacy duplicates remain visible until the user explicitly removes them.
- Users must explicitly select backup files and confirm permanent removal. The confirmation warns that deleting a recovery backup removes that profile's last local fallback copy.
- Archive-and-delete is disabled when a recovery backup file is selected; backup files can only be removed through the explicit no-backup cleanup action.
- The dialog validates the configured backup root and expected profile-hash filename before unlinking; symlinks and non-regular files are refused.
- The Conversations hub reports usage/remaining quota for live and recovery storage and pauses new sessions if either required root is full or cannot be measured; MANAGE STORAGE directs the user to explicit cleanup.
- Test matrix: 142 methods per pass, three passes per OS (426 per OS; 852 total executions across Ubuntu and Windows).

## P208.5 — recovery migration conflict and path hardening (22 December 2026)
- Session reads, writes, and profile deletion validate both live and backup roots through their quota managers before touching snapshot files; privacy tombstones are checked before backup-root inspection.
- Legacy backup migration now preserves both copies when a different but valid recovery snapshot already occupies the destination. It never overwrites a valid destination and does not repeatedly report a normal stale legacy copy as a failure.
- Added regression coverage for a backup root replaced by a symlink and for conflicting valid recovery snapshots.
- Current test matrix: 142 test methods per pass, three passes per OS (426 per OS; 852 across Ubuntu and Windows).

## P208.5 — legacy recovery backup migration (22 December 2026)
- On startup, legacy .json.bak snapshots still located beside live conversation snapshots are copied to the configured Backups root.
- Each candidate is checked for regular-file status, profile identity, snapshot schema and decoded content; destination bytes and decoded sessions are verified after copy.
- Migration is idempotent, refuses conflicting destinations, respects the Backups quota, skips profiles protected by deletion/clear markers, and never deletes the original legacy copy.
- If migration is blocked by quota, permissions or a conflict, startup warns the user while retaining source copies and allowing readable primary conversations to open.
- P208.5 regression matrix now has 142 test methods per pass, repeated three times on Ubuntu and Windows (426 per OS; 852 total executions). A conflicting destination for one assistant is counted as skipped and does not block migration of other profiles.

## P208.5 — separate recovery-backup root (22 December 2026)
- Recovery snapshots now use the user-selected Backups folder rather than placing .bak files beside live conversation snapshots. The default adapter remains backward-compatible when no separate backup root is supplied.
- The live conversation root and recovery-backup root have independent quota managers. Snapshot rotation reserves both before writing; if backup capacity is insufficient, the live snapshot and in-memory session remain unchanged.
- Recovery loads from the separate backup root when the primary snapshot is corrupt or missing. Profile deletion commits the live-root tombstone first, then removes both primary and external backup copies, preventing recovery resurrection.
- Changing the recovery-backup folder triggers a verified migration and rebuilds the session store against the new root; the old folder is retained.
- P208.5 matrix: 142 test methods per pass, repeated three times on Ubuntu and Windows (426 per OS; 852 total method executions).

- First-run storage path inspection now rejects symlinked parent components as well as a symlinked target directory; regression coverage added.
## P208.5 follow-up hardening (22 December 2026)
- Fixed P206's AST regression test: its class filter referenced the comprehension variable before binding. This was the cause of the P208.4 Ubuntu/Windows CI failure; the correction is committed on both the P208.4 base branch and the P208.5 branch.
- Protected Library folders now mark every descendant file as protected in inventory, not just the folder entry or an exact file path.
- Archive retries are idempotent when the exact same conversation and assistant metadata already exist. A different copy under the same conversation ID is never overwritten.
- P208.5 regression matrix now contains 142 test methods per pass (426 test-method executions per OS; 852 across Ubuntu and Windows). Latest exact-head runs are queued; results are not yet green.

## P208.5 manual storage review and clear-history protection
- Added a size-aware Manage Storage dialog listing active conversations across assistants, largest estimated size first, with explicit checkboxes.
- It reports measured usage against independent conversation/archive/backup quotas and supports two explicit actions: Archive & Delete Selected, or Delete Selected Without Backup.
- Pinned conversations are visibly marked and are included only when individually selected; confirmation states when pinned items are included.
- Archive failure skips that conversation in the Archive & Delete operation; it is never silently deleted without a backup.
- Clear History now offers Archive then Clear, Clear without archive, or Cancel. Archive failure blocks clearing unless the user explicitly chooses the no-backup path.

## P208.5 archive and verified migration integration
- Added a per-conversation archive store separate from active session JSON and assistant memory. Archive entries retain the assistant display name and profile ID, conversation ID, title, timestamps, pin state and full transcript.
- Archive writes use a temporary file, no-overwrite publication, quota reservation, reopen/validation, and comparison with the source session before success is returned.
- Conversation deletion now offers **Archive then delete**, **Delete without archive**, or Cancel. If archiving fails, deletion remains blocked unless the user explicitly confirms proceeding without a backup.
- Added archive search, restore with original conversation identity, Markdown export, and separately confirmed permanent archive deletion.
- Storage Settings now permits one-at-a-time location migration using the existing copy/verify/switch service. Destination free space and category quota are checked first; every copied file is size/hash verified; source is retained. Conversation migration closes old views and reloads from the new root on next open.
- Clear-history/assistant deletion archive prompts and full manual storage review remain outstanding.

## P208.5 first-run UI wiring
- Added a first-run Library Storage dialog for conversation, deleted-archive and recovery-backup folders, each with a configurable quota.
- The dialog displays measured usage and physical free space for each selected volume; quota warning threshold is configurable.
- Conversation hub now shows current conversation-library usage and remaining quota. New conversations pause when the quota is full or usage cannot be measured safely; quota can be raised from Storage Settings.
- Existing storage roots are read-only in the settings dialog until verified migration is implemented. This prevents changing the configured path while the live registry still writes to the old directory.
- Manual item-by-item Library cleanup remains outstanding. Archive-before-delete and archive-before-clear are implemented, with verified copies, explicit delete/clear-without-backup fallback, archive search/restore/export and confirmed permanent archive deletion.

## P208.5 persistent storage settings and quota hardening (22 December 2026)
- Canonical location/quota settings are in `app/core/storage_settings.py`: conversation, archive and recovery-backup roots; independent optional quotas; warning ratio; strict schema versioning; atomic replacement.
- The settings store rejects malformed/unknown schemas, symlink config files, oversized settings, and a config file located inside any managed data root.
- Live, archive and backup roots must be absolute, distinct and non-overlapping. The user may select separate folders on the same drive or different drives.
- `StorageQuotaManager` now provides per-category usage and reports reserved bytes in warning/remaining-capacity metrics. It inventories symlinks without following targets and fails closed for an unsafe library root.
- P208.5 still does not include Settings UI, archive workflows, or quota enforcement for every application writer.

# P208.5 extension — persistent storage preferences (22 December 2026)

- Added `LibraryStorageSettings` and `LibraryStorageSettingsStore` for atomic, versioned persistence of the user-selected conversation, archive, and backup directories.
- Conversation, archive, and backup roots are distinct and non-overlapping; each can have its own byte quota. Archive/backup locations and quotas remain optional until the user chooses them.
- Corrupt, unknown-version, or malformed settings fail closed rather than silently resetting storage paths.
- Added tests for round-trip persistence, missing/corrupt settings, overlapping paths, and atomic replacement.
- Still no Settings UI, folder picker, migration, or archive copy/delete flow.

## P208.5 integration follow-up (22 December 2026)
- `AssistantSessionStore` now accepts an optional `StorageQuotaManager`, rejects a store directory outside the managed library, and reserves net growth before atomic snapshot writes.
- Quota rejection flows through the registry rollback behavior; the new regression verifies the failed exchange is absent from both memory and disk.
- The quota CI workflow now includes the existing session, persistence, recovery, and capacity suites on Ubuntu and Windows, three repetitions. The first P208.5 run passed before this integration; exact-head revalidation remains required.

# P208.5 — Library storage quota foundation (22 December 2026)

- Branch: `qa/p208-5-library-storage-quota`, stacked on P208.4 / PR #236.
- Adds `StorageQuotaManager` with user-set byte quota, usage/remaining/reserved metrics, configurable warning threshold, and atomic reservations for cooperating writers.
- Adds largest-first, category-aware inventory. Symlinks are not followed; symlink entries are counted by their own metadata.
- Protected paths are surfaced in inventory for review workflows. This layer does not delete, move, or overwrite anything.
- Adds a dedicated Ubuntu/Windows workflow with three-repeat focused tests.
- This is a backend foundation only: Settings UI, persistent preference storage, full library categories, archive UX, and wiring into the session store are still pending.
- Exact-head CI and implementation acceptance are not yet verified.

# BATMAN 1.0 — continuation through P208.4

- P173 / PR #188: latest integrated mainline patch.
- P174–P199: ordered interface/accessibility stack.
- P200–P207: independent interactive sessions and conversation management.
- P208 / PR #228: opt-in local JSON persistence adapter.
- P208.1 / PR #230: strict snapshot validation.
- P208.2 / PR #233: automatic persistence and restart restoration.
- P208.3 / PR #234: per-assistant last-known-good backup, validated fallback, recovery warning and primary repair.
- P208.4 / PR #236: crash-safe profile tombstones, transcript-clear barriers, and active-turn deletion guard; stacked on P208.3.
- P209–P230: post-engine backlog, not started before the Self-Development Engine acceptance gate.

P208.4 extends P208.3: profile deletion commits a durable tombstone before removing primary/backup snapshots; interrupted deletion cannot resurrect a surviving copy. Transcript clearing commits behind a separate clearing marker so restart cannot expose the previous transcript between backup and primary writes. A later explicit save safely completes an interrupted clear. The desktop hub refuses to delete a conversation while its provider turn is active. Marker metadata that cannot be inspected fails closed. These markers are application-level recovery barriers, not encryption or secure physical erasure. P208.3 backup validation and recovery behavior remain in force.

---
# BATMAN 1.0 — continuation through P208.2

- P173 / PR #188: latest integrated mainline patch.
- P174–P199: ordered interface/accessibility stack.
- P200–P207: independent interactive sessions and conversation management.
- P208 / PR #228: opt-in local JSON persistence adapter.
- P208.1 / PR #230: strict snapshot validation.
- P208.2: automatic registry persistence and restart restoration, stacked on P208.1. Exact-head CI pending.
- P209–P230: post-engine backlog, not started before the Self-Development Engine acceptance gate.

P208.2 persists every registry mutation and restores profile-owned snapshots when the conversation hub initializes. Write failures roll back the in-memory mutation. Storage remains local plaintext and requires manual desktop restart acceptance.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Latest patch sequence
- P173 / PR #188 is the latest integrated patch on main.
- P174–P199 remain an ordered interface/accessibility stack.
- P200–P207 add isolated sessions, provider routing, independent conversation windows, search/rename, pinning, export, capacity feedback and confirmed history clearing.
- P208 / PR #228: opt-in local JSON persistence. Branch `qa/p208-explicit-local-session-store`; exact-head CI pending.
- P208.1: strict snapshot validation hardening. Branch `qa/p208-1-session-store-validation`; stacked on P208; exact-head CI pending.
- P208.1 fixes Boolean schema-version acceptance, unhashable role validation, oversized numeric timestamp conversion and malformed session metadata; adds duplicate-ID and malformed-input regression coverage.
- Neither P208 nor P208.1 enables automatic persistence or startup restore. Plaintext privacy limitations remain.

## Merge and acceptance gates
- Preserve dependency order; do not merge a child ahead of its parent.
- Do not mark any pending exact-head workflow as passed.
- Owner-device Windows/Linux GUI, screen-reader, physical audio, Android and browser/WebGL/VRM acceptance remain separate.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

## P208 — explicit local conversation-session persistence (candidate, 22 December 2026)
- Branch: qa/p208-explicit-local-session-store, stacked on P207 / PR #227.
- Adds an opt-in versioned JSON store; no automatic startup restore or transcript writes are enabled.
- Enforces profile ownership, role/timestamp/schema validation, duplicate-ID rejection and bounded session/message/file sizes.
- Uses same-directory temporary files, fsync and atomic replacement; applies best-effort private filesystem permissions.
- Plaintext limitation is documented: this is not encryption. Directory must be private to the OS user.
- Focused Ubuntu/Windows lifecycle CI and P208 handoff added. Exact-head CI pending.
# BATMAN 1.0 — current continuation (22 December 2026)

## Ordered development status
- Integrated mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220 through P207 are an ordered dependency stack.
- P200–P202 establish profile-isolated sessions, provider routing and independent Qt conversation windows.
- P203 adds search, rename and provider-lazy history browsing.
- P204 adds pinning and pinned-first ordering.
- P205 adds explicit local UTF-8 Markdown export.
- P206 adds capacity metrics and creation-limit feedback.
- P207 adds confirmed clear-history with profile ownership and per-session service-lock coordination.

## P207 — confirmed history clearing
- Clear transcript only; preserve session identity, profile, title and pin.
- Require explicit confirmation; default is No.
- Refuse to clear while a response worker is active.
- Refresh open windows and disable the action for empty transcripts.
- Registry, service and UI tests plus Windows/Ubuntu regression workflow.
- See handoff/P207.md.

## Verification
- P200 and P201 exact-head Ubuntu/Windows workflows passed. P202–P207 workflows are queued; no green claim is made for them.
- Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current continuation (22 December 2026)

## Ordered development status
- Integrated mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220 through P206 are an ordered dependency stack.
- P200–P202 establish profile-isolated sessions, provider routing and independent Qt conversation windows.
- P203 adds profile-scoped search, rename and provider-lazy history browsing.
- P204 adds pinning and pinned-first ordering.
- P205 adds explicit local UTF-8 Markdown export.
- P206 adds capacity metrics, NEW-button gating and visible creation-limit feedback.

## P206 — session capacity and creation feedback
- Expose configured capacity and current global session count safely.
- Show current assistant usage and global usage in the hub.
- Disable NEW at capacity and handle creation failures without crashing.
- Add registry tests, three UI guards and a Windows/Ubuntu regression workflow.
- See handoff/P206.md.

## Verification
- Exact-head CI for P200–P206 must be checked; no green claim is made until completed.
- Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current continuation (22 December 2026)

## Ordered development status
- Integrated mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220, P201 / PR #221, P202 / PR #222, P203 / PR #223, P204 / PR #224 and P205 are stacked in order.
- P200–P202 establish profile-isolated sessions, provider routing and independent Qt conversation windows.
- P203 adds search, rename and provider-lazy history browsing.
- P204 adds pinned conversations and pinned-first ordering.
- P205 adds explicit local Markdown export for one selected session.

## P205 — explicit local conversation export
- Export requires a user-selected save destination; cancel writes nothing.
- Export includes the selected conversation's metadata and ordered transcript.
- UTF-8 and LF output; no provider or network call is used.
- Three integration guards and cross-platform regression workflow.
- See handoff/P205.md.

## Verification
- Exact-head CI for P200–P205 must be checked; no green claim is made until completed.
- Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
## Integrated
- P173 / PR #188 is the latest merged patch on main; merge commit `3897e717cb3512d610367d952af8e246619622f3`.
- Main ref is `f3d4e08e668efb025b3884c23f9bf7355248a785`.

## Active ordered work
- P174–P199: interface/accessibility stack.
- P200–P207: isolated interactive sessions, provider routing, conversation windows and lifecycle controls.
- P208 / PR #228: explicit local session persistence, stacked on P207; exact-head CI queued.
- P208.1 / PR #230: strict snapshot validation hardening, stacked on P208; exact-head CI queued.
- PR #231: documentation-only reconciliation of the post-engine backlog to P209–P230. All proposed backlog items remain gated until the Self-Development Engine is accepted.

## Acceptance boundaries
- P208/P208.1 storage is opt-in, local and plaintext; no automatic startup restore is enabled.
- Do not merge children before their parents or report queued workflows as passed.
- Owner-device Windows/Linux GUI, screen-reader, physical audio, Android and browser/WebGL/VRM acceptance remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

- P170 merged as PR #181; 43/43 exact-head workflows passed.
- P171 merged as PR #182: `3fb47aa12937e7dc2643058e70b20694e6b08149`; 52/52 exact-head workflows passed.
- P172 merged as PR #184: `dc82c57c98f9f36f3f830419c8ced603ed197e20`; 54/54 exact-head workflows passed.
- P173 active on `qa/p173-provider-panel-accessibility-clean`: provider mode cards, service selectors, generated fields, actions and status accessibility.
- P174 active on `qa/p174-audio-device-panel-accessibility-clean`, stacked on P173: device selection, live input/output tests, routing status, volume and apply/close accessibility.
- P001–P200 cover the whole BATMAN product, not only the UI.
- Physical-device acceptance remains deferred and must not block source/test development. Do not claim device acceptance from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current continuation (22 December 2026)

## Ordered development status
- Integrated mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220, P201 / PR #221, P202 / PR #222, P203 / PR #223 and P204 are stacked in order.
- P200 provides bounded profile-scoped sessions; P201 adds session-scoped provider routing and atomic exchange storage.
- P202 adds independent modeless Qt conversation windows.
- P203 adds profile-scoped search, rename and provider-lazy history browsing.
- P204 adds profile-scoped pin/unpin and pinned-first conversation ordering.

## P204 — pinned conversations
- Each session has a validated pin state; new sessions default to unpinned.
- Pinned sessions sort before unpinned sessions, with recent activity ordering within each group.
- The hub shows a pin marker and accessible PIN/UNPIN control.
- Registry tests cover ownership, validation, ordering and unpin; three UI guards added.
- See handoff/P204.md.

## Verification
- Exact-head CI for P200–P204 must be checked; no green claim is made until completed.
- Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current continuation (22 December 2026)

## Ordered development status
- Integrated mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 is PR #220; P201 is PR #221; P202 is PR #222; P203 is this branch, stacked on P202.
- P200 provides bounded profile-scoped sessions; P201 adds session-scoped provider routing and atomic exchange storage.
- P202 adds a profile-scoped session hub and separate modeless Qt conversation windows.
- P203 adds case-insensitive profile-scoped conversation search and safe renaming, including immediate updates to open windows.

## P203 — conversation search and rename
- Search filters only the selected assistant's conversations.
- Existing session history remains accessible without provider configuration; provider creation is deferred until Send.
- Rename enforces profile ownership and the 80-character title limit.
- Existing history and session identity are preserved.
- Five UI guards and registry rename tests added; Ubuntu and Windows workflow repeats P200–P203 regression suites.
- See handoff/P203.md.

## Verification
- Exact-head CI for P200–P203 must be checked; no green claim is made until completed.
- Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- Autonomous Self-Development Engine remains deferred until the interface is complete and user-accepted.

---

# BATMAN 1.0 — current continuation (22 December 2026)

## Ordered development status
- Integrated mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 is PR #220; P201 is PR #221; P202 is this branch, stacked on P201.
- P200 provides bounded profile-scoped sessions; P201 adds session-scoped provider routing and atomic exchange storage.
- P202 adds a profile-scoped session hub and separate modeless Qt conversation windows. Provider requests run in workers and UI updates return via Qt signals.
- P202 does not include manual device acceptance.

## P202 — independent conversation windows
- Header entry point: CONVERSATIONS / compact CHATS.
- Session hub: select assistant, create/open/end/delete sessions.
- Each session opens in its own window; session history and profile memory are isolated.
- Failed requests preserve the draft and do not store incomplete turns; ended/deleted sessions are read-only.
- Nine UI integration guards and P200/P201 regression suites run on Ubuntu and Windows.
- See handoff/P202.md.

## Verification
- Exact-head CI for P200/P201 is queued/pending at last check; P202 CI is pending.
- Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- Autonomous Self-Development Engine remains deferred until the interface is complete and user-accepted.

---

# BATMAN 1.0 — current continuation (22 December 2026)

## Ordered development status
- Integrated mainline: P173 / PR #188, merge 3897e717cb3512d610367d952af8e246619622f3.
- P174–P199 remain an ordered unmerged PR stack. P200 is PR #220; P201 is this branch and is stacked on P200.
- P200 provides bounded profile-scoped session identity and storage. P201 adds session-scoped provider routing and atomic exchange persistence.
- P201 does not yet add independent desktop windows or UI integration.

## P201 — interactive conversation routing
- AssistantConversationService builds each request from one session's history, one assistant persona and that assistant's private memory.
- Same-session turns serialize; separate sessions can call the provider concurrently.
- Cross-profile reads/writes are rejected. Provider tool calls are refused and never executed.
- User/assistant turns are stored atomically only after successful provider completion.
- Nine new focused tests plus the P200 suite run on Ubuntu and Windows, repeated three times.
- See handoff/P201.md.

## Verification
- P200 exact-head CI was queued at last check; P201 CI is pending. Do not claim either is green until exact-head runs complete.
- Windows desktop UI/screen-reader, microphone/speaker, Android pairing and browser/WebGL/VRM checks remain separate.
- Autonomous Self-Development Engine remains gated on completed and user-accepted UI; P200/P201 are not that engine.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Current continuation — 22 December 2026
- Mainline: P173 / PR #188; P174–P199 remain an ordered unmerged stack.
- P200: PR #220, qa/p200-independent-assistant-sessions, stacked on P199 v3 / PR #219.
- P200 adds a bounded, thread-safe, profile-scoped in-memory session registry, eight focused tests, and an Ubuntu/Windows CI workflow. UI/provider integration remains outstanding.
- P190–P199 exact-head CI was queued/pending at last check; P200 exact-head CI is pending. No green claim is made.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance; P200 is not the engine.


## Integrated mainline
- Latest merged patch: P173 / PR #188, merge commit `3897e717cb3512d610367d952af8e246619622f3`.
- `main` remains unchanged by the P174–P199 continuation stack.

## Active ordered development
- P174–P188: PRs #189–#203.
- P189: PR #204, `qa/p189-content-quiz-media-accessibility`.
- P190: PR #205, `qa/p190-task-history-accessibility`.
- P191: PR #207, `qa/p191-task-action-availability-v2`.
- P192: PR #208, `qa/p192-holo-panel-accessibility`.
- P193: PR #209, `qa/p193-profile-restart-accessibility`.
- P194: PR #210, `qa/p194-persona-source-accessibility`.
- P195: PR #211, `qa/p195-persona-library-row-accessibility`.
- P196: PR #212, `qa/p196-persona-search-accessibility`.
- P197: PR #213, `qa/p197-permission-revoke-feedback`.
- P198: PR #218, `qa/p198-avatar-studio-live-status-v3`.
- P199: PR #219, `qa/p199-first-run-setup-feedback-v3`.
- PRs #206, #214–#217 are superseded attempts, closed unmerged. Do not use them as the active patch heads.

## Verification and acceptance
- Preserve the PR dependency order. Do not retarget or merge child PRs ahead of their parents.
- Latest branch heads have new CI reruns pending after test and workflow corrections. Earlier failures were identified and corrected; do not count earlier runs as validation of the current heads.
- Physical Windows GUI/screen-reader, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- P001–P200 cover the whole BATMAN product, not just the interface.
- Independent interactive desktop sessions are not yet claimed; delegated multi-assistant tasks and per-profile data separation do not by themselves prove multiple simultaneous interactive desktop sessions.
- Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and accepted. Do not begin it early.

---

# BATMAN 1.0 — current verified patch ledger (22 December 2026)

- Mainline: P167 merged as `e0e8c1e260623b41373f64a69795435c21144d09`. Exact-head validation had 49 successful workflows, including focused Ubuntu/Windows tests and A03 Windows x64 portable package plus three clean desktop launches; one unrelated workflow was cancelled and no failures remained.
- P168: PR #179, branch `qa/p168-customize-save-outcome-summary`, now based directly on main. It aggregates voice/config persistence failures into one warning and one partial-save log, suppresses success logs for partial outcomes, catches unexpected profile- and voice-store exceptions, and defers accent persistence on voice failure so Cancel does not leave a hidden saved colour. Ten-file P168-only diff. Focused and broad exact-head checks are pending.
- Manual Windows GUI acceptance remains separate. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current verified patch ledger (22 December 2026)

- Mainline: P166 merged as `0a3d46f4620792e64cdca1183226e79181e3eb0`; 58/58 exact-head workflows passed, including Windows x64 portable package and three clean desktop launches.
- P167: PR #178, branch `qa/p167-customize-partial-save-recovery`, directly based on main. On exact head `cc285e9c76dba93194439d743ed24555350e06ff`, 15 associated workflows succeeded, 11 were in progress, 23 queued, one unrelated workflow cancelled, and no failures were reported at last check. Focused P167 Ubuntu passed; Windows was queued. A P106 Windows retry passed; its Ubuntu retry remained queued.
- P168: PR #179, branch `qa/p168-customize-save-outcome-summary`, stacked on P167. It aggregates voice and general-config persistence errors into one warning and one partial-save log, avoids success logs for partial outcomes, and keeps the form open. If voice saving fails, it defers accent persistence so Cancel cannot roll back the live preview while leaving the new colour stored. Dedicated Ubuntu/Windows workflow and regression tests added; exact-head CI pending.
- Merge order: P167 first, then rebase/retarget P168 to main and rerun its exact-head checks.
- Manual Windows GUI acceptance remains separate. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current verified patch ledger (22 December 2026)

- Mainline: P166 merged as `0a3d46f4620792e64cdca1183226e79181e3eb0`; all 58/58 exact-head workflows passed. A03 built the Windows x64 portable package and its clean-launch job opened `BATMAN.exe` three times successfully.
- P167: PR #178, branch `qa/p167-customize-partial-save-recovery`, rebased directly onto main. It retains Customize after voice or user-name/UI-accent persistence failures and displays explicit partial-save warnings. Its focused workflow passed on the earlier identical code tree on Ubuntu and Windows; checks for the new main-based exact head are pending.
- A P106 compatibility workflow exposed a flaky `test_p030_permissions` temporary-directory cleanup race after daemon work. This is unrelated to P167 product code; investigate/rerun rather than treating it as a P167 regression.
- Manual owner-device Windows GUI acceptance remains separate. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current verified patch ledger (22 December 2026)

- Mainline: P165 at `386a376498ec685f891530a70607a02c93f8bd88`.
- P166: PR #177, branch `qa/p166-customize-validation-recovery`, exact head `bc464188295e8325bbc9ac816b50a58c7e6cb407`. Focused P166 workflow passed on Windows and Ubuntu; 57/58 workflows associated with the exact PR head have passed, with A03 Windows x64 portable Alpha still running. P103 Windows retry passed; no current failures.
- P167: branch `qa/p167-customize-partial-save-recovery`, stacked on P166. It keeps Customize open and displays an explicit warning when voice or user-name/UI-accent persistence fails after profile persistence. Dedicated tests/workflow and handoff added; exact-head CI pending.
- Dependency: merge P166 only after all exact-head workflows complete successfully; then retarget P167 to main and rerun its full checks.
- Manual Windows GUI acceptance remains separate. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current implementation ledger (22 December 2026)

- Main: P165 merged as `386a376498ec685f891530a70607a02c93f8bd88`.
- P164: merged after 49/49 exact-head workflows passed.
- P165: merged after 25/25 exact-head workflows passed, including registry-level case-folded assistant name uniqueness and profile/Persona/restart regressions.
- P166: PR #177 on `qa/p166-customize-validation-recovery`, head `88458bcb5f238727d9f6fa9ffe3e3c7fb001f9c1`. Customize remains open after rejected profile saves. Focused Ubuntu/Windows workflow passed; broader exact-head compatibility workflows are running with no failures observed at the latest check.
- P166 is based directly on main. Manual Windows GUI acceptance remains outstanding.
- The approved roadmap is 200 patches; no fixed interface-only patch count is verified. End-to-end interface/device acceptance remains incomplete.

## Current sequence
1. Complete P166 exact-head compatibility checks and merge when required checks pass.
2. Manually verify duplicate-name recovery, successful correction and Cancel accent rollback on Windows.
3. Continue the next source/test-backed interface gap.

---

# BATMAN 1.0 — current implementation ledger (22 December 2026)

- Main: P164 merged as `2df79340707655737df84f2a38d618a735f716ad` after 49/49 exact-head workflows passed.
- P165: PR #176 retargeted to main; exact branch head `1a3ba390ddb7f424626c935194fce7416535510c`. Registry-level case-folded assistant name uniqueness is implemented; focused workflow passed on the previous base. Retargeted full exact-head CI pending.
- P166: active branch `qa/p166-customize-validation-recovery`, stacked on P165. Customize now retains the form after profile validation errors; tests and Ubuntu/Windows workflow added. Exact-head CI pending.
- Dependency: P165 → P166. Do not merge P166 before P165.
- The approved roadmap is 200 patches; no fixed interface-only patch count is verified. End-to-end interface/device acceptance remains incomplete.

## Current sequence
1. Complete and merge P165 after retargeted exact-head checks pass.
2. Retarget P166 to main and complete Ubuntu/Windows checks.
3. Continue the next source/test-backed interface gap.

---

# BATMAN 1.0 — implementation and verification ledger

## Verified continuation — 22 December 2026
- Mainline: P163 at `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`.
- P164: open PR #175; exact head `2a6367a42ae6933a59383825216792b7d88577b5`; dedicated P164 CI passed. Broad compatibility checks were still in progress at audit time.
- P165: active branch `qa/p165-profile-registry-name-invariant`, based on the exact P164 head. It enforces case-insensitive display-name uniqueness in `save_profiles()`, preventing callers from bypassing the UI/editor validation.
- P165 tests and Ubuntu/Windows workflow are committed; CI result pending.
- Preserve PR dependency order: P164 first, then P165. Do not force-push or merge P165 ahead of its base.
- The approved roadmap is 200 patches. No fixed interface-only patch count is verified; end-to-end interface and owner-device acceptance remain incomplete.

## Current work
1. Finish P164 exact-head checks and merge when all required workflows pass.
2. Retarget P165 onto the merged P164 mainline and validate its exact head on Ubuntu and Windows.
3. Continue only from source/test-backed gaps; keep Persona, Avatar and assistant identity separate.

---

# BATMAN 1.0 — implementation and verification ledger

## Verified continuation state — 22 December 2026
- Main: `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`; latest merged patch: P163.
- P163 PR #174 merged after all 48 exact-head pull-request workflows passed with zero failures, including focused Ubuntu/Windows tests, A02, A03 and actual UI capture.
- P163 closes the active-profile edit gap: the full persisted Profile is compared with the process-frozen runtime snapshot, so name, Persona text and saved Persona-reference edits expose APPLY & RESTART.
- P164 is active on `qa/p164-profile-edit-name-uniqueness`. It aligns `edit_profile()` with `create_profile()` by rejecting case-insensitive duplicate assistant display names, excluding the profile being edited. Rejected edits must leave the saved registry byte-for-byte unchanged.
- Persona, Avatar and assistant identity remain independent; each assistant's memory remains separate. Multi-recipient requests retain independent consent and private contexts.
- The approved roadmap is 200 patches; no fixed interface-only patch count is verified.
- End-to-end user acceptance remains incomplete. Autonomous Self-Development Engine is deferred until interface completion and acceptance.
- Keep CI, portable packaging, owner-device installation, physical audio/Android pairing and browser/WebGL/VRM quality as separate acceptance states.

## Current next work
1. Complete exact-head P164 Ubuntu/Windows tests and profile/Persona/restart compatibility checks.
2. Merge P164 only after every required check succeeds.
3. Continue source/test-based interface work; keep owner-device acceptance distinct from CI.

> Historical ledger below: retain for traceability; older dated status snapshots are superseded by this verified continuation block.

> Historical ledger below: retain for traceability; older dated status snapshots are superseded by this verified continuation block.

> Historical ledger below: retain for traceability; the dated status snapshots below are superseded by the verified continuation block above.\n\n# BATMAN 1.0 — current status (20 December 2026)

## Verified mainline
- Main: `afb7ee51524902344447095139d742309a955edb`.
- P111 responsive BATMAN header merged as `9b91a3781d9cc72e5ae526c0015ce15bf867b08b` (PR #101); Ubuntu and Windows checks passed.
- P112 Alfred default assistant and Batman role separation merged as `afb7ee51524902344447095139d742309a955edb` (PR #102); focused Ubuntu/Windows tests passed three times each.
- P113 multilingual Edge voice provider open as PR #103; exact-head live voice/audio smoke and profile/UI compatibility checks pending.
- P089–P099 are merged. P111 and P112 are now merged as listed above.
- P096–P098 completed the saved Persona lifecycle: linked Persona visibility, safe delete-impact warning, and separately confirmed DETACH LINKS while preserving copied instructions.
- P099 PR #87 merged as `f3c89fba163c2f3f9c1c8252347fd9f1af516125`.
- P099 exact-head workflow `50633725211`: Ubuntu and Windows passed; focused delegation regressions ran three times per platform.
- P027–P030 actual Qt capture workflow `50633560108` passed three capture cycles after updating P071 to recognize the multi-recipient list.
- P034 and P067 regressions passed on both platforms for the P099 code head. P035 also passed.

## Current Persona behavior
- Persona remains separate from assistant identity, avatar/VRM, voice and memory.
- Built-in presets remain immutable; users copy them into their own library.
- Linked profiles resolve saved Persona instructions by stable ID; copied profile instructions remain the fallback when the record is unavailable.
- Manual instruction edits detach the library reference. UNLINK preserves visible instructions.
- Changes follow the existing restart-to-apply boundary.

## Current multi-assistant task behavior
- The task panel supports selecting one or more recipient assistants.
- Each selected assistant receives a separate task request and an independent consent prompt.
- Recipient task contexts and private memories remain isolated.
- Partial failures are reported without discarding successful requests. Unavailable recipients are not counted as created requests.
- Selecting no recipients blocks dispatch.
- P099 is fan-out, not shared memory, shared conversation, or automatic synthesis.

## P100 — in progress
- Add a stable opaque batch ID to one multi-recipient send action.
- Persist only the batch ID beside task metadata, keeping task text and model output out of SQLite.
- Show the shared batch ID on each recipient row and support history search by batch.
- Preserve independent task tickets, approvals and private contexts.
- Add an additive SQLite migration for existing databases; legacy rows keep NULL batch IDs.
- Metadata exports include batch_id and JSON export schema v2.
- PR #89: https://github.com/clawahmed-web/Batman-1.0/pull/89
- Exact-head Ubuntu/Windows CI is required before merge.

## Acceptance boundaries
- CI Qt/offscreen tests establish automated behavior, not visual acceptance on the owner's Windows PC.
- No owner-device visual acceptance, packaged-build acceptance, physical Android pairing/audio acceptance, or GPU/VRM acceptance is claimed without separate evidence.
- Keep implementation, CI verification, merge and owner-device acceptance as separate states.

## Next
- Complete P100 migration and batch-grouping validation.
- After P100, assess whether grouped results need a user-controlled, consent-gated share action. Never auto-forward one assistant's private output to another.


---

# BATMAN 1.0 — current mainline status (20 December 2026)

Runtime main is at `21be5de96e9572dc8f4d8c5916c8ec08064738ec`. This status was reconciled after P086 merged.

## Latest merged work
- P082 — selected-accessory bounds overlay: PR #60, merge `7640b393`.
- P083 — transient accessory transform/anchor preview: PR #63, merge `33566af9`.
- Documentation reconciliation through P083: PR #64, merge `57d75fef`.
- P084 — restore persisted accessory transforms on selection change: PR #65, merge `2809f686`.
- P085 — explicit discard of unsaved accessory preview: PR #66, merge `8f1136c5`.
- P086 — saved/unsaved mapping-state indicator: PR #67, merge `21be5de9`.

## P086 verification
The dedicated GitHub Actions workflow ran against PR head `2b59d6c34fe939ea077ba38bfc877b3fa9c61e9a`. Both Ubuntu and Windows jobs passed; the focused accessory preview, attachment and mapping test files were run three times on each platform. This verifies the CI test suite, not visual acceptance on the owner's PC.

## Accessory editor behavior now in main
- Accessory attachment remains restricted to catalog-approved assets matching the exact VRM model hash.
- Transform and anchor edits can be previewed transiently; explicit APPLY / SAVE POSITION persists them.
- Selection changes and DISCARD restore the persisted mapping.
- The UI reports MAPPING SAVED or UNSAVED PREVIEW.
- Bounds overlay is opt-in and limited to the selected accessory. Fit diagnostics are heuristic bounds comparisons, not collision detection or guaranteed fit.

## Acceptance boundaries
- P086 is implemented, CI-verified on Ubuntu and Windows, and merged.
- No owner-device visual acceptance is claimed.
- CI phone-audio/WebSocket checks do not establish physical Android-to-Windows pairing, microphone, speaker, or real-device acceptance.
- Profile/persona changes remain restart-to-apply; do not claim live desktop profile switching or multiple interactive desktop sessions.
- A CI packaging launch is not a substitute for the owner testing the build on the actual Windows PC.

## Next
- Select P087 only after reviewing current mainline behavior and tests.
- Keep implementation, CI verification, merge, and owner-device acceptance as separate statuses.
- Before owner-device readiness, run the packaged build on the owner's Windows PC and test Android pairing/audio with explicit permissions.


The historical entries below are retained for audit. Their earlier “in progress” states are superseded by this current status.



## 19 December 2026 · A04 Qwen provider retry

The first A04 Qwen3 run timed out on its Arabic prompt after the English prompt passed (HTTP read timeout at 180 seconds); this is a test failure, not a passing model result. `checks/qwen.py` now records transient read timeouts and retries each affected prompt once with a 240-second request timeout; the Ollama CI job timeout is 45 minutes. Validation runs [50464930916](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464930916) and [50464935656](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464935656) are in progress. Do not mark A04 accepted until a full Qwen3 run passes. The A04b protocol suite already passed four tests three times in run 50464607097; A02/A03 Windows Alpha and portable clean-launch checks passed in runs 50464453424 and 50464453372.

## 19 December 2026 · A04b Windows protocol validation

A04b now has corrected PCM16 byte fixtures and asserts WebSocket close codes (4001 for an invalid token; 1003 for invalid frames). Windows run [50464607097](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464607097): integration job passed 99 provider assertions on each of three runs, four phone-dashboard tests on each of three runs, and four parity fixtures on each of three runs. Evidence artifact: [BATMAN-A04-fixtures](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464607097/artifacts/17300491560). A02 source Alpha run [50464453424](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464453424) passed; A03 portable build and three clean launches run [50464453372](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464453372) passed. The A04 local Qwen3 provider job in run 50464607097 is still running; A04 remains open until it finishes. Physical Android-to-Windows pairing, live microphone, interruption and disconnect cleanup still require owner-device testing. Automated protocol tests are not hardware acceptance.

## 19 December 2026 · A04b CI repair in progress

The latest A04b protocol-test update exposed a test-environment issue: the broad A02/A03 unittest discovery imports the FastAPI dashboard test even in the dependency-free source-test stage. The dashboard test now skips only when TestClient is unavailable, while the A04 Windows integration workflow explicitly runs that test after installing app requirements. Validation runs are pending; do not mark A04b accepted until the new A04/A02 checks pass. Physical Android-to-Windows pairing, text command, live microphone, interruption and disconnect cleanup still require owner-device acceptance. The previous A04 Ollama job also hit a transient provider ReadTimeout on its Arabic prompt; a failed-job rerun is in progress.

# BATMAN implementation ledger

## 18 December 2026 · A04a integration checks

[A04a](handoff/A04a.md) adds Windows provider and local Qwen3 tests. Three local runs passed 38 regression and four integration tests each. Verify Windows evidence before accepting any additional features. A04 remains open.

## 18 December 2026 · A03 Windows packaging verified

The build at 938eb10 passed 38 tests three times, three native setup launches and clean exits in [run 50257829463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50257829463). The A02 appearance check confirmed the existing animated head and three saved accents. See [A03 evidence and limits](handoff/A03.md), [file hashes](handoff/evidence/A03/verification.json), [A02 captures](handoff/A02.md) and [MARK capabilities](handoff/MARK-CAPABILITIES.md). The next outstanding checks are a clean Windows device and A04 live parity. P027/P028 functionality is now integrated in current main; the old candidate commits are historical and must not be cherry-picked. New avatar and mobile ideas remain proposals. Older entries below are historical.

## Earlier preview implementation ledger for 001–020


The numbered items below are scope units shipped in one update, not 20 separate Git commits.
All are provisional until Windows acceptance. The upstream full clone was unavailable;
GUI and plugin entry contracts were inspected through GitHub file retrieval.

| Patch | Delivered change |
|---|---|
| 001 | Inspect upstream PLUGIN/run and UI command entry contracts |
| 002 | Bridge schema core-tier/brief metadata |
| 003 | Bridge accepts JSON-string tool argument object |
| 004 | Bridge accepts decoded arguments_json object |
| 005 | Explicit invalid argument handling |
| 006 | Preserve existing endpoint settings and credential handling |
| 007 | Direct /mark command parser |
| 008 | GUI text-entry hook before model dispatch |
| 009 | Background worker with existing Qt log signal |
| 010 | Dedicated workspace and path boundary |
| 011 | Verified folder creation |
| 012 | Exclusive text-file creation and readback |
| 013 | Bounded text reading with external-data wrapper |
| 014 | Directory listing and path metadata |
| 015 | Direct HTTP(S) URL opening with unverified result |
| 016 | Exported-message text search (not live delivery confirmation) |
| 017 | Separate opt-in model read and write permissions |
| 018 | Minimal action/status audit |
| 019 | Guarded installer and code rollback with change detection |
| 020 | Regression tests and Windows acceptance guide |

Deferred: exact Wrong Entry Method root cause, natural-language tool invocation acceptance,
live messaging APIs and delivery receipts, global permission enforcement, multi-agent engine.

## BATMAN 1.0 continuation
021–040: multi-assistant profiles and customizable names — planned, not yet implemented.
041–060: personalities, voices, memory.
061–080: task orchestration and council.
081–100: HUD and Avatar Studio.
101–120: independent Academy alternatives.
121–140: productivity and messaging.
141–160: AI Hub.
161–180: accounts, permissions, performance.
181–200: tests and final installer.

## P021 update
Stable identity module implemented; local tests 3/3 on three runs. Windows integration pending. Next P022. See handoff/021.md.

## P022 update
Profile validation implemented. Local Linux unittest discovery: 6/6 passed on each of three actual runs, including P021 regression. Windows integration pending. Next P023. Earlier P021 test claim lacked execution evidence; the current rerun supplies it.


## P023 update
Profile persistence implemented; three new tests passed on each of three local Linux runs. App integration and Windows acceptance pending. Next P024. See handoff/023.md.


## P024 update — partial runtime integration
P021-P023 registry integrated into app/core and initialized at desktop startup. BATMAN portable root retains upstream config/memory layout, with a guard against the known %LOCALAPPDATA%/Mark-LVIII installation. Eight actual isolated Linux tests passed on each of three runs. The full GUI, startup hook, other legacy path consumers, installer, model routing and Windows acceptance remain untested. Historical P021-P023 test claims are not independently verified; P024 tests cover their integrated registry behavior. Next P025: active profile selection and complete path/installer audit. See handoff/024.md.


## P025 update
Active profile selection backend with stable ID and atomic persistence. Actual local Linux runs: P024+P025 14/14 three times (0.104s, 0.108s, 0.088s). P024 fixture sources verified against remote blob IDs. UI, prompt routing, full path audit and Windows acceptance pending. Next P026 profile editing. See handoff/025.md.


## P026 update
Validated profile editor and local management CLI (list, active, select, edit), with stable IDs and independent names/personas. Actual Linux tests P024–P026 20/20 on each of three runs (0.141s, 0.119s, 0.119s). CLI is for source use while desktop application is closed; desktop UI and model still use upstream assistant config and do not yet consume active selection. Next P027: unify identity readers and prompt routing, then audit installer/path consumers. Windows build pending. See handoff/026.md.


## Alpha-first priority (owner approved)
See ALPHA_ROADMAP.md. A01 clean source package builder and fixture tests (6/6 three runs); full package/Windows launch pending. Next A02 Windows CI and actual GUI smoke. P027/P028 functionality is integrated in current main; old candidate branches are stale and must not be cherry-picked. Preserve the 200-patch scope. See handoff/A01.md.


## A02 candidate — Windows CI
Added checksum verification/extraction, actual packaged Qt desktop smoke harness and Windows workflow with three regression and three GUI runs. Local packaging fixture tests A01+A02 passed 12/12 three times (0.051s, 0.035s, 0.038s); GUI harness syntax compiled. Windows CI, full package, screenshots, model and audio acceptance pending. See handoff/A02.md. Do not proceed to A03 until Windows CI is verified.


## A02 Windows retry 1
Run 50127331607 failed at the first regression pass: 31/32 passed, test_frozen_root compared an 8.3 Windows temporary directory alias (RUNNER~1) with its resolved long path (runneradmin). The production path is intentionally resolved. Fix the fixture expectation to resolve the same path; leave the isolation guard unchanged. Compilation reached test execution; dependency installation, full package and GUI captures were skipped. No artifacts. Retry pending; A03 remains gated on Windows GUI acceptance.


## A02 accepted for source packaging and Windows GUI startup

[Windows run 50152061775](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50152061775) at 20ade5fbdfb87939481f0d032b2fc84199a67134 passed all 32 tests on three passes, the dependency check and three Qt window launches. See [A02 evidence](handoff/evidence/A02/verification.json) and [limitations](handoff/A02.md). Next is A03 portable EXE packaging. Live conversations, speech and hardware remain unverified.

## A03 portable EXE candidate

[Packaging and tests](handoff/A03.md) · [Files and hashes](handoff/A03-files.json). All 38 tests passed three times locally. Windows EXE build and three native launches are pending. Check the dedicated standalone Windows workflow before acceptance. Preserve the A02 baseline.

## A03 retry 1

Run 50256907288 built the native ZIP after 38/38 tests three times. The clean runner detected a Python command in the Windows-only PATH and stopped before launch. Give the test an empty search directory and retain all checks on the runtime DLL paths and GUI. Local regression 38/38 on three passes. Source workflow 50256907328 also passed. Await fresh Windows evidence. Revert this test change independently to undo it.

## A02 additional appearance check

See [the A02 follow-up](handoff/A02.md). Windows will check the existing LOOK and FACE controls in three colours. This only extends the capture harness and adds no avatar code. Local regressions passed 38/38 on three passes. Track A03 launch evidence separately.


## A04a — Windows fixture and real local-model verification

GitHub Actions run [50329315257](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50329315257) completed successfully on Windows. Integration job: 99/99 fixture assertions passed on each of three separate executions (297 assertions total); same installed Windows dependencies used. This is automated fixture coverage, not physical microphone, speaker, phone or laptop testing. Ollama job fetched and verified portable Ollama, ran the app provider against actual local Qwen3 weights with cloud disabled, and passed three English, three Arabic and three context-retention prompts. Replies: English `42`, Arabic `القاهرة`, context `LIME-27`. Per-run response times ranged approximately 33–155 seconds; owner's RTX 3050 performance remains unmeasured. Artifacts: `BATMAN-A04-fixtures` and `BATMAN-A04-Qwen`. This proves the provider can converse with local Qwen3 in Windows CI; it does not establish production quality, speech input/output, unrestricted content behavior or full MARK parity. Next: A04b live voice and phone dashboard acceptance, then the full-body avatar. User wants a Joi-like full-body humanoid with editable body, clothes and appearance; a rendered hologram effect on a display is separate from physical hologram hardware.


## A04b — phone audio input boundary
Added authenticated phone-audio WebSocket checks and bounded PCM16 frame validation. Empty, odd-byte and over-64-KiB frames are rejected before queueing; valid frames remain routed to the live audio queue. Automated tests cover bearer-token enforcement and valid/invalid phone audio. These are protocol tests, not microphone or phone hardware acceptance.


## 19 December 2026 · A04 Qwen3 Windows result

Run [50464935656](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464935656) passed both integration and Ollama jobs. Actual local Qwen3 weights, Ollama cloud disabled: three English arithmetic prompts returned 42; three Arabic capital prompts returned القاهرة; three context prompts retained LIME-27. Total 9/9 assertions passed. Run [50464930916](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464930916) is retained as failed because the Arabic answer `قاهرة` did not match the expected `القاهرة` in three trials despite the timeout retry. This validates provider capability in Windows CI, not local RTX 3050 speed or physical audio hardware. A04 automated gate passes; physical Android pairing and microphone acceptance remain open.


## P027 — Runtime identity and BATMAN branding
Implemented on `qa/p027-p028-autonomous` in PR [#1](https://github.com/clawahmed-web/Batman-1.0/pull/1). Runtime identity is cached per process and shared by GUI/config reader/Gemini Live prompt. Branding is BATMAN 1.0. Profile-name edits persist and apply after restart. Persona is stylistic only. Tests: all six built-ins and restart boundary. See [handoff/027.md](handoff/027.md).

## P028 — Six-assistant desktop selector
Implemented six profile choices in the actual Qt header, persisted by stable ID. The selector communicates restart-to-apply; at P028 time memory was shared, and P029 subsequently added separate profile-scoped memory and session-summary stores. Actual Qt window capture ran three times and verified the selector, selected VISION ID and unchanged runtime JARVIS identity until restart. See [handoff/028.md](handoff/028.md).

## P027/P028 CI evidence
[Run 50467659864](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467659864) and duplicate PR run [50467664982](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467664982) both passed regression and actual-ui jobs. Each regression run: 44 tests, OK, with four A04-specific dashboard tests skipped by design in this dependency-free suite. Three separate GUI captures succeeded per run. Artifact: [screenshots](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467659864/artifacts/17300794372). Owner Windows-device acceptance is still distinct from CI.

## Next
P029: per-assistant conversation-memory isolation keyed by profile ID, with backward-compatible preservation of the current shared memory and an explicit migration/rollback design. Do not claim isolation until every read/write/summary/search path is audited and tested.


## P029 — Per-assistant memory isolation

Implemented in PR [#2](https://github.com/clawahmed-web/Batman-1.0/pull/2). Memory read/write/search/UI/forget/session-summary APIs use a registered profile ID and separate stores. Existing shared `memory/long_term.json` is copied non-destructively to JARVIS's store; original remains untouched. Other assistants start isolated. Writes are atomic; unknown IDs rejected. See [handoff/029.md](handoff/029.md).

### P029 validation

[Run 50468115388](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468115388) passed compile, 49 tests × 3 runs (45 pass + 4 intentional A04-specific skips each run), and three actual Qt window captures. Artifact: [UI captures](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468115388/artifacts/17301024314). First run [50468041961](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468041961) is retained as a test-only failure caused by an underscore/space mismatch in the query fixture; corrected test passed in the final run.

No encryption claim. Next P030: granular permissions and consent, including per-operation approval and assistant-scoped Always Allow with revocation; private adult-fantasy conversations remain excluded from persistent sharing grants.


## P030 — Human consent and assistant-scoped permissions

Implemented on PR [#3](https://github.com/clawahmed-web/Batman-1.0/pull/3). Every share requires per-operation approval by default. ALWAYS ALLOW is scoped to the exact sender, recipient and permission category; revocation is available from the Permission Manager. adult_fantasy is always once-only. No UI fails closed. File-share grants do not grant device/filesystem access. Audit logs contain metadata only. See [handoff/030.md](handoff/030.md).

### P030 CI evidence

[Run 50469532976](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469532976): 58 tests × 3 runs (54 pass + 4 A04-specific skips each), and three actual Qt captures of the profile selector, consent banner and permission manager. The UI test approved a scoped grant, revoked it, and verified adult-fantasy has no permanent option. Artifact: [BATMAN-P030-consent-and-profile-UI](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469532976/artifacts/17302276668).

P030 is the policy/UI foundation only. No transfer action is connected yet. Next P031: build the Agent Communication Hub and require request_share for every memory/task/file/context transfer.


### P030 final Windows + UI acceptance

Final [run 50469942176](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176) passed all jobs. Windows repeated P029 (5 tests) + P030 (9 tests) three times (42 passing test executions). Linux passed 58 tests × 3 (54 pass + 4 A04 skips each). Actual Qt consent/permission UI passed three captures. Artifact: [BATMAN-P030-consent-and-profile-UI](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176/artifacts/17303150220). Windows console Unicode failure was fixed in production diagnostics by replacing emoji print markers with ASCII.


## P030 merged to main

P030 merged as `677d9e04783a9b888021fcb222d3f98bc2195aa0` after final CI run 50469942176 passed Linux regression, Windows P029/P030 security tests, and three actual Qt captures. See [handoff/030.md](handoff/030.md).

## P031 — Agent Communication Hub (implementation candidate)

Added `app/core/agent_hub.py`: explicit profile-keyed handler registry, message/task/memory/file transfer envelope, mandatory delegation to P030 `permissions.request_share`, 64 KiB JSON-safe payload limit, immutable pre-approval snapshot, and recipient revalidation at delivery. Missing/unregistered recipients fail closed. File scope does not grant filesystem or device access. Added six unit tests and Linux/Windows three-pass CI. This is a routing foundation only; no production assistant handlers or autonomous orchestration are wired yet. See [handoff/031.md](handoff/031.md). P031 awaits CI acceptance.


## P031 accepted and merged

P031 merged to main as `7ace3034ee9e577f883ffecf5eebe5d76905bd81`. CI [run 50470252463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50470252463) passed the complete Linux suite (64 tests × 3; four intentional A04 skips each pass) and Windows P029/P030/P031 suites (5 + 9 + 6 tests × 3). The hub enforces P030 consent for message/task/memory/file routes, 64 KiB JSON-safe snapshots and recipient revalidation. See [handoff/031.md](handoff/031.md). Next P032: bounded concurrent task runtime and per-assistant handler lifecycle.


## P032 — Bounded concurrent assistant task runtime (candidate)

Added `app/core/agent_runtime.py`: bounded worker pool, explicit per-profile handler registration, task tickets/Future lifecycle, denial handling, and max-outstanding queue limits. Every task goes through P031 AgentHub and P030 consent. Added four focused tests and Linux/Windows three-pass CI. This scheduler is not yet wired to the desktop live model/provider session; no automatic built-in agent adapters are claimed. See [handoff/032.md](handoff/032.md). Await CI.


## P032 accepted and merged

P032 merged as `25304f70e9d56563a7bf14f15588a8b88d9668ff`. Final CI [run 50470576849](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50470576849) passed the Linux suite (69 tests × 3; four intentional A04 skips per run) and Windows P029–P032 suites (5 + 9 + 6 + 5 tests × 3). The scheduler bounds concurrency, task count and shutdown lifecycle; all tasks still require P030/P031 consent. See [handoff/032.md](handoff/032.md). Next P033: connect profile-specific runtime adapters to actual provider instances and isolated context.


## P033 — provider-backed assistant dispatch (candidate)

Implemented on `qa/p033-agent-provider-dispatch`:
- Register the six stable built-in profile IDs with the P032 bounded task runtime.
- Route approved task envelopes to the configured LLM provider using recipient-specific persona and memory only.
- Keep a bounded, in-process conversation history per assistant; clearing one assistant does not clear another.
- Delegated requests are text-only, have no desktop tools, and fail closed if a provider unexpectedly emits tool calls.
- Validate task payload type/length and bound generated response size.

Tests added: seven focused tests for registration, profile-context isolation, recipient-only memory, payload validation, fail-closed tool handling, and targeted context clearing. Validation passed in [P033 PR workflow run 50476390399](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476390399): Linux full regression 75 tests × 3 (four intentional skips per pass); Windows P029/P030/P031/P032/P033 suites 5 + 9 + 6 + 5 + 6 tests × 3. Local execution was not performed in this session. A separate repository-wide PR UI workflow remains in progress; keep the PR open until it completes.

Limits: this adds the provider-backed dispatch service and runtime registration API; it does not yet add a desktop delegation control, live model switching, persistent task queues, cross-device agent sessions, or speech/voice identity per assistant. No claim of full production multi-agent integration until the UI/task entry point is connected and owner-device tested.


## P033 accepted and merged — 19 December 2026

- PR [#6](https://github.com/clawahmed-web/Batman-1.0/pull/6) merged to main as `60b65e58517cc7e03a230b28e752ea2a04019f75`.
- P033 provider dispatch and the repository-wide P027–P030 UI workflow both passed on the PR head: [P033 run 50476481585](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476481585) and [UI run 50476481630](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476481630).
- Linux regression: 75 tests × 3; Windows focused P029–P033: 31 tests × 3. No local or owner-device run is claimed.

## P034 — desktop assistant task panel (candidate)

- Adds a bounded task board model, a Qt desktop panel with recipient selection, text task submission, and live task status/result refresh.
- Adds an ASSISTANT TASKS header action. The panel lazily builds the configured provider dispatcher and bounded runtime; P030 permission UI is bound to the existing human consent banner. No task is auto-approved.
- Task input is limited to 8,000 characters; displayed task history is capped at 100 entries. Results are capped at 12,000 characters by P033.
- Tests: five task-board tests plus an offscreen Qt panel smoke test. CI runs full Linux regression three times and Windows board/dispatch/UI tests three times.
- Branch: `qa/p034-desktop-agent-task-panel`. Await both P034 CI jobs before merging. Physical laptop acceptance remains separate.


## P034 accepted and merged — 19 December 2026

- PR [#7](https://github.com/clawahmed-web/Batman-1.0/pull/7) merged to main as `d1808ddf0db2776e8c772ebe3fbdbbb01efb7535`.
- P034 workflow run [50497637070](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497637070): Linux full regression ×3 and Windows task-board/dispatch/UI suites ×3 passed.
- Companion P027–P030 workflow [50497637098](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497637098): actual UI capture, Windows memory/permissions, and regression jobs all passed.
- The desktop ASSISTANT TASKS panel is integrated with the configured provider dispatcher and existing P030 consent banner. Physical laptop acceptance remains separate.

## P035 — task lifecycle controls (candidate)

- Adds request-ID tracking from P030 permissions through AgentHub to AgentTaskRuntime, enabling cancellation only while the task is awaiting human approval.
- Running/approved work cannot be force-killed; cancellation returns false instead of pretending to stop model execution.
- Retry is allowed only for completed failed, denied, or cancelled tasks and submits a new consent-gated request.
- Old terminal task-history rows can be cleaned after a configurable age; active or awaiting-approval tasks are never removed by stale cleanup.
- Desktop panel adds CANCEL PENDING and RETRY FAILED controls.
- Tests cover cancellation boundaries, retry gating, and stale cleanup. Full Linux regression ×3 and Windows lifecycle/dispatch/UI suites ×3 are configured.
- Branch: `qa/p035-task-lifecycle-controls-main`. Await CI before merge.


## P035 accepted and merged — 19 December 2026

- PR [#8](https://github.com/clawahmed-web/Batman-1.0/pull/8) merged to main as `4c4fd0b6c03107d390b72cce636fdd49adec1184`.
- P035 workflow [50497997235](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497997235): Linux full regression ×3 and Windows task lifecycle/board/UI/dispatch tests ×3 passed.
- Companion P034 [50497997300](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497997300), P031 [50497997249](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497997249), P032 [50497997247](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497997247), and P027–P030 UI/Windows checks [50497997233](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497997233) all passed.
- P035 boundary remains: only pending approval can be cancelled; approved/running work is not force-killed. Retry always requires fresh consent.

## P036 — privacy-minimal persistent task history (candidate)

- Adds a bounded SQLite history containing opaque task IDs, sender/recipient profile IDs, lifecycle status, and timestamps only.
- Explicitly excludes task text, prompts, provider responses, conversation content, credentials, and other payloads.
- Startup recovery marks stale nonterminal records as interrupted; retention can prune terminal records after a selected number of days, and users can clear all saved metadata.
- Desktop task panel now exposes KEEP HISTORY, APPLY RETENTION, and CLEAR HISTORY controls.
- Nine focused tests cover metadata-only storage, recovery, status updates, retention, capacity bounds, and clearing.
- Branch: `qa/p036-private-task-history-main`. Await Linux and Windows CI before merge.


## P036 accepted and merged — 19 December 2026

- PR [#9](https://github.com/clawahmed-web/Batman-1.0/pull/9) merged to main as `6f51f56c8fb256ddcd01dce7e6aac2991fe30a66`.
- P036 Linux full regression and Windows focused history suite passed in runs [50503702568](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503702568) and [50503698020](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503698020).
- Companion P034 desktop task panel [50503702477](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503702477), P035 lifecycle [50503702402](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503702402), and P027–P030 UI/security [50503702458](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503702458) passed all jobs.
- The history persists metadata only. No task body, prompt, response, or conversation payload is retained.

## P037 — explicit interrupted-task recovery (candidate)

- Adds a profile-scoped lookup for metadata-only task records.
- Interrupted tasks appear in the task board after restart; users can select one and explicitly resubmit replacement text.
- Original task text is intentionally unavailable because P036 never persists it. The user must provide the replacement text manually.
- Resubmission uses the normal AgentTaskBoard → AgentTaskRuntime → AgentHub → P030 consent path. It creates a new task ID and always requires fresh approval unless an exact existing consent grant already applies.
- No task is replayed automatically. Non-interrupted, missing, and cross-profile records are rejected.
- Adds five focused recovery tests and an assertion for the desktop recovery control.
- Await Linux full regression ×3 and Windows recovery/UI tests ×3 before merge.


## P037 accepted and merged — 19 December 2026

- PR #10 merged to main as `0c3169d888a7b82dcb603f6bab1c77b9739450b5`.
- Latest-SHA P037 Linux recovery regression and Windows recovery/UI suites passed; companion P034 task-panel and P035 lifecycle Windows/Linux suites passed.
- Interrupted tasks are never auto-replayed; recovery requires user-entered replacement text and the ordinary P030 consent path.

## P038 — task-history search and per-record deletion (candidate)

- Adds sender-profile-scoped search across task ID, recipient assistant, and status, plus status filtering.
- Adds individual deletion for owned terminal metadata records. Active tasks and records belonging to another assistant profile cannot be deleted through the board.
- Persists metadata only; no task body, prompt, result, or conversation content is added to storage.
- Adds focused search, filter, profile-isolation, and deletion tests plus three-pass Linux/Windows CI.


## 19 December 2026 · P039 candidate — safe task-history export

- Adds an explicit Save As action for JSON or CSV export of the active assistant's filtered history.
- Export schema is allow-listed to task ID, sender profile, recipient profile, status, and timestamps only. Task text, prompts, model results, and conversation content are excluded.
- CSV cells beginning with spreadsheet formula prefixes are escaped to reduce formula injection risk.
- Implements profile-scoped retention/clear store methods invoked by the P038 board; clearing affects only terminal records owned by the active sender and preserves active work.
- Requires full Linux regression ×3 and focused Windows export/history + Qt UI tests ×3 before merge.


## 19 December 2026 · P039 merged; P040 candidate

P039 PR [#12](https://github.com/clawahmed-web/Batman-1.0/pull/12) merged to main as `79ff376b847916bdfdb8544d1ce36ac08ddfd438`. Linux full regression and Windows focused history/UI tests passed three times each. JSON/CSV export is metadata-only and requires an explicit Save As action. No physical owner-device acceptance is claimed.

P040 completes task-history status filtering by exposing all lifecycle states, including requesting approval, awaiting approval, and running. Require Linux regression ×3 and Windows task-panel tests ×3 before merge.


## P041 — per-assistant humanoid appearance profile foundation (candidate)
- Adds a strict appearance model for body proportions, face/hair, colors, outfit, expression and pose.
- Saves independent assistant-specific JSON profiles atomically; supports safe per-profile reset.
- Rejects unknown assistant IDs, traversal attempts, invalid enums/colors/ranges, malformed documents and profile ownership mismatches.
- Configuration layer only: no rigged humanoid renderer or visual editor is claimed.
- Requires full Linux regression ×3 and focused Windows P041 tests ×3 before merge. See handoff/041.md.


## P042 — source Alpha runtime module closure (candidate)
- Fixes the Windows clean-package launch failure caused by missing `core.runtime_identity`.
- Adds `core.runtime_identity.py` and the P041 `core.avatar_profiles.py` to the explicit source Alpha extension allow-list.
- Builder tests assert both modules are present; secret/path exclusions remain unchanged.
- Require Linux full regression ×3 and Windows package-builder tests ×3, then verify the main-branch A02 clean GUI launch ×3. See handoff/042.md.


## P043 — complete source Alpha extension inventory (candidate)
- A02's next clean Windows launch exposed `core.permissions` missing after P042 added `core.runtime_identity`.
- Expands the explicit source-package allow-list to every project-added Python extension absent from the pinned upstream manifest: profile, identity, permission, AgentHub/runtime/dispatch, task board/history/UI, and avatar profile modules.
- Builder tests assert every allow-listed extension is packaged.
- Requires Linux full regression ×3 and Windows package-builder tests ×3, then main-branch A02 real GUI launch ×3. See handoff/043.md.


## P045 — portable Alpha smoke-test branding (candidate)
- A03's clean executable launch opened a visible `JARVIS — BATMAN 1.0` window but the smoke script waited for obsolete `MARK LVIII` branding.
- Corrects the title assertion and portable setup README; adds a regression test against the stale title.
- Requires Linux full regression ×3 and Windows portable tests ×3, then a new A03 clean-launch run ×3. See handoff/045.md.


## P044 — phone microphone lifecycle and diagnostics (merged)
- PR #17 merged as `d43de6660c70c78946b245598e26229052adeb36`.
- Authenticated status diagnostics; token revalidation throughout the WebSocket; one active phone mic stream; malformed/drop counters; buffered audio flush and immediate desktop-mic restoration.
- Linux full regression ×3 and Windows A04b dashboard protocol tests ×3 passed. P027–P030 companion UI regression passed.
- Physical Android microphone, Wi-Fi, playback and interruption acceptance remains open. See handoff/044.md.


## P045 — portable Alpha smoke-test branding (merged)
- PR #18 merged as `a1cc4df27eed0ede4a7e127dba4f3c0b10b32a6d`.
- Corrected the A03 clean-launch title check from legacy `MARK LVIII` to `BATMAN 1.0`; updated the setup README.
- Linux full regression and Windows portable tests passed three times; companion UI regression passed. A03 still requires a new three-launch clean run.

## P046 — phone microphone health in the mobile dashboard (candidate)
- Adds a live/off/busy microphone indicator, authenticated status polling, received/dropped/invalid frame counters and queue depth.
- Displays distinct expiry/concurrent-stream messages and stops polling when voice ends.
- Requires Linux full regression ×3 and Windows dashboard contract tests ×3. Physical phone acceptance remains separate. See handoff/046.md.


## P046 — phone microphone health in the mobile dashboard (merged)
- PR #19 merged as `021115cf800719bd3149d154023489ac4f33da17`.
- Dashboard now shows MIC OFF/LIVE/BUSY, polls the authenticated P044 status endpoint during capture, exposes received/dropped/invalid counts and queue depth, and explains expired/concurrent sessions.
- Linux full regression ×3, Windows dashboard contract tests ×3, and companion UI regression/capture passed.
- Physical Android microphone, Wi-Fi, speaker and interruption tests remain open.

## P047 — phone microphone input-level diagnostics (candidate)
- Adds transient PCM16 RMS/peak metrics and last-frame age; raw audio is not persisted.
- Adds a live input meter to the mobile dashboard and resets it on disconnect.
- Requires Linux full regression ×3 and Windows phone-audio/dashboard suites ×3. See handoff/047.md.


## P047 — phone microphone input-level diagnostics (merged)
- PR #20 merged as `de422fa940fd9b0516d9dbdd93058e690e97c588`.
- Added transient PCM16 RMS/peak metrics, last-frame age and a live dashboard input meter; no raw audio is recorded or persisted.
- Linux full regression ×3, Windows phone-audio/dashboard tests ×3 and companion UI regression passed.
- Owner-device microphone/speaker tests remain open.

## P048 — mobile speaker self-test (candidate)
- Adds a tap-to-play low-amplitude 440 Hz tone through the phone browser's local AudioContext.
- No audio upload, network request or recording is used.
- Requires Linux full regression ×3 and Windows speaker UI tests ×3. See handoff/048.md.


## P048 — mobile speaker self-test (merged)
- PR #21 merged as `9da7129390620efba1e24b074b84ae0a2f85eca6`.
- Adds a tap-to-play low-amplitude 440 Hz tone through local browser AudioContext; no network request, upload, recording or persistence.
- Linux full regression ×3, Windows speaker UI tests ×3 and companion UI capture passed.
- Physical speaker/Bluetooth routing remains owner-device acceptance.

## P049 — pinned full-body avatar creator pack (candidate)
- Pins MIT editor code and CC0 MakeHuman avatar assets from `ffunch/vrm-avatar-maker` at `1435345c66da752e0e7a3b6cbae2c09bb1766c98`.
- Adds a reproducible optional pack workflow that validates licenses and publishes a release asset; does not enlarge the base installer.
- P050 will add checksum-verified local installation; P051 will integrate VRM handoff per assistant. See handoff/049.md.


## P049 — pinned full-body avatar creator pack (merged)
- PR #22 merged as `ce6eee0b32f62dc90a6d879cf3f902c2a0521dc3`.
- Published release [BATMAN Avatar Creator Pack v1](https://github.com/clawahmed-web/Batman-1.0/releases/tag/avatar-creator-pack-v1).
- Pack asset: 136,023,544 bytes; SHA-256 `05c2ddf57566fb59ccdc72e8d8820615e477857e0a7a4b550414b42232d85f83`.
- Pinned VRM Avatar Maker commit `1435345c66da752e0e7a3b6cbae2c09bb1766c98`; MIT editor, CC0 avatar assets, vendor notices retained.

## P050 — checksum-verified avatar creator installer (candidate)
- Adds explicit, optional download/install of the P049 release; no download at app startup.
- Verifies the pinned SHA-256, checks licenses and required files, blocks zip traversal/symlinks/oversized archives and atomically installs.
- Adds the installer module to source and portable package manifests. See handoff/050.md.


## P050 — checksum-verified avatar creator installer (merged)
- PR #23 merged as `f071ebd1c0628023027245721cf0f7e7d18791b3`.
- Adds explicit install of P049 release with pinned SHA-256 `05c2ddf57566fb59ccdc72e8d8820615e477857e0a7a4b550414b42232d85f83`.
- Validates release checksum, archive size, CRC, paths, symlinks, licenses and editor files; installs atomically and preserves prior valid installation on failure.
- Adds installer to Alpha source and portable executable manifests.
- Linux full regression ×3 and Windows installer/source/portable builder suites ×3 passed.

## P051 — local VRM creator and per-assistant import (candidate)
- Adds AVATAR STUDIO to the Appearance panel.
- Installs/opens the local browser editor on loopback only; imports validated VRM files separately for each assistant profile.
- Imported VRM is stored safely but not yet rendered inside BATMAN. P052 adds the in-app full-body preview. See handoff/051.md.


## P054 — Avatar Studio startup regression (candidate)
- Fixed P051 initialization order: create `AvatarModelStore` before constructing `AvatarCreatorServer`. Previously AVATAR STUDIO raised `AttributeError` on open.
- Added a real offscreen PyQt6 dialog-construction and close test, in addition to source contract checks.
- Clarified preview scope: full-body VRM preview opens in the local browser; main HUD remains head-only. Requires Linux regression ×3 and Windows dialog tests ×3. See handoff/054.md.


## P055 — embedded full-body VRM preview (candidate)
- Adds an in-app Qt WebEngine preview window for imported VRM avatars, using the pinned local Three.js/three-vrm assets and loopback-only model endpoint.
- Adds PyQt6-WebEngine as an application dependency and verifies the portable Windows bundle contains QtWebEngineCore/Widgets, its process executable and core resource pack.
- Keeps a browser fallback for source environments without WebEngine. Tests cover local preview URL loading and portable asset requirements.
- Requires Linux full regression ×3 and Windows dialog/portable-package tests ×3. Main HUD replacement and live facial/body animation remain separate milestones.


## P056 — make an assistant's full-body VRM the main HUD visual (candidate)
- Adds USE AS MAIN AVATAR to AVATAR STUDIO for a profile with an imported VRM and installed creator pack.
- Adds a full-body WebEngine widget to the main HUD stack, with RETURN TO HOLOGRAM control.
- MainWindow owns a separate loopback preview server while the full-body avatar is active and shuts it down when returning to the holographic head or closing BATMAN.
- Camera/video pages remain available; returning from them restores the selected full-body avatar instead of silently switching to the head.
- Requires Linux regression ×3 and Windows Qt HUD widget tests ×3. Requires an imported VRM and physical Windows/GPU validation before claiming actual device rendering. See handoff/056.md.


## P057 — speech-reactive full-body avatar (candidate)
- Routes MainWindow SPEAKING/idle state into the active profile's full-body VRM HUD widget.
- The local preview animates the VRM `aa` mouth expression while BATMAN is speaking and closes it when speech ends.
- State is retained if the WebEngine page is still loading and applied on load completion; no audio is recorded, uploaded or analyzed.
- Requires Linux full regression ×3 and Windows Qt/avatar tests ×3. This is speech-state mouth movement, not phoneme-level lip sync. See handoff/057.md.


## P058 — idle full-body avatar animation (candidate)
- Adds periodic VRM blink expression and subtle chest/spine breathing movement to the local full-body preview.
- Preserves the P057 speech-reactive `aa` mouth expression and head idle motion.
- No audio capture, model inference or remote rendering. Animation is local and frame-driven.
- Requires Linux full regression ×3 and Windows avatar preview tests ×3. See handoff/058.md.


## P059 — full-body avatar camera reset controls (candidate)
- Adds a RESET VIEW action to both AVATAR preview dialogs and the main HUD avatar toolbar.
- The local preview resets OrbitControls camera position and target without reloading the VRM or restarting the server.
- Adds a regression test for the JavaScript reset hook and Qt button-to-page call.
- Requires Linux full regression ×3 and Windows avatar tests ×3. See handoff/059.md.


## P060 — persist per-assistant main HUD avatar selection (candidate)
- Adds an atomic, validated `hud_selection.json` preference map to AvatarModelStore, isolated by assistant profile.
- USE AS MAIN AVATAR persists the selected profile; RETURN TO HOLOGRAM clears only that profile's selection.
- BATMAN restores the active runtime profile's saved full-body avatar after startup. Closing the app stops the preview server but preserves the preference.
- Deleting a VRM clears its HUD selection. Corrupt or unsafe preference files fail closed.
- Requires Linux full regression ×3 and Windows model-store/dialog tests ×3. See handoff/060.md.


## P061 — per-assistant VRM facial expression presets (candidate)
- Connects the existing AvatarProfileStore `expression` setting to AVATAR STUDIO and the full-body renderer.
- Adds a per-profile selector: neutral, happy, thinking, concerned, focused. Selection is saved independently for each assistant.
- Preview and main HUD apply the selected expression after WebEngine page load; speech-reactive mouth, blink and camera reset remain active.
- Maps presets to standard VRM expressions: happy, surprised, sad and angry at low weights; neutral clears preset weights.
- Requires Linux full regression ×3 and Windows avatar/profile tests ×3. See handoff/061.md.


## P062 — avatar preview reload and WebGL failure recovery (candidate)
- Adds RELOAD MODEL to both the preview dialog and main HUD avatar toolbar.
- Catches WebGL renderer creation failure and displays a clear fallback message; handles WebGL context loss with recovery guidance.
- Reload reuses the existing loopback URL and does not reinstall the creator or reimport the VRM.
- Adds Qt reload-button and WebGL failure-path tests. Requires Linux full regression ×3 and Windows avatar tests ×3. See handoff/062.md.


## P063 — auto-fit VRM camera to imported model bounds (candidate)
- Computes the imported VRM's world-space bounding box and centers the orbit target on the model.
- Fits camera distance, clipping planes, orbit limits and floor footprint to each model's actual dimensions.
- RESET VIEW now returns to that model-specific fitted camera rather than a fixed-size assumption.
- Requires Linux full regression ×3 and Windows avatar preview tests ×3. See handoff/063.md.


## P064 — aspect-aware VRM camera fit (candidate)
- Replaces the fixed camera-distance heuristic with a bounding-sphere fit constrained by both vertical and horizontal field of view.
- Adapts to portrait/landscape viewport aspect ratios, keeps reset view model-specific, and derives clipping/orbit limits from model bounds.
- No model/profile data or network behavior changes. Requires Linux regression ×3 and Windows avatar tests ×3. See handoff/064.md.


## P065 — correct profile selector memory disclosure
- Corrects the selector tooltip and selection log: each assistant has a separate conversation-memory store through P029; switching remains next-startup only.
- Extends the actual Qt capture to assert that the selector accurately explains separate memory.
- Requires full Linux regression ×3, Windows profile-memory tests ×3 and actual UI captures ×3. Live switching is not introduced.


## P052 — Qwen3 actual-weight acceptance retest after P065
- Rebased the P052 test correction onto the P065 mainline to avoid documentation conflicts.
- The real Qwen3 workflow accepts `قاهرة` and `القاهرة` (including common spelling variants), allows 360 seconds per request, and has a 60-minute Windows Ollama budget.
- A04 runs on pull requests with actual local `qwen3:4b` weights, cloud disabled, three trials and evidence upload. Keep A04 open until it passes.


## 20 December 2026 · P072–P074

- P072 merged: `8e2f9a025d040c6c9e4b8c5606a5881054eeff81` — eight editable persona presets, separate from avatar appearance; Linux and Windows/Qt acceptance passed.
- P073 merged: `a36fced33f02c8fa4a2461559a690d95b8c812d6` — saved per-assistant appearance is applied to the local VRM preview.
- P074 candidate PR #52 — profile-scoped appearance editor for body/face presets, hair/outfit preferences, proportions and color values. Compatible bone/material mappings are applied where available; mesh replacement for arbitrary VRMs is explicitly not claimed. Await focused Linux/Windows Qt CI ×3 before merge.
\n\n## P075 — VRM capability-aware preview (candidate)\n- Added a local capability inspector for the active VRM: humanoid bones, available expression presets, mesh names and material names.\n- Preview shows supported/unavailable appearance capabilities per loaded model instead of implying every VRM supports every control.\n- No generic hair/clothing mesh replacement is claimed.\n- Validation pending: Linux and Windows focused regression ×3.\n\n\n## P076 — Licensed accessory asset catalog (candidate)\n- Adds a local, per-assistant catalog for hair/outfit GLB accessories.\n- Requires explicit license and attribution fields; accepts optional HTTPS source provenance.\n- Validates GLB structure, disallows external resource URLs, and verifies SHA-256 on listing.\n- Records optional compatible VRM model hash. No automatic attachment is claimed; assets remain catalogued until model-specific mapping exists.\n- Linux/Windows validation pending ×3.\n

## Mainline reconciliation — P077–P083 (20 December 2026)

The entries above contain stale candidate labels. Current merged status:

- **P077 — merged:** rigid GLB accessory attachment bound to assistant profile, exact VRM SHA-256, asset SHA-256 and explicit allowlisted humanoid anchor. Skinned/morph-target accessories are rejected.
- **P078 — merged:** local accessory catalog selection, anchor selection, and preview attach/remove controls.
- **P079 — merged:** validated humanoid anchor and bounded position/rotation/scale mapping.
- **P080 — merged:** size-ratio fit diagnostics are heuristic only; not collision detection.
- **P081 — merged:** opt-in world-space bounds overlay.
- **P082 — merged:** bounds overlay is exclusive to the currently selected attached accessory and refreshes/cleans up on selection changes/removal.
- **P083 — merged:** live transient preview for position, rotation, scale and anchor edits. The same profile/model-bound transform validation is applied; only explicit APPLY / SAVE POSITION persists. Selected bounds refresh during edits.

P082 merge commit: `7640b393670fd0be9801a758467ba2ecbe875e2d` (PR #60).
P083 merge commit: `33566af97535858859486199fc79aabaeb9da600` (PR #63). Dedicated P083 Linux and Windows accessory regression suites passed three repetitions each.

Limitations remain: no arbitrary hair/clothing mesh replacement, skinned-mesh retargeting, collision detection, or owner-device visual acceptance is claimed.

## Mainline reconciliation — P084–P088 (20 December 2026)

- **P084 — merged:** restore persisted accessory transforms and anchors when selection changes; transient previews are discarded.
- **P085 — merged:** explicit DISCARD UNSAVED PREVIEW restores the saved transform without persisting the preview.
- **P086 — merged:** expose MAPPING SAVED / UNSAVED PREVIEW state and clear the unsaved state after save or discard.
- **P087 — merged:** reset mapping save-state after successful accessory attach/removal.
- **P088 — merged:** reset transform input controls after removing the selected accessory; saved-state indicator returns to MAPPING SAVED.

P088 PR #70 was merged as `034371b23c9bbff97ee25b1e583e2dc82957f165`. Its exact head `bd7a95ae545c2a7c623771f7154351b5934f0f62` passed the dedicated Ubuntu and Windows accessory UI regression job three times per platform.

These CI results verify the focused UI contract tests, not visual acceptance on the owner's PC. The editor still requires owner-device review with a real VRM and compatible GLB.


## P089 — Saved Persona Library (20 December 2026)

- **P089 — merged:** persistent user-owned persona storage independent from assistant profiles and avatar assets.
- Supports create, list, retrieve, edit and delete; stable collision-safe IDs; case-insensitive unique names; 64-entry cap; bounded text; optional source preset provenance.
- Writes atomically and refuses to overwrite malformed/corrupt existing library data.
- PR #72 merged as `66ecf579fc150ea313f512c3ec9498ee0dc99d28`. The exact PR head `a7780da256262d43bb0424492349262168f6fad7` passed dedicated Ubuntu and Windows tests three times each.
- Scope boundary: P089 adds the storage/API layer only. The Qt Persona Library UI and apply-to-assistant workflow are not yet connected. No owner-device acceptance is claimed.


## P090 — Persona Library UI (20 December 2026)

- **P090 — merged:** Qt Persona Library manager supports browse, create, edit, delete with confirmation, and select.
- Entry points are available in Create Assistant and Customize Assistant. Choosing a saved Persona copies its instruction text into the active editor; Persona remains separate from avatar, voice, profile identity and memory.
- Dedicated workflow run `50625060578` passed on exact PR head `01e89db038e6cfefbae30df3cfab1213a745dbaf`: four Qt behavior tests passed three times each on Ubuntu and Windows. Ubuntu installs required Qt runtime libraries; tests fail rather than silently skip on Qt import errors.
- PR #74 merged as `39c1b3a3537c638fb4a48630556cf516994c71cf`.
- No owner-device visual acceptance is claimed.

## P091 — Built-in preset import and Persona search (20 December 2026)

- **P091 — merged:** Persona Library can copy any built-in preset into an editable user-owned draft; only SAVE creates the saved copy.
- Source preset ID is retained as provenance. Live case-insensitive search filters saved persona names without modifying or deleting records.
- Dedicated workflow run `50625203295` passed on exact PR head `e824462370b4346296ef1f1c5c104f28507736ea`: two Qt behavior tests passed three times each on Ubuntu and Windows.
- PR #75 merged as `fc50c987377a758521fa850cee1d757f6a4d3db1`.
- No owner-device visual acceptance is claimed.


## P096 — linked Persona lifecycle controls (20 December 2026)
- **P096 — merged:** Customize Assistant displays the linked saved Persona's human-readable name, identifies missing library entries while retaining copied instructions, and provides UNLINK without clearing the current instruction text.
- PR #83 merged as `2a94fd580713c65faa553e0c16e13e3a5b4f0fd8`. Exact head `c54e83f2d215cb520c791a584f06f70102300d0c`; dedicated Ubuntu and Windows jobs passed, including three repetitions of P096/P095/P094/P093 focused tests.
- No owner-device visual acceptance is claimed.

## P097 — disclose linked assistants before Persona deletion (candidate)
- Adds a read-only lookup for assistant profiles that reference a saved Persona.
- DELETE confirmation names all linked assistants and explains that deletion preserves their profile records and copied-instruction fallback; cancellation leaves the library record intact.
- Adds regression coverage for multiple linked assistants, fallback after confirmed deletion, cancellation, and invalid reference rejection.
- Await exact-head Ubuntu and Windows focused regressions ×3 before merge. See `handoff/P097.md`.


## P097 — linked-assistant deletion impact disclosure (20 December 2026)
- **Merged:** Persona deletion now identifies all linked assistant profiles before asking for confirmation.
- PR #84 merged as `c9ab25dc715c1e06c171256cccb930e07a0f3c6b`; exact-head dedicated workflow `50631088158` passed on Ubuntu and Windows, including three repetitions of the P097/P096/P095/P094 focused suites.
- Deletion does not rewrite assistant profiles. Their copied instructions remain the fallback when the library entry is gone.
- No owner-device visual acceptance is claimed.

## P098 — explicit detach of linked assistants (candidate)
- Adds a separate DETACH LINKS action for a selected saved Persona.
- Requires confirmation and names all affected assistants. Detaching clears only their saved Persona reference while preserving each profile's copied instruction text.
- The Persona library entry remains saved. Cancel leaves all references untouched. Identity, avatar, voice and memory are not changed.
- Await exact-head Ubuntu and Windows focused regressions ×3 before merge. See `handoff/P098.md`.


## P098 — explicit detach of linked assistants (20 December 2026)
- **Merged:** Persona Library now provides a separate DETACH LINKS action for a selected saved Persona.
- PR #85 merged as `8da5e8ac0d2da6946d38f2dc0cbf2049ac58781d`; exact-head workflow `50631463256` passed on Ubuntu and Windows. P098/P097/P096/P095/P094 focused tests ran three times on each platform.
- Detaching clears only the profile's Persona library reference. Each assistant's own copied instruction text remains unchanged; the saved Persona entry, identity, avatar, voice and memory remain intact. Cancel preserves all links.
- No owner-device visual acceptance is claimed.

## P099 — multi-recipient task delegation (candidate)
- Replaces the single-recipient picker with a checkable list of assistants.
- One submitted task is delivered as separate recipient-scoped requests; each assistant receives an independent consent prompt and existing private context.
- Partial recipient failure does not discard successful submissions; no selection blocks dispatch.
- Adds Qt coverage for multi-recipient delivery, independent approvals, partial failure and empty selection.
- Await exact-head Ubuntu and Windows focused regressions ×3 before merge. See `handoff/P099.md`.


## P100 — persistent task batch grouping (20 December 2026)
- **Merged:** PR #89, merge commit `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`.
- Multi-recipient dispatch now has a stable opaque batch UUID; each recipient retains a separate task, approval and private context.
- Batch identity persists in metadata and exports, supports search, and survives retry/interrupted-task resubmission. Task prompts and provider output remain out of SQLite.
- Exact-head P100 regression and related task-history CI passed on Ubuntu and Windows. This does not constitute owner-device visual acceptance.

## P101 — batch overview and consent-gated result sharing (candidate)
- Adds a selectable Batch Overview with per-recipient status counts while retaining individual task rows and results.
- Adds a separate SHARE RESULT action. The user must select exactly one recipient and confirm; the share is dispatched as a new task through the normal recipient approval flow.
- Shared output is treated as untrusted reference context. It does not merge assistant memories, profiles, or conversations.
- Adds a bounded SQLite audit table containing source task ID, share task ID, sender, recipient, status and timestamps only. Result content is never passed to the audit store.
- Adds tests for share eligibility, new approval requests, sender-scoped audit metadata, content exclusion from SQLite, and UI controls.
- Branch: `qa/p101-batch-overview-sharing`. Await exact-head Ubuntu/Windows CI ×3 before merge.


## P101 — batch overview and consent-gated result sharing (20 December 2026)
- **Merged:** PR #90, merge commit `b6100f5cd77a0bdd8dd226083dce4e9d76207f97`.
- Batch Overview groups recipients and shows per-recipient status counts while preserving independent task rows and contexts.
- Result sharing requires sender confirmation and creates a separate recipient approval request.
- Share audit records only IDs, sender/recipient, status and timestamps; no result content is stored.
- Exact-head Ubuntu/Windows tests, Qt capture, and Windows Alpha/portable packaging workflows passed.

## P102 — pending-share revocation (candidate)
- Adds a separate REVOKE PENDING SHARE control with a second explicit confirmation.
- Revocation is permitted only while the recipient approval request remains pending; running or completed shares cannot be retracted.
- Successful revocation cancels the recipient task and records `revoked` in the metadata-only share audit.
- Automatic expiry is intentionally deferred until a reliable scheduler and runtime cancellation contract are available.
- Branch: `qa/p102-share-revocation`; await exact-head Ubuntu/Windows regression ×3.

- P102 extends task-history retention/clear/delete semantics to metadata-only share audit rows; active share requests remain preserved.



## P102 — pending-share revocation (20 December 2026)
- **Merged:** PR #91, merge commit `cbc83e41ca0620477fe6bee17da1d2cb530ac17c`.
- Added a separately confirmed REVOKE PENDING SHARE action.
- Revocation is permitted only while recipient approval remains pending and the runtime ticket is available.
- Successful revocation cancels the recipient task and records `revoked` in metadata-only audit; task history records `cancelled`.
- Share-audit cleanup now follows retention, profile clear, and explicit delete semantics while preserving active events.
- Exact-head Ubuntu and Windows regressions passed three repetitions: 7 UI + 18 board + 14 SQLite tests per repetition on each platform.
- P034–P040, P069, P099–P101, actual UI capture, Windows Alpha and portable clean-launch workflows passed on the exact head.
- Automatic expiry remains deferred.

## P103 — candidate
- Inspect and harden the runtime's approval-versus-revocation state transition.
- Add race, duplicate-revoke and cancellation-failure coverage.
- Do not implement expiry without reliable scheduler and cancellation guarantees.


## P103 — approval/revocation race safety (candidate)
- Uses the real `AgentTaskRuntime` and `permissions.resolve_request` path, not a fake cancellation runtime.
- Approval and revocation race through the same pending-request registry; its atomic removal allows exactly one winner.
- Releases the resolved permission-request ID from runtime memory when a task finishes, preventing stale mapping accumulation.
- Adds 40 simultaneous approval/revocation races per test invocation, plus duplicate-revoke and failed-resolution recovery tests.
- Dedicated Ubuntu/Windows workflow repeats the runtime race and existing permission-consent suites three times.
- Branch: `qa/p103-approval-revocation-race`; do not merge until exact-head CI passes.


## P104 — queued independent consent requests (candidate)
- Replaces the single-pending-request rejection with a FIFO queue, capped at 32.
- Only the visible request can be approved. A queued request may be cancelled independently by its owning runtime.
- Resolving the active request promotes the next unexpired request. Expired queued requests are denied and their task callbacks are cancelled.
- Consent UI is not shown until the runtime has registered the request ID; this closes a shutdown-before-registration race.
- Runtime shutdown revokes all still-pending requests, including queued requests; approved/running work is not forcibly interrupted.
- Adds tests for independent approvals, FIFO promotion, queued cancellation, request-registration ordering, expiry, queue capacity and shutdown cleanup.
- Dedicated Ubuntu/Windows workflow repeats P030, P031, P032, P034 board and P103 runtime regressions three times.
- Branch: `qa/p104-queued-consent-requests`; do not merge until exact-head CI passes.


## P104 — queued independent consent requests (merged)
- **Merged:** PR #94, commit `cddf510c61c7528ca555fbb8655e40c9f518c4ae`.
- Exact-head workflow `50644767109` passed Ubuntu and Windows; P030, P031, P032, P034 task-board and P103 runtime suites ran three repetitions per platform.
- P031 workflow `50644767133` and P069 workflow `50644767122` passed on both platforms.
- Bounded FIFO queue (32), independent approvals, queued cancellation, fail-closed expiry, request-registration barrier, serialized banner transitions and runtime-shutdown cleanup.
- Task/result content is not persisted. CI does not equal owner-device acceptance.

## P105 — approval queue visibility (candidate)
- Add a read-only active/queued state query from permissions through runtime and task board.
- Distinguish the request currently displayed in the consent banner from requests waiting in FIFO order.
- Keep this state ephemeral; do not add queue positions to SQLite or treat queueing as approval.
- Add runtime, board and Qt UI coverage for promotion and cancellation.
- Branch: `qa/p105-approval-queue-visibility`; await exact-head CI before merge.


## P112 — Alfred default assistant and Batman role separation (candidate)
- Adds ALFRED as a new built-in assistant profile; JARVIS, EDITH, FRIDAY, ULTRON, VISION and KAREN remain selectable under their existing stable IDs.
- Fresh installs without an explicit active-profile choice now default to ALFRED. An explicitly saved profile selection, including JARVIS, is preserved.
- Existing six-profile configuration files are migrated additively. Existing display names, Persona text and Persona references are retained; ALFRED is appended. The profile cap rises by one to avoid dropping custom profiles.
- Runtime prompt makes the role boundary explicit: BATMAN is the product, the user is Batman, and the selected assistant is not Batman.
- Alfred's instructions request composed, discreet, tactful behavior and refined British English; they only request a British audio accent when the selected voice actually supports it.
- Alfred defaults to the existing Gemini Live Charon voice. The 100+ multilingual voice browser and confirmed British-accent audio selection are not part of P112 and remain follow-up work.
- Focused tests cover fresh install, additive migration, preserved JARVIS selection, prompt roles, Persona preset preservation and voice isolation. Ubuntu/Windows CI ×3 pending exact-head validation.
- See [handoff/P112.md](handoff/P112.md). No owner-device audio or visual acceptance is claimed.


## P113 — multilingual Microsoft Edge voice catalogue (candidate)
- Adds an optional Microsoft Edge TTS provider to the pipeline engine. It uses the real remote voice catalogue and does not require an API key; it does require internet access.
- The catalogue is fetched asynchronously when ENGINE & PROVIDERS opens, cached for the session, and displayed with friendly name, locale and gender while preserving stable voice IDs as stored values.
- Alfred's provider default is `en-GB-RyanNeural`, a British English male voice. Users can choose from the live multilingual catalogue; the exact count is provider-controlled and is never hard-coded.
- MP3 is decoded to BATMAN's 24 kHz mono PCM using PyAV and NumPy. Optional packages: `edge-tts`, `av` and `numpy`.
- The provider uses the current `edge-tts` stream constructor and resolves a retired Ryan voice ID to a currently published British voice; it fails clearly if the live catalogue contains no British English voice.
- Provider registry now distinguishes online no-key services from key-required cloud providers.
- Focused metadata and registry tests run three times on Ubuntu and Windows. A live network smoke test verifies 100+ voices, Arabic and British English locales, and successful British-voice MP3-to-PCM synthesis. Physical speaker playback still needs owner-device acceptance.
- See [handoff/P113.md](handoff/P113.md). This provider is currently a pipeline-wide TTS selection; per-assistant voice routing remains a separate follow-up.


## P115 — profile-registry expansion compatibility (candidate, 20 December 2026)
- P112 added ALFRED while preserving the existing assistant identities, increasing the built-in registry from six profiles to seven.
- Replaced the P034 task-recipient UI test's hard-coded count with the registry-derived count minus the sender.
- Replaced the Windows Alpha smoke's hard-coded profile count with an explicit required built-in identity set (ALFRED, JARVIS, EDITH, FRIDAY, ULTRON, VISION, KAREN).
- This is a test-contract correction; it does not change runtime profile registration or user profile data.
- Trigger exact-head Ubuntu/Windows P034 UI, P105 approval-queue, and Windows Alpha smoke workflows. Merge only after relevant checks pass.
- See handoff/P115.md.

## P115 — profile-registry CI compatibility (open; exact-head validation pending)
- PR #106: https://github.com/clawahmed-web/Batman-1.0/pull/106
- Corrected stale fixed-size expectations after P112 introduced ALFRED as the seventh built-in assistant identity.
- P034 task-recipient tests now derive the count from the registry, excluding the sender.
- Windows source-Alpha UI capture validates the required built-in IDs.
- Windows x64 portable smoke validates the required IDs in the extracted package; it no longer rejects the valid seven-profile configuration.
- Added a regression test to prevent reintroducing the portable fixed-count assertion.
- On prior head `6047ce82a05cf5e479e82247151b4055e41a21a6`, P027–P030, P105, A02, P103, P037 and P038 checks passed. A03 packaging passed but clean-launch exposed the remaining fixed-six assertion in `windows_alpha/smoke.ps1`.
- Follow-up head: `acf538d9754c50f7d8cac7a4f7f4194cd92c8c24`. Exact-head A03, P045, P027–P030, P105 and Windows source-Alpha checks have been triggered; results are pending.
- Keep draft until all exact-head required checks pass. CI is not owner-device acceptance.

## P117 — preserve dynamic VRM avatar motion (candidate)
- Removes the experimental static Pose selector and manual bone-rotation overrides from Avatar Studio and the local preview.
- Preserves the VRM runtime update and facial expression hooks. Before P118, the preview's procedural body movement was limited to subtle head/chest offsets; `vrm.update(delta)` alone did not prove a full-body idle animation or imported motion clip.
- Leaves legacy AvatarAppearance.pose values untouched for backward compatibility; the preview no longer reads or applies them.
- Adds regression assertions that static pose overrides stay absent and vrm.update(delta) remains active.
- Branch: qa/p117-avatar-pose-editor; exact-head Ubuntu/Windows and P057/P058 avatar-motion workflows must pass before merge.


## P118 — smart additive full-body avatar motion (candidate)
- Adds `avatar_motion.js`, a continuous additive motion layer for humanoid VRM bones: hips, spine, chest, head, arms and upper legs.
- State inputs cover idle, listening, speaking, thinking, happy, concerned, focused and standby. Speaking creates restrained rhythmic arm/head gestures while the underlying idle movement continues.
- Built-in motion styles vary by assistant identity; Persona behavior and avatar motion remain separate systems.
- The controller removes its prior offset before `vrm.update(delta)`, then reapplies a new offset, avoiding cumulative rotations and preserving the source pose/animation as the base.
- Respects `prefers-reduced-motion` and skips absent bones. The capability panel reports whether the loaded humanoid has the minimum rig for procedural body motion.
- Exact-head CI and real VRM/browser visual acceptance are pending; Node unit tests are not visual or hardware acceptance.
- See `qa/p118-smart-avatar-motion-rebased` and the P118 handoff entry in `NEXT_PATCH.md` (PR #117).

## P119 — avatar state lifecycle (merged)
- PR #118 merged as `de43d5b320ccb5b142fed1d12cff97df87b5bb66` after all 32 exact-head workflow runs succeeded.
- Adds one shared JavaScript normalizer for motion states and aliases: PROCESSING maps to THINKING; MUTED maps to STANDBY; unsupported states are rejected.
- Makes speaking temporary. The motion controller remembers the state that was active before speech and restores it when speech ends, including LISTENING and THINKING.
- Aligns the preview's public JavaScript state API and Python AvatarHudWidget behavior; changing expression updates the active state without leaving a stale speaking flag.
- Adds regression coverage for aliases, invalid states, speech resume, Python HUD state transitions and preview integration.
- P058 now runs when the Python HUD state bridge changes.
- See `handoff/P119.md`. Keep the PR draft until exact-head Node, Ubuntu and Windows checks pass.


## P120 — VRM load and disposal lifecycle (candidate)
- Loads the selected VRM binary once and uses the exact same bytes for SHA-256 verification and GLTF parsing.
- Adds cancellable, generation-guarded model loads so a superseded request or closed preview cannot replace the current Avatar. A failed replacement leaves the current Avatar intact.
- Adds an explicit reload hook, deterministic old Avatar/accessory/motion cleanup, resource disposal, and animation-frame cancellation on pagehide.
- Guards asynchronous accessory attachment against model replacement.
- Adds regression assertions for single-payload loading, stale-result rejection, accessory races and cleanup. Exact-head CI and real browser/WebGL visual acceptance are pending.
- Branch: `qa/p120-vrm-load-lifecycle`.

## 21 December 2026 — P120 merged / P121 candidate
- P120 PR #119 merged as `c06acae1bc357cc428f059174733b7fcb42f755e` after all 32 exact-head GitHub Actions workflows passed.
- Exact P120 head `8c6bb3ff3c094e508dcd9deda67bc206a0679346` included the final accessory-catalog cancellation fix and passed dedicated Windows/Ubuntu lifecycle regression jobs.
- P121 branch: `qa/p121-smart-eye-head-attention`.
- Adds continuous, subtle gaze/head attention for idle, listening, speaking, thinking, focused and standby states; respects reduced motion; safely skips absent eye bones.
- Attention offsets are removed before the VRM animation update and layered after the full-body motion controller, preserving imported clips as the base pose.
- Dedicated Node and Python tests plus `.github/workflows/batman-p121-smart-attention.yml` repeat on Ubuntu and Windows three times.
- Exact-head CI and real VRM visual review are pending. See `handoff/P121.md`.


## P122 — humanoid rig diagnostics (candidate)
- Adds read-only normalized-bone inspection and a structured report for full, partial, limited and unsupported rigs.
- Feature flags independently gate full-body/upper-body motion, head/eye attention, hand gestures and leg motion.
- Safe fallbacks preserve imported animation and disable only unsupported procedural layers.
- Dedicated Node tests cover full/partial/limited/non-VRM cases; Ubuntu/Windows workflow repeats the suite three times. Results pending exact-head CI.
- Branch: `qa/p122-humanoid-rig-diagnostics` (stacked on P121 candidate).
- Follow-up integration: the live VRM preview now runs the read-only rig diagnostic after model installation and displays rig status, enabled motion layers, missing core bones, fallbacks and warnings in a dedicated panel; it also exposes the report as `window.batmanVrmRigDiagnostics` for acceptance/debugging.
- Preview integration is covered by the Python page-contract suite, now included in the three-repeat Windows/Ubuntu P122 workflow. Latest exact-head CI is running; no browser/WebGL visual acceptance is claimed.



## P123 — rig-aware procedural motion fallbacks (in progress)
- Adds a capability-driven bone allowlist. The preview diagnoses each candidate VRM before constructing its motion controller and only enables motion layers justified by the actual rig.
- Incomplete core hips/spine/head chain disables procedural body offsets entirely, leaving imported animation authoritative. Partial rigs retain only supported torso/head, arm and leg layers; missing limbs are never synthesized.
- Controller accepts an optional `allowedBones` list; default behavior remains backward-compatible for existing callers.
- Adds tests for selected bone sets and controller allowlist enforcement, plus three-repeat Node/Python suites on Ubuntu and Windows.
- Browser/WebGL and owner-device visual acceptance remain separate.


## P124 — smooth expression state layer (candidate)
- Adds a lifecycle-managed VRM expression controller that blends emotion presets instead of snapping expression weights each frame.
- Keeps speech mouth (aa) and blink channels independent while clamping weights and smoothing transitions.
- Creates the controller with the candidate VRM, disposes it on failed load/replacement/pagehide, and preserves the existing assistant expression presets.
- Adds focused Node tests, preview integration assertions and three-repeat Ubuntu/Windows regression workflow.
- Real browser/WebGL expression quality and model-specific preset support remain separate acceptance checks.


## P125 — audio-driven VRM viseme input (candidate)
- Replaces the preview's synthetic time-based mouth flap with an explicit receiver for real playback viseme frames: `window.setBatmanVisemeFrame([level, openness, width])`.
- Maps actual playback frame values into standard VRM `aa/ih/ou/ee/oh` expression weights; applies silence gating, clamping and smooth interpolation while keeping emotion and blink independent.
- Adds focused JS tests and preview contract assertions; Ubuntu/Windows three-repeat CI workflow is included.
- The current browser preview receiver is not yet wired to the Python playback producer. P126 is the end-to-end transport bridge; until then this is a receiver/controller implementation, not complete audio lip-sync.


## P126 — browser VRM audio-viseme playback bridge (candidate)
- Connects the existing PCM-derived playback viseme frames to the full-body VRM HUD. The previous P125 receiver was browser-side only; the desktop playback path still fed only the classic Qt HUD.
- Adds a QWebEngine widget forwarding method and a main-window routing method that preserves the classic HUD while also forwarding the same frames to the active VRM widget.
- Browser preview now consumes a bounded, timestamped frame schedule against the desktop's predicted audible start time, appends contiguous audio batches and clears the mouth after the schedule ends.
- No audio/transcript network transport or new server endpoint is introduced; frames travel only through the existing local embedded WebEngine page.
- Adds focused source-contract tests and a dedicated three-repeat Ubuntu/Windows workflow.
- Browser/WebGL visual quality and real speaker synchronization on the owner's PC remain separate acceptance checks. Arabic transcript phoneme mapping remains limited by P125; audio-derived fallback is retained.


## P127 — interruption-safe VRM viseme reset (candidate)
- Adds an explicit browser-side viseme schedule clear operation that clears queued frames and the currently applied mouth target together.
- The desktop VRM widget invokes the clear operation whenever its speaking state transitions to non-speaking, including interruption, normal completion and shutdown paths that already publish the idle/listening state.
- Prevents queued frames from becoming active again on the next animation tick after a stop event; no new audio transport or permission surface is introduced.
- Adds focused Python source-contract coverage and a three-repeat Ubuntu/Windows workflow with Node scheduler/expression regressions.
- Real device interruption timing and WebGL facial recovery remain separate acceptance checks.

 
## P128 — reject late viseme frames without rewinding playback (candidate)
- Track the latest browser playback timestamp sampled by the scheduler.
- Drop incoming audio-derived batches whose audible window has already elapsed; trim only the elapsed prefix from partially late batches.
- Ignore backward wall-clock samples so a system clock adjustment cannot replay an earlier mouth frame.
- Reset the monotonic guard only when the viseme schedule is explicitly cleared.
- Add Node regressions for fully late batches, partial late trimming and backward-clock movement.
- Exact-head Ubuntu/Windows CI is required; this does not establish real speaker synchronization or visual quality.
- Branch: `qa/p128-viseme-late-frame-guard`; stacked on P127.


## P131 — expression controller hardening (candidate)
- Ignores malformed expression mapping containers/descriptors and only registers non-empty names with finite weights.
- Uses one validated mapping for both target computation and managed channel registration.
- Makes target changes reject work after disposal.
- Makes teardown idempotent and best-effort: all managed channels are attempted even if one external VRM manager setter throws; failed channel names are returned to the caller.
- Adds malformed-config and throwing-manager regressions plus a three-repeat Node workflow on Ubuntu and Windows.
- Browser/WebGL quality with real VRM files remains a separate acceptance gate.
- Branch: qa/p131-expression-controller-hardening, stacked on P130 candidate.


## P132 — viseme scheduler overlap merge guard (candidate)
- Prevents delayed, earlier-starting audio callbacks from replacing a newer queued viseme window.
- Merges only the unique prefix and any suffix beyond the queued window; existing overlap remains authoritative. Rejects disjoint stale batches.
- Short forward overlaps preserve queued future frames; one-frame gaps become explicit closed-mouth frames instead of compressing playback time.
- Adds scheduler regressions and three-repeat Ubuntu/Windows CI. Real audio-device timing and WebGL acceptance remain separate.
- Branch: qa/p132-viseme-overlap-merge-guard, stacked on P131.


## P129 — clear visemes on every speech-state exit (candidate)
- Branch: `qa/p129-viseme-state-transition-guard`.
- Centralizes the transition rule: clear queued and active visemes when leaving SPEAKING, but preserve continuous batches while remaining in SPEAKING.
- Adds Python preview-contract regressions and a three-repeat Ubuntu/Windows workflow.
- Exact-head P129 CI at `d67d024044ed2e4143964ca38b12fe3d7478f7ad` passed on both platforms; the stacked P122–P128 workflows also passed on that head.

## P130 — reset viseme state across avatar reload and teardown (candidate)
- Branch: `qa/p130-viseme-model-lifecycle-guard`, stacked on P129.
- Adds one `clearCurrentAvatar()` cleanup path that clears queued/active visemes before disposing expression, attention and motion controllers, detaches accessory handles, disposes the previous VRM scene and resets model capability state.
- A successful replacement calls the cleanup only after the candidate VRM has loaded and its controllers have been constructed, so a failed replacement leaves the current avatar intact.
- Uses model-generation checks and AbortController to reject stale fetch/parse/appearance work; pagehide teardown also routes through the central cleanup path.
- Regression tests cover cleanup order, replacement, stale speech state and pagehide routing.
- Exact-head `110ea9d9550fae917f3ceb650a7d6ed16fddd60a`: P130 lifecycle workflow run [50776598024](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50776598024) passed on Ubuntu and Windows; each platform ran the focused lifecycle, preview and Node regression suites three times.
- CI is source-level evidence. Real browser/WebGL model replacement, actual audio interruption and owner-PC GPU behavior remain separate acceptance checks.


## P132 timing-safety correction
- Mixed-validity batches preserve frame timing: malformed frame slots become closed-mouth silence rather than being filtered and shifting later visemes earlier.
- Fully malformed batches remain rejected. Regression coverage asserts the exact audible timestamps around an invalid middle frame.


## P133 — reject stale viseme batches after interruption (CI-verified; device acceptance pending)
- Branch: `qa/p133-viseme-interrupt-epoch-guard`; exact current head at code validation: `1bb2a831a837b851b9da8a3fffe9b2da84770291`.
- Tags received PCM chunks with the current monotonic speech generation; rejects stale chunks before viseme generation/dispatch; batches never mix generations; newer-generation chunks are held for the next playback pass.
- Advances generation on interruption, normal stop and reconnect; serializes generation checks/clears in the classic HUD and full-body VRM widget; browser preview rejects stale schedule calls.
- Preserved the original CRLF line endings in `app/main.py`, reducing its reported diff from 6,290 line changes to 124 meaningful additions/deletions.
- Exact-head dedicated push run [50782137700](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50782137700), dedicated PR run [50782144114](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50782144114), and integrated lifecycle run [50782144191](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50782144191) passed on Ubuntu and Windows. Focused suites repeated three times per platform.
- Audio already submitted to the physical output device may finish within its existing buffer. Physical interruption/restart timing, Arabic lip-sync quality, representative browser/WebGL facial appearance and owner-device acceptance remain separate checks.


## P134 — interruptible speaker output (candidate)
- Branch: `qa/p134-interruptible-output-flush-v2`, based on the latest P133 branch head.
- Adds a thread-safe controller around the existing `RawOutputStream`. Explicit interruption advances the output generation and calls PortAudio `abort()` to discard pending device-buffered audio where supported.
- Old-generation writes are rejected; the playback worker restarts the stream on demand for the next generation. Normal turn completion does not abort, preserving natural audio drain.
- Adds fake-stream regressions for in-flight abort, stale-generation rejection, restart, detach and monotonic generation handling. Dedicated workflow repeats P134/P133/P127 suites three times on Ubuntu and Windows.
- Automated fake-stream tests do not prove hardware/driver behavior. Physical speaker, Bluetooth/USB endpoint and owner-PC rapid interruption/restart acceptance remain pending.


## P135 — output stream identity guard (candidate)
- Stacked on P134 PR #136 branch `qa/p134-interruptible-output-flush-v2`.
- Adds a monotonically increasing stream epoch so an in-flight write from a detached/replaced output stream cannot report success merely because its playback generation still matches.
- Preserves genuine active-stream exceptions and treats stale stream/generation completions as cancellation.
- Adds concurrency regressions for same-generation stream replacement and verifies the replacement receives current output.
- Dedicated workflow repeats P135/P134/P133/P127 audio lifecycle suites three times on Ubuntu and Windows.
- Hardware endpoint behavior remains outside fake-stream CI; owner-device acceptance is still required.


## P136 — audio device handover (candidate)
- Stacked on P135 PR #138 branch `qa/p135-output-stream-identity-guard`.
- Serializes output endpoint replacement and releases the previous stream before opening a new one, supporting exclusive audio endpoints during session reconnect.
- Prevents old playback coroutines from writing into a replacement stream by requiring their expected stream identity.
- Rejects stale opens, including an interrupt that occurs while the OS audio host is opening the device.
- Uses ownership-aware detach/teardown to prevent an old session from closing the new session's endpoint.
- Focused P136/P135/P134/P133/P127 regressions run three times on Ubuntu and Windows.
- No automatic OS hot-plug watcher is added; physical endpoint acceptance remains manual.

- Final teardown is serialized under the lifecycle lock through abort/stop/close, preventing a racing reconnect from opening before the old endpoint releases the host API; stale finalizers cannot clear the replacement session's HUD.


## P137 — audio hot-plug recovery (candidate)
- Stacked on P136 PR #139 branch `qa/p136-audio-device-handover`.
- Adds a cheap, immutable audio endpoint topology snapshot and debounce detector. The snapshot includes input/output endpoints and operating-system default-device IDs without opening streams.
- A session-scoped worker-thread poller checks every three seconds and reconnects only after two consecutive matching topology changes; reconnect preserves conversation context and uses P136's serialized endpoint handover.
- Regressions cover endpoint/default IDs, missing defaults, no stream probes, transient changes, stable arrival/removal, and session wiring.
- P137/P136/P135/P134/P133/P127 suites repeat three times on Ubuntu and Windows.
- Polling can miss very brief changes and does not replace physical device acceptance.


## P138 — audio health and routing dashboard (candidate)
- Adds non-invasive configured-route inspection for microphone and speaker endpoints, host API, saved choice, OS-default target and fallback state. It does not open or probe streams.
- AUDIO DEVICES now has a live route panel with four-second refresh while visible, manual refresh, and Qt-safe worker-thread snapshots.
- Keeps the existing TEST buttons as the actual signal checks; topology presence alone does not prove working audio.
- Adds regression coverage for selected, default, fallback and unavailable routes, invalid directions, no stream probing, and UI-thread safety wiring.
- P138/P137/P136/P135/P134/P133/P127 regressions run three times on Ubuntu and Windows.
- Physical endpoint acceptance remains manual. Merge order: P133 → P134 → P135 → P136 → P137 → P138.


## P139 — audio runtime health telemetry (candidate)
- Adds a thread-safe monitor for mic callback/frame counts, input overflow/underflow flags, speaker writes/bytes, output exceptions, fallbacks and reconnects.
- Tracks last input/output activity age with monotonic time. No audio payload or transcript is stored.
- Exposes snapshots to the AUDIO DEVICES overlay through the UI wrapper and MainWindow; the existing worker refresh path fetches them away from Qt's GUI thread.
- Tests include concurrent counter updates, empty snapshots, error/fallback/reconnect tracking and end-to-end instrumentation wiring.
- P139/P138/P137/P136/P135/P134/P133/P127 regressions repeat three times on Ubuntu and Windows.
- Metrics are diagnostic only; physical signal checks remain manual. Merge order: P133 → P134 → P135 → P136 → P137 → P138 → P139.


## P140 — microphone stream liveness watchdog (candidate, 21 December 2026)
- Branch: `qa/p140-audio-stream-liveness-watchdog`, stacked on P139 PR #142.
- Adds a thread-safe callback heartbeat watchdog. It starts an eight-second grace window when the input stream opens and requires two stale observations two seconds apart before reconnecting.
- Heartbeats are recorded before mute, wake-word, input-lock, speaking and push-to-talk gates; silence and user inactivity cannot trigger a false stall.
- A confirmed callback stall requests a context-preserving reconnect. Callback recovery resets the stale debounce and re-arms detection.
- P140/P139/P138/P137/P136/P135/P134/P133/P127 regressions repeat three times on Ubuntu and Windows.
- This detects callback delivery failure, not microphone audibility. Physical USB/Bluetooth/built-in device acceptance remains manual.
- Merge order: P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140.


## P141 — session-owned microphone watchdog lifecycle (candidate, 21 December 2026)
- Branch: `qa/p141-audio-watchdog-session-lifecycle`, stacked on P140 PR #143.
- Removes the detached watchdog task and performs liveness polling inside `_listen_audio`, a child of the session TaskGroup.
- Deactivates heartbeat state in `finally` before stream teardown; late callbacks are ignored. Unexpectedly inactive streams now request a context-preserving reconnect.
- Preserves P140's callback-only detection, eight-second grace period and two-observation debounce.
- Adds five lifecycle regressions and a three-repeat Ubuntu/Windows workflow covering P141/P140/P139/P138/P137/P136/P135/P134/P133/P127.
- Physical built-in/USB/Bluetooth microphone acceptance remains manual.
- Merge order: P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140 → P141.


## P142 — reconnect request coalescing and precedence (candidate, 21 December 2026)
- Branch: `qa/p142-reconnect-request-coalescing`, stacked on P141 PR #144.
- Adds lock-protected reconnect request batching. Fresh-session requests (`keep_context=False`) dominate ordinary resumable requests independent of arrival order.
- Merges unique causes with a bounded reason summary, consumes each batch atomically, and preserves pending requests across TaskGroup teardown/session startup.
- Adds nine arbitration/integration tests and three-repeat Ubuntu/Windows regressions covering P142/P141/P140/P139/P138/P137/P136/P135/P134/P133/P127.
- Merge order: P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140 → P141 → P142.


## P143 — reconnect event handoff audit (candidate, 21 December 2026)
- Branch: qa/p143-reconnect-event-handoff, stacked on P142 PR #145.
- Adds deterministic asyncio regressions for simultaneous reconnect causes, duplicate scheduled Event.set callbacks, a request arriving during old-session unwind, worker-thread delivery, distinct next-session batches and fresh-session precedence.
- Audits production source ordering: request metadata is stored before call_soon_threadsafe; the watcher consumes then clears without yielding; an empty wake is ignored; session startup preserves a pending batch.
- No production behavior was changed because the audited ordering is internally consistent. The event harness mirrors the production sequence and source-contract checks tie the assertions to app/main.py; it is not a full live-session integration test.
- Exact-head workflow [50798797230](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50798797230) passed on Ubuntu and Windows for head `9a556009e9bfcef6170d7b6fdfc7cbdf2db0dd71`. Each platform ran thirteen focused suites three times (300 test executions per platform), plus compileall.
- Physical audio, Qt event-loop and provider reconnect acceptance remain manual.
- Preserve merge order P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140 → P141 → P142 → P143.


## P144 — reconnect retry backoff and failure containment (candidate, 21 December 2026)
- Branch: `qa/p144-reconnect-backoff-containment`, stacked on P143 PR #146.
- Fixes stale retry-delay state: only a session that remains connected for at least 30 seconds resets the consecutive network-failure streak; short connect/drop flaps retain the accumulated delay.
- Adds `app/core/reconnect_backoff.py` with explicit 3-second base, ×2 progression and 60-second cap; removes the ad-hoc `_conn_backoff` field.
- Preserves deliberate immediate reconnects, 15-second all-models-quota wait, model-switch behavior and invalid-key reconfiguration delay.
- Adds ten policy tests and two production source-contract tests; CI repeats P144 and P143–P133/P127 lifecycle suites three times on Ubuntu and Windows.
- Exact-head workflow [50800394344](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50800394344) passed on Ubuntu and Windows; each platform compiled `app` and `tests` and ran all thirteen focused reconnect/audio lifecycle suites three times.
- Real DNS/provider outage, API quota and physical audio acceptance remain manual.
- Preserve dependency order P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140 → P141 → P142 → P143 → P144.


## P145 — supervisor cancellation boundary (candidate, 21 December 2026)
- Branch: `qa/p145-supervisor-cancellation-boundary`, stacked on P144 PR #147.
- Root finding: the outer `except BaseException` can also catch `asyncio.CancelledError` and cancellation nested in `BaseExceptionGroup`; treating it as a provider failure risks scheduling a reconnect during shutdown.
- Add `core.supervisor_errors.contains_cancellation` to recursively detect direct and grouped cancellation.
- Re-raise cancellation before voluntary reconnect, quota, network, logging or retry handling; remove the obsolete `CancelledError` text token from network classification.
- Preserve normal timeout/socket backoff and explicit `KeyboardInterrupt`/`SystemExit` propagation.
- Add six focused classification/source-contract tests and a dedicated Ubuntu/Windows workflow repeating P145 and P144–P133/P127 lifecycle suites three times.
- CI and source-contract tests do not replace a real GUI-close-during-session and physical-device shutdown check.
- Preserve dependency order P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140 → P141 → P142 → P143 → P144 → P145.


## P146 — transient failure classification (candidate, 21 December 2026)
- Branch: `qa/p146-transient-failure-classification`, stacked on P145 PR #148.
- Replace generic network-message matching (including broad `OSError`) with conservative typed/status/errno classification.
- Only known timeouts, connection failures, temporary DNS, recognized transient HTTP/provider statuses and explicit transient provider messages enter the existing bounded P144 backoff.
- Nested exception groups are retryable only when every leaf is transient; mixed groups fail closed.
- Preserve P145 cancellation guard and existing Gemini quota/model fallback, API-key prompt and Live-config compatibility branches.
- Unknown/local/actionable failures now log an explicit stop message, set the UI to SLEEPING and re-raise after session cleanup instead of silently retrying forever.
- Add nine focused tests and a dedicated Ubuntu/Windows workflow repeating P146 and P145–P133/P127 lifecycle regressions three times.
- CI does not replace real provider outage, invalid credential, GUI and physical audio acceptance.


## P147 — stopped supervisor reporting (candidate, 21 December 2026)
- Branch: `qa/p147-supervisor-failure-reporting`, stacked on P146 PR #149.
- Catch non-transient supervisor failures at the worker-thread boundary after `asyncio.run` exits; preserve the complete traceback in the terminal.
- Add a thread-safe HUD notice: SLEEPING state, explicit error log and content panel with close/reopen recovery steps.
- HUD displays exception type only; raw provider exception text is not copied into the visible notice.
- Keep a fallback state/log path if the richer UI reporting call fails; KeyboardInterrupt remains a separate shutdown path.
- Add four focused source-contract tests and a dedicated Ubuntu/Windows workflow repeating P147 and P146–P133/P127 regressions three times.
- Owner-device visual acceptance is required. An in-app restart button is not included or claimed.


## P148 — safe in-app runtime restart (candidate, 21 December 2026)
- Branch: `qa/p148-safe-runtime-restart`, stacked on P147 PR #150.
- Add a hidden-by-default RESTART BATMAN action to the stopped-runtime content panel; reveal it only after the runtime failure signal reaches the Qt thread.
- Guard restart requests until `asyncio.run(jarvis.run())` has fully unwound; disable duplicate clicks.
- On request, quit the Qt loop, call the existing `jarvis.finish()` cleanup, then launch a replacement source/frozen process with the same arguments. The old process uses the existing controlled exit path after successful process creation.
- If process creation fails, keep the current UI, show a safe notice, re-enable the button and permit another attempt.
- Add seven focused tests and a dedicated Ubuntu/Windows workflow repeating P148, P147–P133 and P127 regressions three times.
- CI verifies code wiring/order only. Real GUI, process handoff, audio-device and dashboard-port acceptance remains required on the owner device.


## P149 — runtime resource quiescence before restart (candidate, 21 December 2026)
- Branch: `qa/p149-runtime-resource-quiescence`, stacked on P148 PR #151.
- Make TaskEngine.shutdown join both its scheduler and workers against one shared deadline, returning True only when every owned thread has stopped.
- Make JarvisLive.finish serialized and retryable when background workers remain active; explicitly retire any still-owned playback stream and clear audio-liveness state after the asyncio runtime unwinds.
- Gate P148 replacement-process creation on successful background-task quiescence. If workers remain alive, retain the UI and allow a later retry rather than starting another assistant process.
- Add eight tests for audio retirement, scheduler/worker join behavior, empty-engine shutdown, owned-worker self-shutdown and production restart gating.
- Add Ubuntu/Windows workflow with three repetitions of P149, P148, P147–P133 and P127 regression suites. Physical audio, microphone, dashboard-port and plugin-worker acceptance remains required on the owner device.


## P150 — graceful voice-triggered shutdown (candidate, 21 December 2026)
- Branch: `qa/p150-graceful-voice-shutdown`, stacked on P149 PR #152.
- Replace the voice shutdown command's in-coroutine `_exit_process(0)` with a session-scoped event watched by a TaskGroup-owned shutdown task.
- Normalize the shutdown signal when TaskGroup wraps it in an ExceptionGroup; propagate it as control flow rather than classifying it as a provider failure.
- Wait for `asyncio.run` and the session context managers to unwind before quitting the Qt event loop; then reuse `JarvisLive.finish()` for audio, routine and task cleanup.
- Avoid scheduling a duplicate session summary after the voice shutdown path has already awaited it.
- Add nine source-contract tests and a dedicated Ubuntu/Windows workflow repeating P150, P149, P148, P147–P133 and P127 regressions three times.
- CI is not physical-device acceptance. Voice shutdown during active speech/background work, microphone/speaker release and no-orphan-process behavior still require owner-device testing.


## P151 — testable graceful shutdown coordinator (candidate, 21 December 2026)
- Branch: `qa/p151-testable-shutdown-coordinator`, stacked on P150 PR #153.
- Extract one-shot request state, event binding/signalling, TaskGroup watcher behavior and nested exception-group recognition into `app/core/runtime_shutdown.py`.
- Route the live runtime through the coordinator without changing the goodbye, summary, cleanup or process-exit sequence.
- Add seven executable tests against the real coordinator, replacing source-only confidence for the core coordination behavior.
- Add Ubuntu/Windows CI with three repetitions of P151, P150, P149, P148, P147–P133 and P127 suites.
- Physical audio-device and owner-machine process cleanup still require device acceptance.


## P152 — post-asyncio runtime unwind boundary (candidate, 21 December 2026)
- Branch: `qa/p152-runtime-unwind-boundary`, stacked on P151 PR #154.
- Add `run_runtime(coroutine_factory, on_shutdown)` so the Qt quit callback cannot run until `asyncio.run` has completed TaskGroup cancellation and async context cleanup.
- Route the production runner through the helper while preserving ordinary runtime failure reporting.
- Tighten exception-group recognition: a group containing a shutdown signal plus a real sibling failure must propagate as a failure, not be silently treated as a clean shutdown.
- Add five executable integration tests, including a real TaskGroup worker cancellation + async resource finalizer ordering test.
- Add Ubuntu/Windows CI with three repetitions of P152, P151, P150, P149, P148, P147–P133 and P127 regressions.
- Physical hardware and owner-device process-tree acceptance remains outstanding.

## P153 — graceful desktop window close (candidate, 21 December 2026)
- Branch: `qa/p153-graceful-window-close`, stacked on the fully green P152 candidate head.
- Intercept the Qt close event while the runtime is active; request shutdown instead of allowing the last window to terminate the process.
- Bridge the close request through JarvisUI and schedule it onto the asyncio loop with `call_soon_threadsafe`; do not touch asyncio.Event from Qt.
- Reuse the same one-shot goodbye, summary and unwind sequence for voice shutdown and the window close.
- Make no-engine and reconnect-backoff waits interruptible so an idle runtime can close without waiting for the entire delay.
- Allow close during initial setup to cancel the API-key wait without creating a runtime.
- Add executable coordinator/TaskGroup ordering tests and source-wiring regressions; require Ubuntu/Windows three-repeat CI.
- Add a retryable ordinary-close gate: a false/raising `JarvisLive.finish()` cannot reach `_exit_process`; keep the window alive with RETRY SHUTDOWN until routine/task workers are quiescent.
- Report root `asyncio.CancelledError` through the stopped-runtime HUD after `asyncio.run` cleanup rather than leaving a dead runtime behind an apparently live window.
- Owner-device acceptance remains required for Windows close-button behavior, active speech/tasks, provider reconnect, physical audio release, dashboard/phone cleanup and no-orphan-process behavior.


## P154 — thread-safe Qt application quit (merged into main)
Added a queued QObject signal bridge from runtime threads to QApplication.quit and routed production main.py quit paths through JarvisUI.request_app_quit(). The patch is specifically driven by the A03 Windows portable smoke failure after the real setup window opened but the process did not exit after WM_CLOSE. No smoke checks were relaxed. Added source-contract tests and a three-repeat Ubuntu/Windows P153 regression workflow. Exact-head CI and three clean portable launches are required before acceptance. See handoff/P154.md.
 

## P155 — shutdown regression contract alignment (merged into main)
Updated P148/P150/P152 source-contract tests for P154's queued GUI-thread quit API. Added a three-repeat Ubuntu/Windows combined shutdown regression workflow. No runtime safety assertion was relaxed. See handoff/P155.md.

### Merge reconciliation — 21 December 2026
- P154 and P155 are merged into `main` by PR #162, merge commit `4b3991a08797c1da80f06846e2ab23c08f6b1e28`.
- P154/P155 exact-head Ubuntu and Windows regression workflows passed; the A03 portable clean-launch acceptance passed three fresh extraction/launch cycles.
- The earlier candidate labels above are superseded by this merged status. Physical-device audio, Android and VRM visual acceptance remain open.


## P156 — Arabic-script transcript viseme support (candidate)
- Branch: `qa/p156-arabic-viseme-support`, based on current main.
- Add conservative Arabic-script letter-to-articulation hints in `app/core/viseme.py`; PCM remains the timing/intensity authority.
- Add focused tests for Arabic words, diacritics, punctuation, Latin digraph compatibility and unsupported-script fallback.
- CI and visual/audio acceptance are pending. See `handoff/P156.md`.


## P169 — merged verification (22 December 2026)
- PR #180 merged into `main` as `993acc42cf1cdde5ddc1df7a09c373f406b34f97` from `qa/p169-audio-reconnect-feedback`.
- Exact-head pull-request workflows: 52/52 completed successfully; 0 failures; 0 pending.
- The 3 previously pending broad checks (A03 Windows x64 portable Alpha, A02 Windows source Alpha, and P106 queued-approval regressions) all completed successfully.
- Dedicated P169 audio reconnect feedback workflow passed on Ubuntu and Windows.
- P169 makes audio-device/provider reconnect feedback truthful and contains callback failures; it does not prove physical microphone/speaker recovery.
- Remaining acceptance is on the owner's Windows device and physical audio hardware. CI is not a substitute for that check.
- Autonomous Self-Development Engine remains deferred until the user-facing interface is completed and accepted.


## P208.4 — crash-safe profile deletion and transcript clearing (candidate, 22 December 2026)
- Branch: `qa/p208-4-transactional-profile-delete-v2`, stacked on the latest P208.3 / PR #234 head.
- Profile-store deletion now commits a per-profile tombstone before removing the primary and backup snapshots. If either unlink fails or the process stops midway, restore checks the tombstone first and cannot resurrect an old transcript from a surviving copy.
- A future explicit save reactivates the profile only after removing stale primary/backup files; the tombstone is removed before the new snapshot is committed, so interrupted reactivation remains fail-closed rather than reviving deleted data.
- Added regressions for interrupted backup removal, tombstone precedence, and clean reactivation with fresh data.
- Dedicated Ubuntu/Windows workflow compiles the application and repeats the P200–P208.4 persistence/conversation suites three times. The P208.3 recovery test module now contains 29 focused test cases, including P208.4 deletion/clear failure and restart scenarios, including deletion superseding an interrupted clear with or without surviving snapshots, clear-marker cleanup failure after both snapshots commit, deletion-marker precedence when clear-marker cleanup fails, unreadable privacy-marker metadata failing closed, dangling privacy-marker symlinks, deleted-profile tombstone isolation, and stale-marker recovery.
- Exact-head CI and owner-device Windows acceptance are pending. Merge order: P208 → P208.1 → P208.2 → P208.3 → P208.4.

- Privacy-clear hardening: a separate `.json.clearing` marker now hides both snapshots while an explicit history clear commits the empty backup and primary. If the process stops between writes, a fresh store returns an empty history instead of exposing an older transcript. The marker is removed only after both snapshots are committed; failed pre-commit writes attempt rollback and retain the marker if rollback cannot be verified.
- Added restart/interruption coverage for a clear operation stopped after the backup update, plus assertions that successful clear updates both copies before removing the marker.

- Recovery follow-up: the first explicit save after an interrupted clear completes a fresh dual-snapshot commit and removes the clear marker without restoring the old transcript; a dedicated regression covers this path.

- Additional boundary coverage: a failed clear-marker commit leaves both prior snapshots untouched, and a marker for one assistant profile cannot hide another profile's sessions.


## P208.6 — verified selected storage-item transfer (22 December 2026)
- Branch: `qa/p208-6-selected-item-transfer`, stacked on P208.5 / PR #237. Keep the dependency order; do not merge this branch ahead of P208.5 and its persistence parents.
- Added `StorageItemTransferService` for an explicitly selected regular file from configured managed roots. The caller must provide the exact source and destination; the service never chooses or deletes items automatically.
- Copy/move validates absolute paths, rejects symlinked path components and non-regular sources, checks destination free space, optionally reserves destination quota, stages in the destination directory, verifies size and SHA-256, and publishes without overwriting an existing destination.
- Move removes the original only after verified publication. If source removal fails, both copies remain and the result reports that the source was retained. Failures before publication preserve the original and clean staging files.
- Added 13 focused regression methods for copy, move, overwrite refusal, traversal, managed-root boundaries, symlinks, quota exhaustion, source mutation and failed publication. A dedicated Ubuntu/Windows workflow compiles the app and repeats this suite three times.
- Scope boundary: this patch adds the tested transfer engine only. The Manage Storage UI does not yet expose item-level copy/move/export actions; that integration remains a required follow-up. No exact-head CI result is claimed until GitHub Actions completes.


## P208.7 — Manage Storage archive inventory and selected-file export (22 December 2026)
- Branch: `qa/p208-7-storage-review-export-ui`, stacked on P208.6 / PR #238. Merge order remains P208.5 → P208.6 → P208.7 after each exact-head validation succeeds.
- Manage Storage now lists each readable archived conversation as an individually selectable item, including its title, assistant identity and measured file size.
- Added an explicit export action for selected archived conversation files and recovery backup files. The user chooses the destination folder; export uses the P208.6 verified copy service and never moves or deletes the managed original. Existing destination files are not overwritten.
- Active conversation rows are not treated as files and cannot be passed to the export action. Archive selections are excluded from delete controls in this dialog to avoid accidentally treating archive records as live sessions or recovery backups.
- Usage summaries now include measured folder-level breakdowns for each configured storage root.
- Added six focused UI regression checks and a dedicated Ubuntu/Windows compile + repeated test workflow.
- Scope boundary: this UI exports archive and recovery files only. Moving live conversation snapshots or configured backup roots requires a transactional root migration, not moving an individual file and leaving the application pointing at a missing path. Exact-head CI and owner-device GUI/external-drive acceptance remain pending.


## P208.8 — collision-safe storage export identities (22 December 2026)
- Branch: `qa/p208-8-export-collision-safety`, stacked on P208.7 / PR #239. Dependency chain remains P208.5 → P208.6 → P208.7 → P208.8; do not merge out of order.
- Exported filenames are now namespaced by item kind and assistant profile. Archived conversations also include their stable session ID, preventing same-title or same-basename archive items from colliding at the destination.
- Filenames are bounded to a conservative 240-character limit while preserving the source extension. Invalid or ambiguous export identities are rejected.
- Export now displays the SHA-256 digest returned by the verified transfer service for every successfully copied item. The operation remains copy-only; originals are retained and pre-existing destination files are never overwritten.
- The UI rejects duplicate normalized destination names within one selection before attempting a second copy. Per-item failures remain visible in the result summary; successful copies are not rolled back because another selected item failed.
- Added six focused source-level regression checks and a repeated Ubuntu/Windows workflow covering P208.6, P208.7 and P208.8.
- Scope boundary: no live conversation/session file is moved by this patch. Exact-head CI and manual GUI/external-drive acceptance remain pending; no local test run is claimed.

### P208.8 validation refinement
- Extracted export filename generation into `app/core/storage_export.py` so it can be tested independently of the PyQt desktop layer.
- Replaced source-text-only checks with functional unit tests for same-basename archive collisions, profile/type namespacing, extension preservation, bounded names, identity sanitization and invalid inputs. Added a UI integration contract check for use of the core helper and copy-only SHA-256 reporting.
- Updated the P208.8 workflow path filters to include the extracted core helper. These tests have been authored but have not yet run in GitHub Actions or locally.


## P208.9 — explicit archive deletion in Manage Storage (22 December 2026)
- Branch: `qa/p208-9-archive-delete-management`, stacked on P208.8 / PR #240. Keep dependency order P208.5 → P208.6 → P208.7 → P208.8 → P208.9.
- Added a dedicated `DELETE SELECTED ARCHIVED COPIES` action. It is enabled only when every selected row is an archived conversation; it cannot be combined with active sessions or recovery backups.
- Deletion requires a second explicit confirmation. The confirmation warns that the archive copy is permanent and advises exporting first. The live conversation and recovery backup are not deleted by this archive-only action.
- Before deletion, the UI validates the selected archive path against the configured archive root plus the exact profile/session identity, applies the configured archive quota accounting, and delegates to `ConversationArchiveStore.delete(..., confirmed=True)`, which rejects symlinked archive entries and enforces the confirmation contract.
- The review result reports archived-copy deletions separately from active conversation and recovery-backup deletions. Added eight UI safety checks and a repeated Ubuntu/Windows workflow that also runs the existing functional archive-store deletion tests and prior transfer/export regressions.
- Exact-head CI and manual GUI acceptance remain pending; no local test run is claimed.


## Next required work — P208.10 custom assistant lifecycle removal (planned, not implemented)
Source audit found that `core/profile_editor.py` exposes create/edit only; the profile registry has no custom-profile removal operation. Do not add a simple registry pop or delete the profile's files in isolation.
- Allow removal of user-created profiles only; all built-in identities remain protected.
- Refuse removal while that profile has active responses, open windows, or running delegated tasks.
- Inventory profile-owned live conversations, archived copies, primary/recovery snapshots, task history, Persona references, avatar model/metadata and HUD selection before any destructive action.
- Require an explicit user-selected disposition for each data category: archive/export/retain where supported. Never silently discard conversation or task history.
- Verify an export/archive copy before removing the corresponding source snapshot; use a durable removal journal/tombstone so interrupted operations cannot resurrect a deleted profile or orphan hidden data.
- Unlink saved Persona references while preserving copied instructions; do not delete a shared Persona. Remove only the selected profile's avatar/HUD data after a verified disposition.
- Commit registry removal last, with rollback/recovery behavior and tests for failures at every stage. This work is not part of P208.9 and must not be claimed complete.


## P208.10 — guarded custom assistant profile lifecycle service (22 December 2026)
- Branch: `qa/p208-10-custom-profile-lifecycle`, stacked on P208.9 / PR #241. Dependency order remains P208.5 → P208.6 → P208.7 → P208.8 → P208.9 → P208.10.
- Added `app/core/profile_lifecycle.py` with a measurable per-profile inventory and a guarded removal service. Built-in assistant IDs are explicitly protected; the active assistant cannot be removed; confirmation, a runtime/window/worker quiescence guard, a delegated-task/history disposition guard, and a recovery-backup disposition guard are mandatory.
- Before any live deletion, the service reads and validates the primary snapshot and recovery snapshots without following symlinks. It archives and re-opens every distinct conversation it can verify, including conversations present only in a recovery snapshot. Conflicting live-registry/primary versions fail closed; backup-version conflicts must be handled by the explicit backup disposition guard.
- Recovery backup files are not silently treated as disposable. If present, the caller must confirm they were exported/retained elsewhere or explicitly approved for deletion before the service can proceed.
- After archive verification, live sessions are removed behind the existing durable session-store tombstone. The profile-owned avatar directory is staged into a uniquely named quarantine, HUD selection is disabled, and the profile registry entry is committed last. On pre-commit failure, archived sessions are restored and the avatar/HUD state is rolled back; incomplete rollback retains a recovery journal.
- Shared Persona library entries are never deleted. The removed profile's Persona reference disappears with the profile record; the shared Persona itself remains untouched. Avatar quarantine cleanup has a path-confined recovery method for post-commit cleanup interruptions.
- Added functional lifecycle tests for built-in protection, active-profile guard, runtime/task/backup guards, inventory measurements, verified archiving, backup-only conversations, rollback, Persona preservation and quarantine recovery. Ubuntu/Windows CI repeats lifecycle plus P208.6–P208.9 storage regressions three times.
- Scope boundary: this patch provides the core service and tests; it does not yet connect a Delete Assistant control to the desktop UI or supply the runtime/task guard callbacks. That is a separate integration patch. Exact-head CI and manual Windows GUI acceptance remain pending; no local test run is claimed.
- Next: P208.11 wires a profile inventory/review screen and explicit user choices for recovery-backup export/retention/deletion, then connects the runtime-window and delegated-task guards. Do not expose destructive UI until these callbacks are backed by real runtime/task state.


## P208.11 — custom assistant removal review and desktop integration (22 December 2026)
- Branch: `qa/p208-11-profile-removal-ui`, stacked on P208.10 / PR #242. Dependency order remains P208.5 → P208.6 → P208.7 → P208.8 → P208.9 → P208.10 → P208.11.
- Added a guarded remove control beside the assistant selector. It is disabled for built-in profiles and for the saved/current runtime assistant. Users must switch away and restart before removing that profile. Conversations must be opened once so the configured stores and session registry are available.
- The review prompt reports live/archived conversation counts, primary/recovery snapshot sizes, avatar size, task/share counts and active task/share counts. Removal remains explicit and defaults to No.
- Runtime guard rejects open conversation windows, the selected/runtime profile, an active avatar HUD binding, and in-memory active task tickets. TaskHistoryStore now inventories metadata where the profile is either sender or recipient, including result shares; active tasks/shares block removal. Terminal task metadata is exported to a new user-selected JSON file, parsed and SHA-256 verified; original SQLite records are retained.
- Recovery backups are copied to a user-selected folder outside managed conversation/backup roots using the verified transfer service. Every copy returns a SHA-256 receipt; the originals remain until the profile-removal transaction commits.
- After commit, the app unregisters the removed assistant from AgentHub, clears its volatile delegation context, closes stale task/conversation hubs, refreshes the live session registry's allowed profile catalog, and removes the selector entry. Shared Persona records remain untouched.
- Added task/share inventory/export tests, desktop guard-wiring tests and runtime registry/dispatcher cleanup tests. Ubuntu/Windows CI repeats P208.6–P208.11 regression suites three times.
- Scope boundary: exact-head CI and actual Windows desktop/manual external-drive acceptance are still pending. No local test run is claimed. Do not treat the UI as accepted until those checks finish.
- Next: verify exact-head workflows and then continue the broader task-history retention/export integration and the remaining P208 storage root migration work.

### P208.11 review refinement
- The removal review now includes measured archived-conversation bytes as well as primary/recovery snapshot and avatar sizes.
- Removing an inactive custom profile is signal-blocked while the selector item is removed; the saved active assistant is then reselected. This prevents the combo-box index change from silently switching BATMAN's configured assistant.
- Latest UI head includes the selector-state guard and archive-size inventory. Its exact-head Ubuntu/Windows workflow must be rechecked after this commit.


## P208.12 — storage migration runtime rebind and failure visibility (22 December 2026)
- Branch: `qa/p208-12-storage-migration-runtime`, stacked on P208.11 / PR #243. Dependency order: P208.5 → P208.6 → P208.7 → P208.8 → P208.9 → P208.10 → P208.11 → P208.12.
- Audited the existing `StorageMigrationService`: it already stages the full copy beside the destination, rejects overlapping/symlink paths, checks free space and quotas, verifies every regular file by size/SHA-256/source stability, atomically publishes the new root, switches settings only after verification, and retains the old source.
- Hardened the settings-activation failure message to identify the verified destination path. If the copy was published but settings persistence fails, the old root remains active and retained; the verified destination is explicitly identified for review rather than hidden behind a generic error.
- The desktop now clears both the session registry and its cached `AssistantSessionStore` after conversation/backup root changes. Reopening Conversations constructs fresh adapters against the committed roots, preventing the main window from holding an old session-store object.
- Migration success feedback now reports verified file count, copied bytes, new path and retained old path. Archive-only root migration receives its own confirmation instead of silently returning to the settings screen.
- Added migration regressions for successful copy/switch/source retention, existing/overlapping destination rejection, symlink rejection, source mutation during copy, settings activation failure, archive/backup root migrations and runtime adapter rebind/feedback. Ubuntu/Windows CI repeats migration plus P208.6–P208.11 regressions three times.
- Exact-head CI and manual external-drive/Windows acceptance remain pending; no local test run is claimed.
- Follow-up: add recovery tooling for a verified destination left behind after settings activation failure, then test the full migration flow with live app restart/reopen and quota usage reconciliation.


## P208.13 — interrupted storage migration recovery journal (22 December 2026)
- Branch: `qa/p208-13-migration-recovery-journal`, stacked on P208.12 / PR #244.
- If the destination copy has been fully verified and published but the settings store refuses activation, BATMAN now writes a durable recovery record beside the settings file. The record contains a random recovery ID, storage category, original and destination roots, and a per-file inventory (relative path, size, mtime and SHA-256).
- Added a read-only pending-recovery inventory and an explicit resolution API. The user may activate the verified copy or discard only that copy; the original configured root is retained in both cases.
- Recovery revalidates both roots, rejects symlink traversal, checks that the configured source is still the recorded source, compares the destination's complete file inventory and SHA-256 values, and enforces the current quota before activation. Modified or ambiguous copies are left untouched for manual review.
- Added a desktop review action in Storage Settings. It lists pending copies and asks the user to choose activation, discard, or cancel. Discard requires a separate destructive confirmation whose default is No.
- Added regression coverage for journal creation, listing, activation, discard, tampering, changed configured roots, invalid actions/IDs, and UI confirmation. Added Ubuntu/Windows CI with three repeated runs of P208.6–P208.13 regression suites.
- No local test run or successful exact-head CI is claimed. Manual external-drive and GUI acceptance remain deferred.
- Safety boundary: if the recovery journal itself cannot be written, the migration error explicitly warns the user to preserve both folders. The tool does not attempt speculative cleanup.
- Next: consolidate repeated test coverage and add a settings-level recovery audit/report so a user can export the recovery record before resolving it.


### P208.13 hardening addendum
- Recovery journal directories/files are created with restrictive POSIX permissions where supported (directory 0700, record 0600); journal identity and every inventory entry now require an exact schema and valid SHA-256 format.
- Recovery resolution refuses destinations overlapping another configured storage category or the application settings location.
- The destructive confirmation names the exact destination path before the user approves discard.


## P208.14 — complete source inventory consistency before migration publish (22 December 2026)
- Branch: `qa/p208-14-source-inventory-consistency`, stacked on P208.13 / PR #245.
- Fixed a race in verified storage migration: a new source file created after the initial inventory could previously be omitted even though all files in the original inventory passed SHA-256 checks.
- The migration now records each verified source digest, rescans the entire source tree after copying and before publishing, and compares the complete relative-path/size/mtime inventory. It rehashes the final source files against the digests verified during copy.
- New files, removed files, renamed paths, late symlink directories/files, and changed file contents abort before destination publication; the staging folder is cleaned and settings remain on the original root.
- Added tests for a late-arriving file, a file removed during copy, and a stable inventory that still migrates successfully. Ubuntu/Windows CI repeats P208.6–P208.14 regressions three times.
- Exact-head CI and manual external-drive acceptance remain pending. No local test run is claimed.
- Known boundary: without locking the source filesystem, an external process can still mutate the source after the final scan. The patch narrows the race window and rejects all changes observed before publication; stronger cross-process write coordination remains a future enhancement.

- Includes the P208.13 follow-up guard that rejects nested recovery source/destination paths, with a regression proving a nested destination cannot be used as a deletion target.


## P208.15 — synchronize runtime after migration recovery activation (22 December 2026)
- Branch: `qa/p208-15-recovery-runtime-sync`, stacked on P208.14 / PR #246.
- Fixed a lifecycle gap in the P208.13 recovery UI: activating a verified destination updated the settings file, but the open settings dialog and owning main window could continue holding the old in-memory roots.
- After an explicit recovery activation (or confirmation that the destination is already active), the dialog reloads the authoritative settings document, refreshes all path/quota/warning controls and its current-settings model, then closes with Accepted status. This intentionally routes through the existing main-window settings-accepted path, which rebuilds conversation/backup adapters and invalidates the archive store when its root changed.
- Discard remains inside the dialog and does not alter settings or force a runtime rebind.
- Added a regression check for the activation → settings reload → dialog model refresh → accepted-close ordering.
- Added Ubuntu/Windows CI, compileall, and three repeated runs of the P208.5 quota/migration/archive tests plus P208.6–P208.15 migration/recovery regressions.
- Exact-head CI and manual GUI acceptance are pending. No local test run is claimed.
- Next: validate storage usage across all configured roots after recovery and ensure the review screen refreshes measurements after each explicit operation.

- Follow-up hardening: if the post-activation settings reload fails transiently after the service has confirmed a successful save, the dialog derives the single activated root from the verified recovery record and still closes as Accepted. This guarantees the main window's existing adapter-rebuild path is invoked instead of leaving stale in-memory roots. The user is warned to re-open settings to verify the other persisted preferences.


## P208.16 — single-pass storage quota audit (22 December 2026)
- Branch: `qa/p208-16-single-pass-storage-audit`, stacked on P208.15 / PR #247.
- Added immutable `StorageAudit`, combining measured quota usage, reserved bytes, category totals, sorted item inventory and item count from one filesystem scan.
- Existing `snapshot()`, `inventory()`, and `usage_by_category()` remain compatible and delegate to the unified audit result.
- Updated Manage Storage so each configured root is scanned once per refresh. Usage, remaining quota, reserved bytes, item count and top-level folder breakdown now come from the same measurement instead of two independent scans that could disagree during writes.
- A configured archive/backup root with a legacy null quota now uses the same effective fallback as the runtime stores (conversation quota) instead of being mislabeled as not configured.
- An incomplete/unreadable scan is explicitly shown as unavailable; the UI does not present partial measurements as authoritative.
- Added tests for one-scan accounting, category totals matching measured usage, reservation accounting, fail-closed scans, and the review UI's unified audit usage. Ubuntu/Windows CI repeats quota/migration/archive/export/recovery suites three times.
- Exact-head CI and manual GUI acceptance remain pending. No local test run is claimed.
- Next: add a refreshable all-roots audit summary after explicit export/delete/restore actions and reconcile measured bytes against each migration manifest without counting retained old roots as active Library usage.

- The P208.15 recovery activation fallback and its regression coverage are included in this stacked branch as well: if settings save succeeded but a follow-up read fails, the dialog still submits the verified new root to the main-window adapter rebuild path.


## P208.17 — refreshable all-root storage audit (22 December 2026)
- Branch: `qa/p208-17-refreshable-storage-audit`, stacked on P208.16 / PR #248.
- Added an explicit REFRESH STORAGE AUDIT action to Manage Storage. It re-enumerates the selectable inventory and re-runs the single-pass audit for each configured Conversations, Archive and Backups root.
- The UI clarifies that measured totals cover configured active roots only. Retained old source folders from a successful migration are intentionally excluded from active Library quota totals; they remain untouched and can be reviewed separately at their old location.
- Confirmed deletion already refreshes the full inventory and all-root usage after the operation. Export now refreshes both the inventory and measured usage after the user-selected copy operation and preserves a visible operation summary.
- Added source regression checks for refresh control wiring, refresh after export and refresh after confirmed cleanup.
- Added Ubuntu/Windows CI with compileall and three repeated runs of quota, storage review, archive, migration, transfer, and recovery regressions.
- Exact-head CI and manual GUI acceptance remain pending. No local test run is claimed.
- Next: add explicit per-root manifest reconciliation for migration/recovery, showing verified copied bytes separately from active-root usage and retained-source bytes without double counting or deleting either copy.


## P208.18 — migration source/destination manifest reconciliation (22 December 2026)
- Branch: `qa/p208-18-migration-manifest-reconciliation`, stacked on P208.17 / PR #249.
- Pending recovery inventory now measures the retained original source root and separately verifies the copied destination against the persisted recovery manifest (relative paths, file count, size, mtime and SHA-256).
- Recovery records expose separate source-current and destination-verified file/byte totals. The destination manifest totals remain distinct from current source measurements; old retained roots are not counted as active configured Library quota usage.
- The recovery chooser now displays both measurements and an explicit MANIFEST MATCH / REVIEW REQUIRED state.
- If the destination no longer matches its manifest or either root cannot be safely inspected, activation and discard are blocked from this chooser. Both folders and the journal are preserved for manual review; no automatic cleanup is attempted.
- Added tests for separate source/destination measurements, tampered destination fail-closed behavior, and UI blocking when verification fails.
- Added Ubuntu/Windows CI with compileall and three repeated recovery, quota, archive, transfer and migration regression runs.
- Exact-head CI and manual Windows/external-drive acceptance remain pending. No local test run is claimed.
- Next: extend reconciliation to normal completed migrations, retaining a durable acceptance record so the user can compare active-root measurements with the verified copy manifest before manually reviewing the retained old source.


## P208.19 — verified managed-item move from Manage Storage (22 December 2026)
- Branch: `qa/p208-19-managed-storage-item-move`, stacked on P208.18 / PR #251.
- Added a separate MOVE SELECTED ARCHIVES/BACKUPS TO ANOTHER DRIVE action. Eligibility is limited to individually selected archived conversations and recovery/legacy backup files; active conversations remain excluded.
- The destination must be outside every configured active storage root and on a different filesystem/device from each selected source, preventing files from being silently moved into another managed Library category or merely relocated on the same drive.
- The move requires explicit confirmation (default No) and reuses the existing verified transfer service: staged copy, SHA-256 verification, atomic no-overwrite publication, then source removal.
- If source removal fails or the source changes, both copies are retained and reported. Existing export remains copy-only.
- Refreshes selectable inventory and measured usage after the operation; adds UI contract tests and Ubuntu/Windows CI with three repeated transfer, export, archive and quota regression runs.
- Exact-head CI and manual Windows/external-drive acceptance are pending. No local test run is claimed.
- Scope boundary: active conversation roots and configured storage locations continue to use the separate transactional migration workflow.

- P208.19 hardening: post-publication source mutation now returns a retained-source transfer result so the UI reports the verified destination and retained source rather than hiding the partial move under a generic failure. Regression added to `test_p208_6_storage_item_transfer.py`.


## P208.20 — completed migration manifest audit (22 December 2026)
- Adds a durable, immutable SHA-256 file manifest after a normal storage-root migration successfully activates its destination.
- Records category, source/destination, UTC timestamp, relative paths, sizes, mtimes, hashes and total bytes. Manifest creation is post-activation; failure does not roll back a committed migration and is surfaced separately.
- Storage Settings gains a read-only audit comparing retained source and active destination independently and identifying the active configured destination. Neither folder is automatically modified or deleted.
- Strict schema, path, duplicate-entry, digest and byte-total validation; tests cover success, source/destination tampering and post-activation manifest failure.
- Ubuntu/Windows CI compiles and repeats migration/recovery/storage regressions three times. Exact-head CI and owner-device acceptance pending.

- P208.20 hardening: completed-manifest publication now uses atomic no-overwrite hard-link creation (not `os.replace`). A forced manifest-ID collision is covered by a regression proving the original audit record remains byte-for-byte unchanged and temporary files are cleaned up.

- Additional collision hardening: the recovery-journal writer now reports its own recovery-record collision accurately. Regression tests force both completed-manifest and recovery-journal ID collisions and verify that existing records remain byte-for-byte unchanged and pending temporary files are cleaned up.


## P208.21 — completed manifests for interrupted migration recovery
- Recovery activation now writes the same durable SHA-256 completed-migration manifest as the normal migration path, using the persisted recovery inventory as the expected source of truth.
- If settings activation succeeds but manifest publication fails, the recovery journal remains available for a safe retry. The UI explicitly reports that the destination is already active and offers an audit retry rather than a destructive discard action.
- Successful retry removes the recovery journal only after the completed manifest is safely published. The retained original source remains untouched.
- Recovery results now report activation status, manifest ID and manifest error separately; the UI surfaces manifest warnings without falsely reporting that the activation failed.
- Added regressions for successful recovery manifest creation, failed manifest publication followed by retry, and active-root UI safety. Ubuntu/Windows CI compiles and repeats migration/recovery/storage suites three times. Exact-head CI and owner-device acceptance pending.
- Recovery inventory validation also rejects Windows drive/UNC and parent-traversal paths when auditing on POSIX, preventing cross-platform journal tampering from being interpreted as an in-root filename.
- Manifest retries are idempotent: if a manifest was published but journal cleanup failed, the next retry reuses the verified existing manifest instead of creating duplicate audit history. Journal-cleanup errors are surfaced separately from manifest errors.


## P208.22 — recovery source freshness guard
- Recovery activation verifies the still-active original source against the exact recovery journal inventory (relative paths, sizes, mtimes and SHA-256), not merely the copied destination. If the source changed after the interrupted copy, activation is blocked to prevent silently switching to an older snapshot and losing newer conversations or archive data.
- Pending recovery review reports source verification independently from destination verification. When the copy is intact but the source has changed, the UI blocks activation and permits only explicitly confirmed deletion of the duplicate destination while keeping the original configured root active.
- Added regressions for source mutation between interruption and recovery, plus the UI's safe action restriction. Ubuntu/Windows CI repeats recovery, manifest, migration, transfer and quota suites three times. Exact-head CI and manual Windows acceptance pending.


## P208.23 — recovery activation race rollback guard
- Recovery activation re-verifies the original source immediately after the settings switch and before completed-manifest publication. This closes the preflight-to-activation race where a source write could occur after the initial SHA-256 scan but before the destination became active.
- If the post-switch check detects a changed or unreadable source, BATMAN attempts to restore the original storage settings and leaves both folders plus the recovery journal intact. If settings rollback itself fails, a distinct high-severity error reports that the destination remains configured and both folders/journal were preserved for manual review.
- Added regressions for a source mutation injected during settings save and for rollback failure. Ubuntu/Windows exact-head CI and manual Windows acceptance pending.


## P208.24 — no-follow recovery source hashing
- Recovery source hashing opens each verified file with no-follow semantics where supported, then compares pre-open, opened-descriptor and post-read file identity, type, size and modification time.
- A file replaced by a symlink between inventory scan and hashing is rejected; a file replaced during hashing is also rejected. Recovery activation remains blocked and both storage roots plus the recovery journal are retained.
- Added deterministic symlink-swap regressions for replacement both before opening and during descriptor hashing. Ubuntu/Windows exact-head CI and owner-device Windows acceptance are pending; no test success is claimed.


## P208.25 — recovery root directory identity guard
- Recovery activation now captures the original and copied root directory identities without following the final path component, then revalidates their identity and symlink-free path components after inventory scans and after file hashing.
- If either root is renamed/replaced during verification, activation is blocked before settings are switched; the journal and both original directory trees are retained for manual review.
- Added deterministic source-root and destination-root replacement-during-scan regressions. Exact-head Ubuntu/Windows CI and real Windows external-drive acceptance remain pending.


## P208.26 — nested recovery directory identity inventory
- Recovery verification now snapshots the identity of every directory beneath both source and copied roots, rejecting symlink/non-directory components and rechecking the complete directory tree after scans and file hashing.
- Detects nested directory additions, removals, and replacements even when the storage root itself remains unchanged and the file inventory appears identical.
- Added deterministic empty-directory replacement regressions for both source and destination trees. Exact-head Ubuntu/Windows CI and manual Windows/external-drive acceptance remain pending.


## P208.27 — CI documentation-trigger isolation
- Audited the 24 P133–P156 audio/shutdown workflows plus P106 approval cancellation; removed shared documentation triggers from the workflows that contained them that were being launched by unrelated PATCHES.md and NEXT_PATCH.md edits.
- Those workflows remain scoped to their own runtime source, test, and workflow files, so actual code changes still run their relevant checks while documentation-only patch updates no longer fan out into unrelated suites.
- Added a focused workflow that audits the 24 workflow definitions. Existing queued runs are not retroactively cancelled; exact-head CI remains pending.

- P208.27 also removes duplicate push-plus-pull_request execution from the four focused P208.24–P208.27 workflows; pull-request CI remains the single validation path for reviewable patch branches.


## P208.29 — persistent storage writer and quota coverage audit
- Added `handoff/P208.29-storage-writer-audit.md` documenting verified quota integration boundaries across archive, session, transfer, migration, profile lifecycle and review/settings UI modules.
- Confirmed quota enforcement is per configured root and only applies to cooperating writers supplied with a quota manager; migration manifests/journals and profile-removal metadata are outside the three measured content roots by default.
- Source audit only. No runtime tests or universal quota coverage are claimed. P208.28 exact-head CI remains queued.

- Expanded the inventory to task-history SQLite, task JSON/workdirs, avatar VRM/profile/accessory stores, saved Personas and long-term memory JSON. These stores do not accept quota managers in the inspected implementations; construction-site root ownership remains to be traced.


# P208.30 — read-only unified storage inventory
- Branch: `qa/p208-30-unified-storage-inventory`, stacked on P208.29 / PR #262 at `f645562f8bc537540a790171756574336c4f7c86`.
- Adds `app/core/unified_storage_inventory.py`, a read-only aggregator over independently configured storage roots.
- Reports per-root status (`measured`, `not_created`, `unavailable`), measured bytes, configured quota/remaining bytes where applicable, category totals and safe inventory entries.
- Rejects duplicate IDs and overlapping roots. Unavailable roots remain unknown and make the aggregate incomplete; they are never represented as zero usage.
- Adds focused unit tests and an Ubuntu compile/regression workflow. Exact-head validation pending; no test pass claimed.
- Does not combine independent quotas into a single write ceiling, register every app data directory, or change any writer. See `handoff/P208.30.md`.

- Follow-up validation: P208.27 false-positive audit fix passed on exact head `45438d5be8629ad1657d63a3a7d1525120c82a` (run `51183381798`); all 24 associated current-head workflow runs passed. Earlier failures/cancellations are superseded historical runs.


## P208.31 — task persistence ownership and retention audit
- Added `handoff/P208.31-task-persistence-ownership-audit.md` with source-backed findings for SQLite task history and file-backed task checkpoints/workdirs.
- Confirmed `TaskHistoryStore` stores metadata only and applies a 500-record default retention bound; `TaskStore` writes task JSON, turns and workdirs and prunes older finished tasks beyond its 100-record retention bound.
- Identified the unresolved product boundary: task-workspace pruning is automatic lifecycle cleanup, not quota-triggered cleanup, and must not be presented as satisfying the user's no-auto-delete storage requirement.
- Constructor call sites and concrete task-root ownership remain untraced; no speculative root registration or writer/quota behavior changed. Documentation-only source audit; no tests run.
- See `handoff/P208.31-task-persistence-ownership-audit.md`.

- Follow-up path trace: production desktop `ensure()` constructs `TaskEngine(tasks_dir(), reports_dir(), ...)`; task files live under `app/memory/tasks`, reports under `app/reports`, and task-history SQLite is a sibling file at `data("memory", "task_history.sqlite3")`. These must be measured separately; registering the whole memory parent would double-count the task root.

## P208.32 — safe single-file storage inventory
- Extends the read-only inventory with explicit file roots while keeping directory roots backward-compatible.
- Measures a database file and any SQLite `-wal`, `-shm`, and `-journal` sidecars as one logical root; rejects symlinks, non-regular files, unsafe parent components and orphaned sidecars.
- Reports missing files as `not_created`; computes optional per-file quota/warning/remaining measurements without write reservations or enforcement.
- Adds database/sidecar preservation, missing-file, quota-warning and fail-closed tests plus a dedicated Ubuntu workflow. Exact-head CI pending; no local test or Windows acceptance claimed. See `handoff/P208.32.md`.

- Exact-head Ubuntu run `51190200843` passed on initial implementation head `0204688adfff09948fd2350b430bd4a7f13289c3`; compile and focused inventory tests both succeeded. Handoff evidence update is now committed and requires the workflow's new exact-head run before merge.


## P208.33 — verified desktop task-storage root registry (candidate)
- Branch: `qa/p208-33-task-storage-root-registry`, stacked on P208.32 / PR #266.
- Adds a read-only root registry for the production desktop task workspace (`memory/tasks`), generated reports (`reports`) and task-history SQLite database (`memory/task_history.sqlite3`).
- Keeps each root usage-only; does not assign quotas or alter task retention. Does not register the broad `memory` parent, avoiding overlap and double-counting.
- Adds focused tests for path alignment, independent measurement, missing roots and overlap rejection; Ubuntu workflow also reruns P208.30 inventory tests.
- Storage Review UI wiring, cloud/server roots, user review/export controls for task artifacts, and removal/replacement of automatic retention remain follow-ups. No Windows/owner-device acceptance claimed.


## P208.34 — task storage visibility in Manage Storage (candidate)
- Branch: `qa/p208-34-task-storage-review-integration`, stacked on P208.33 / PR #267.
- Integrates the verified desktop task workspace, generated reports and task-history SQLite database into the Storage Review usage summary as separate usage-only categories.
- Unavailable roots are displayed as unavailable, not zero; no quota is invented for these categories.
- Adds formatter, UI wiring and focused tests for measured/not-created/unavailable states and source integration.
- Task-item selection/export/delete, server task roots and retention-policy reconciliation remain follow-ups. No automatic cleanup or writer quota enforcement introduced.


## P208.35 — task persistence retention and manual-review gap audit (candidate)
- Audits TaskStore payload/checkpoint/workdir storage, TaskHistoryStore metadata and AgentTaskPanel controls.
- Confirms TaskStore silently prunes finished task bundles beyond 100 and truncates event history beyond 200; TaskHistoryStore defaults to 500 records and prunes older metadata during recording.
- Existing task-history export is metadata-only; it does not export task payloads, checkpoints, workdirs or generated reports.
- Defines follow-up order for per-task review/export/delete, disabling silent pruning/truncation and adding quota admission only after writer ownership is registered.
- Documentation-only; no runtime behavior changed and no universal quota enforcement claimed.


## P208.36 — read-only per-task bundle inventory (candidate)
- Branch: `qa/p208-36-task-bundle-inventory`, stacked on P208.35 / PR #269.
- Adds `TaskBundleReviewService` to group each task record, matching checkpoints, workdir files and safely-contained generated report into a per-task bundle.
- Exposes task ID/title/assistant/status/timestamps, measured bytes, file count, artifact roles, active-state protection marker and review issues.
- Rejects unsafe IDs, filename mismatches, symlink traversal, external report paths, corrupt records and duplicate IDs.
- Read-only only; no export/delete/move, quota admission or retention changes. GUI selection and Windows acceptance remain follow-ups.


## P208.37 — verified task-bundle export (candidate)
- Branch: `qa/p208-37-verified-task-bundle-export`, stacked on P208.36 / PR #270.
- Adds a selected-task export service for terminal, clean bundles only; active tasks and any bundle with unresolved inventory issues are refused.
- Copies task record, checkpoints, workdir artifacts and contained generated report into a collision-safe task folder on an existing destination directory.
- Writes a manifest with per-file SHA-256 and verifies source/destination hashes and sizes before publishing the staged export.
- Refuses existing destination folders; failures clean the staging folder. Adds focused export tests and Ubuntu CI.
- UI integration, owner-selected item flow, explicit delete/move and Windows acceptance remain follow-ups.


## P208.38 — selectable task storage review and export UI (candidate)
- Branch: `qa/p208-38-task-review-export-ui`, stacked on P208.37 / PR #271.
- Adds a dedicated Background Task Storage dialog reachable from Manage Storage.
- Lists each task bundle with title, assistant, status, file count and measured bytes; active tasks and bundles with unresolved inventory issues are not selectable for export.
- Adds refresh and user-selected destination export using P208.37's verified SHA-256 export service; originals remain untouched.
- Adds focused UI-wiring tests and Ubuntu workflow rerunning P208.36/P208.37 regressions. Per-task deletion/move and retention changes remain follow-ups.


## P208.39 — explicit reversible task deletion (candidate)
- Branch: qa/p208-39-explicit-task-delete-v3, stacked on P208.38 / PR #272.
- Adds a confirmed per-task move to a hidden Deleted Items quarantine; this is reversible and does not permanently erase task data.
- Includes task JSON, matching checkpoints, workdir files and a generated report only when it is not shared by another task.
- Active/non-terminal tasks, live worker threads, unsafe paths, symlinks, corrupt/incomplete bundles and shared reports are protected.
- Integrates Delete/Restore controls into Background Task Storage. Both operations require explicit confirmation; restore refuses to overwrite any existing file.
- Adds focused service tests and Ubuntu CI. Permanent purge, quota admission and automatic-retention removal remain separate work.


## P208.40 — disable silent task retention (candidate)
- Branch: qa/p208-40-disable-silent-task-retention, stacked on P208.39 / PR #275.
- Removes TaskStore's automatic pruning of finished tasks beyond the old 100-task threshold and removes automatic event-history truncation beyond 200 entries. Legacy _prune remains as a no-op for compatibility.
- Removes automatic max_records pruning from TaskHistoryStore task records and result-share audit metadata. max_records now limits query page sizes only.
- Preserves explicit user-invoked retention/delete/clear methods; adds a confirmation dialog before bulk age-based retention in AgentTaskPanel.
- Adds seven behavioral/source-wiring tests and Ubuntu CI. Quota admission and full paginated history review remain future work.
- Also disables AgentTaskBoard stale-history cleanup from the 500 ms UI refresh loop; the legacy cleanup_stale method is now a no-op. The in-memory ticket cache may still evict old transient result objects, but persistent history rows are preserved.


## P208.41 — complete paginated task-history review (23 December 2026)
- Branch: `qa/p208-41-task-history-pagination`, stacked on P208.40 / PR #276.
- Added deterministic offset pagination and an independent total-count query to the metadata-only SQLite task history. Search, sender and status filters are applied identically to page retrieval and total counts; ordering includes a stable task-ID tie-breaker.
- Exposed paginated history through AgentTaskBoard and replaced the desktop panel's implicit newest-100 history view with explicit NEWER/OLDER controls and a visible record range/total. Page size is bounded at 100; navigating older pages does not require loading all records into memory.
- Live in-session task results remain available when their metadata row is on the selected page. Older persisted rows remain reviewable even after the transient in-memory ticket cache has rolled over.
- Added six focused tests for full multi-page coverage without duplicates, stable page boundaries after status updates, filtered count/page consistency, strict offset validation, board forwarding and UI navigation wiring. Added Ubuntu CI including P208.39/P208.40 lifecycle regressions.
- Exact-head CI and Windows/owner-device GUI acceptance are pending until workflow execution. Export-history currently remains a separate bounded export path and is not yet a paginated full-history export.
- Next: extend pagination to result-share audit history and full metadata export; harden Deleted Items error visibility; then add explicit permanent-purge policy and quota admission that rejects writes without deleting user data.


## P208.42 — fail-closed Deleted Items review state (23 December 2026)
- Branch: `qa/p208-42-deleted-items-fail-closed-ui`, stacked on P208.41 / PR #277.
- The Background Task Storage dialog now catches Deleted Items inventory failures (including unsafe/symlinked, unreadable or malformed quarantine state) instead of allowing that secondary inventory to crash the whole dialog.
- Failures appear as an explicit UNAVAILABLE — REVIEW REQUIRED row with an accessible status explanation. The quarantine is not presented as empty, and restore remains disabled until a later successful scan.
- A successful empty inventory is separately reported as zero quarantined bundles, avoiding confusion with an unavailable inventory.
- Added four focused UI safety/source-wiring tests and an Ubuntu workflow that runs P208.39–P208.42 plus P034/P170/P190/P191 compatibility regressions. The P208.41 run exposed two compatibility issues (older accessibility test doubles and stale-cleanup expectations); this stack now keeps pagination accessibility optional for legacy adapters and updates the legacy cleanup test to assert the no-auto-delete policy.
- Exact-head CI and Windows/owner-device GUI acceptance are pending. This does not change the underlying quarantine or purge policy.
- Next: paginate result-share audit and complete metadata export; implement permanent purge only as a separately confirmed irreversible action; then add quota admission that rejects writes without deleting or overwriting existing data.


## P208.43 — paginated result-share audit history (23 December 2026)
- Branch: `qa/p208-43-result-share-pagination`, stacked on P208.42 / PR #278.
- Added total-count and bounded offset-page queries for result-share audit metadata, scoped to the current sender profile. Stable creation-time ordering prevents status updates from shifting rows between pages.
- Exposed paginated result-share listing/count through AgentTaskBoard and added NEWER SHARES / OLDER SHARES navigation with visible range and total in the desktop task panel.
- The revoke action remains available only for a selected pending share on the visible page and still requires explicit confirmation; paging does not broaden permissions.
- Added six focused tests for full coverage, stable boundaries, offset validation, board API, UI navigation and live approval FIFO. The P208.41 workflow also runs the Windows-sensitive P034 desktop panel regression; its failure exposed that database recency ordering could reverse the live approval queue, so the panel now preserves the runtime ticket order within each fetched page while keeping stable SQL page membership.
- Exact-head CI and Windows/owner-device acceptance are pending. Full metadata export remains bounded and is a separate follow-up.
- Next: implement complete, safely streamed task/share metadata export; add separately confirmed permanent purge; then add quota admission that rejects writes without deleting or overwriting user data.


## P208.44 — complete atomic streaming task-history export (23 December 2026)
- Branch: `qa/p208-44-streamed-task-history-export`, stacked on P208.43 / PR #279.
- Added `TaskHistoryStore.iter_records()`, which streams matching metadata rows from one SQLite read snapshot in bounded batches instead of loading the full result set into memory.
- Added `AgentTaskBoard.write_history_export()` for complete JSON or CSV export. It writes to a temporary sibling file, flushes/fsyncs, and atomically replaces the user-selected destination only after the full export succeeds. A failed export preserves any existing destination and removes the partial file.
- The JSON schema is versioned as `batman.task-history.metadata.v3`; CSV formula-like cells are prefixed to prevent spreadsheet formula execution. Only task metadata is exported; prompts, task bodies, results and credentials are not stored by this export path.
- Switched the desktop EXPORT HISTORY action to the streaming writer and reports the exact exported record count. The older bounded string-returning API remains for compatibility.
- Added five focused tests for >1,000-row streaming, complete JSON output, CSV formula sanitization, atomic failure behavior and UI wiring. Extended the existing task-history workflow to include P208.44.
- Exact-head CI and Windows/owner-device acceptance pending.
- Next: stream result-share audit export alongside task history; then implement separately confirmed permanent purge and quota admission that refuses writes without deleting/overwriting user data.


## P208.45 — complete streamed result-share audit export (23 December 2026)
- Branch: `qa/p208-45-streamed-share-audit-export`, stacked on P208.44 / PR #280.
- Added `TaskHistoryStore.iter_result_shares()` to stream every sender-owned result-share metadata row from a stable SQLite read cursor in bounded batches.
- Added `AgentTaskBoard.write_result_share_export()` for complete JSON v1 and CSV export. The output is staged to a temporary sibling file, flushed/fsynced, and atomically published only after success; failed exports preserve an existing destination and remove the partial file.
- CSV formula-like values are prefixed to prevent spreadsheet formula execution. The export includes only share IDs, related task IDs, profile IDs, status and timestamps; it never exports task/result content.
- Added an explicit EXPORT SHARE AUDIT control to the desktop task panel with an accessible name/description and record-count feedback.
- Added seven focused tests for 1,007-row streaming, sender scoping and metadata shape, CSV formula sanitization, atomic failure behavior, validation/missing store, UI wiring, and protection against selecting the live SQLite database as the export destination. Both task-history and result-share exporters reject that database path. Extended the task-history workflow to execute P208.45.
- Exact-head CI and Windows/owner-device acceptance pending.
- Next: complete the unified storage inventory across assistant profiles, Personas, avatars, task workdirs, reports and backup roots; then add quota admission that refuses writes without deleting or overwriting existing data. Permanent purge remains a separate explicitly confirmed operation.


## P208.46 — profile, Persona and avatar storage inventory
- Added `app/core/profile_storage_roots.py` to register the verified `config_dir()` root once, covering the assistant profile registry, saved Persona library, avatar appearance files, VRM model files and accessory catalogs.
- Manage Storage now shows this root separately from configured conversation/archive/backup roots and task storage. It is usage-only; no quota or automatic cleanup is implied.
- Added five focused tests and `.github/workflows/p208-46-profile-persona-avatar-storage.yml` to run P208.46 plus P208.34/P208.33/P208.30 regressions.
- This is not universal Library coverage: other persistent stores still require source-level discovery and writer mapping before admission control can be claimed.


## P208.47 — assistant long-term memory inventory
- Added `app/core/assistant_memory_roots.py` for the non-overlapping `memory/profiles` directory and legacy `memory/long_term.json` file.
- Avoids scanning the entire `memory` parent because task workspace and task-history SQLite have separate inventory ownership. Inventory avoids the migration-capable memory path helper and performs no writes.
- Manage Storage displays measured / not-created / unavailable memory states without assigning a quota.
- Added six focused tests and `.github/workflows/p208-47-assistant-memory-storage.yml` covering P208.47 plus P208.46/P208.34/P208.33/P208.30 regressions.
- Audit finding for follow-up: `app/memory/memory_manager.py::_trim_to_limit()` still drops oldest entries at its 200,000-character guard. Inventory does not resolve this retention behavior.

## P208.49 — assistant memory export
- Added app/core/memory_export.py for a complete local JSON copy of the selected assistant profile's memory. It validates the source, rejects symlink paths and non-object/corrupt JSON, refuses overwrite, publishes atomically, and verifies the copied bytes with SHA-256.
- Added a read-only profile path resolver to avoid triggering legacy migration when choosing an export source.
- Added EXPORT MEMORY JSON to MemoryOverlay, with a native save dialog and clear local-only/source-preserved feedback.
- Added six focused regression tests and extended the inherited P208.47 workflow to run P208.49 before the prior memory/storage regression suites.
- Exact-head CI passed on run 51280712399; owner-device acceptance remains outstanding.

## P208.50 — assistant memory review and manual deletion
- Added strict read-only memory review snapshots for the selected profile, including all saved facts and complete session history. Invalid JSON, malformed categories, and malformed sessions fail closed.
- Added fingerprint-checked manual deletion of one fact or one session summary. The operation verifies the exact item has not changed since review, then preserves all unrelated memory.
- Updated MemoryOverlay with session-history review, per-item confirmation, safe refresh, and HTML escaping of stored content.
- Added seventeen regression tests covering legacy JARVIS writes as well as usage isolation and included them in the inherited memory/storage CI workflow. Exact-head CI passed on run 51281946019; desktop acceptance remains outstanding.


## P208.51 — per-assistant memory quota
- Added `app/core/assistant_memory_quota.py` with independent per-profile quotas, a 10 MiB default, validated versioned settings, atomic persistence outside memory storage, and read-only usage snapshots.
- Gated all `save_memory` writes—including session summaries—through `StorageQuotaManager.reserve`, reserving net file growth while keeping the write inside the reservation. A full quota rejects growth without replacing existing bytes.
- Explicit manual reductions are still allowed if the user lowers a quota below current usage. Quota changes themselves never mutate existing memory.
- MemoryOverlay shows used/quota/remaining, warns near capacity, and includes a per-assistant quota editor.
- Added seventeen regression tests for profile/legacy isolation, full-root usage accounting, symlink rejection, quota boundaries and no-data-loss behavior; extended the inherited Ubuntu workflow. Exact-head CI pending; no desktop acceptance claimed.


## P208.52 — unified storage audit summary
- Consolidated configured conversation/archive/backup roots with verified task workspace/reports/history, profile/Persona/avatar config, and assistant-memory roots in a single read-only inventory.
- Global overlap validation prevents double counting. Overlap or unresolved roots suppresses the combined total rather than presenting misleading numbers.
- Complete totals are shown only for complete inventories; partial scans name unavailable roots. Usage-only roots are explicitly distinguished from roots with configured quota values.
- Added six focused regressions and extended the inherited memory/storage CI workflow. Exact-head CI pending.

- Archive and Backups retain the existing fallback to the configured Conversations quota when their own quota setting is absent; the audit labels this inheritance explicitly.


## P208.80 — recovery review readiness
- Resolved a real UI dead-end: once Conversations has loaded the session stores, the pending-removal review initializes the configured archive store before its first evidence scan. Previously the row was marked not_initialized, which disabled retry before the handler could initialize the archive store.
- Added visible availability guidance for uninitialized session stores, missing/unverified archive evidence, eligible guarded recovery, and manual-review blocks.
- Mouse selection and keyboard row changes both refresh the retry state. The action remains disabled until the existing evidence preflight permits it.
- Kept the No-by-default confirmation, fresh evidence rescan, journal fingerprint binding, and lifecycle-level safety checks.
- Corrected the legacy Windows test's expected error text to match the existing descriptor-safe recursive deletion guard; production cleanup behavior was not relaxed.
- Added six P208.80 regressions and a new Ubuntu/Windows CI workflow including P208.74–P208.80 and legacy lifecycle coverage. Exact-head CI pending.
- The inherited P208.85 broker also now auto-expires queued/visible approvals after 90 seconds using cancellable timers; expired prompts are denied and hidden without requiring a click or another request. Deterministic timer coverage included.
- CI coverage expanded to real PyQt6 Persona Library/Avatar Studio dialog, archive, accessibility and profile-integration suites; previously skipped P208.57 UI cases are rerun with Qt installed.\n
- Inherited persistence-integrity fix: malformed/stale profile rows and non-canonical stored resource identities fail closed; later approval/revoke operations cannot silently discard unrecognized rows. Added dedicated regressions.

- P208.87 prerequisite found: the live action and plugin dispatch paths do not pass a trusted assistant profile ID. Propagate `runtime_profile().id` before connecting OS-resource adapters.
## P116 — Rocky Persona preset refinement (candidate)
- Refines the existing `rocky-inspired` preset as an inventive nonhuman engineer and loyal teammate, with scientific curiosity, testable problem-solving, adaptive communication and collaboration.
- Keeps the stable preset ID unchanged so existing saved references remain valid.
- Adds regression coverage for the defining high-level traits.
- Persona-only change: assistant identity, voice, avatar and memory remain separate and untouched.
- See [handoff/P116.md](handoff/P116.md). Exact-head CI pending; no merge or owner-device acceptance claimed.

- Expanded P116 acceptance: P072 catalog/dialog and P091 saved-library import tests cover the Rocky copy-edit-save path and import/edit/save for Zero Two, Shrek and Darwin. Saved records retain source-preset provenance and remain independent of avatar state. Existing workflows run on Ubuntu and Windows.
## Approved Freefall Computer Use integration stream — P231–P240
- Freefall is approved as a separately versioned MCP Computer Use backend within BATMAN, not as a separate product or vendored source fork.
- P231–P238 cover provider contract, MCP lifecycle, Dry-run, BATMAN-owned permission broker, app-scoped Background, task monitoring/recovery, settings UI and multi-assistant conflict control.
- P239 reserves Windows Drive consent and interactive control; Drive remains disabled until real consent UI, takeover and emergency Stop are implemented and Windows-tested.
- P240 covers Windows/Arabic/privacy/real-world acceptance. Default is Dry-run; no automatic install/update; BATMAN permissions remain authoritative.
- P209–P230 numbering is preserved. See `handoff/FREEFALL-PATCH-ROADMAP.md` and `research/FREEFALL_INTEGRATION_ASSESSMENT.md`. Planning only; P231 has not started.
## P208.17 — storage audit freshness and active-root scope (22 December 2026)
- Branch: `qa/p208-17-storage-audit-freshness`, stacked on P208.16 / PR #248.
- Added an explicit **REFRESH STORAGE MEASUREMENTS** control to Manage Storage. It rescans the configured Conversations, Archive and Backups roots on demand and updates the usage, remaining quota, reservation, item-count and category figures from the P208.16 single-pass audit.
- Every refresh displays a local, timezone-aware measurement timestamp. The refresh control is restored in a `finally` path even if inventory refresh raises, avoiding a permanently stuck control.
- The storage summary now explicitly states its scope: only currently configured active roots are counted. Retained old migration sources outside those roots are not silently added to active Library quota totals.
- Existing delete/archive flows already refresh the complete inventory after their operation; verified export refreshes measured usage without changing original inventory because export is copy-only. The explicit control lets the user rescan after external filesystem changes as well.
- Added regression checks for the refresh control, timestamp, active-root scope and error recovery. Ubuntu/Windows CI repeats storage review, quota, migration, archive and recovery suites three times.
- Exact-head CI and manual GUI acceptance remain pending. No local test run is claimed.
- Known boundary: external processes can change files at any time; displayed figures are a timestamped complete scan, not a filesystem lock or a live byte counter.
- Next: build an explicit per-root reconciliation report against migration manifests and show source-retained/destination-active relationships without double-counting either root.

- Refresh-button hardening: the control is disabled during a synchronous scan to prevent duplicate requests, and re-enabled in `finally` even if inventory enumeration fails.

- Failed-refresh safety: if inventory enumeration fails, the dialog retains the last completed measurement but explicitly marks it stale and warns the user not to treat it as current; the refresh control is still re-enabled in `finally`.
## Mainline reconciliation — 20 December 2026 (authoritative through P082)

The entries above P077–P082 contain stale candidate labels and malformed escaped newlines. The following merged status supersedes those historical labels:

- **P077 — merged:** rigid GLB accessory attachment using an explicit descriptor bound to assistant profile, exact VRM SHA-256, asset SHA-256, and an allowlisted humanoid anchor. Skinned/morph-target meshes are rejected; cloned resources are detached/disposed safely.
- **P078 — merged:** accessory selection, explicit anchor selection, local asset serving, and attachment/removal controls in the VRM preview.
- **P079 — merged:** validates the selected humanoid anchor and applies bounded position/rotation/scale mapping transforms.
- **P080 — merged:** adds conservative size-ratio fit diagnostics. This is a heuristic, not mesh collision detection or guaranteed fit.
- **P081 — merged:** adds an opt-in world-space bounding-box overlay for the selected accessory, refreshed during animation and cleaned up on removal.
- **P082 — merged:** restricts the overlay to the currently selected attached accessory; selection changes clear stale helpers and refresh the new selection. Linux and Windows focused accessory regression suites passed three repetitions each before merge.

P082 merge commit: `7640b393670fd0be9801a758467ba2ecbe875e2d` (PR #60). These features do not claim arbitrary hair/clothing mesh replacement, skinned accessory retargeting, collision detection, or owner-device visual acceptance.
