## Current continuation — P208.87
- Branch: `qa/p208-87-trusted-action-profile-context`, stacked on P208.86 / PR #328.
- Propagates the immutable runtime-owned profile ID through action/plugin dispatch and validates that it is a nonblank string.
- Model-supplied profile IDs, display names and Persona text are not trusted identity sources. Existing handler signatures remain compatible.
- Adds ten focused regressions and Ubuntu/Windows CI. Local tests were not run; exact-head CI pending.
- No OS adapters are connected. P208.88 file read/folder listing is gated on P208.87 passing CI.
- See `handoff/P208.87-trusted-action-profile-context.md`.

## Current continuation — P208.86
- Branch: `qa/p208-86-resource-permission-manager`, stacked on P208.85 / PR #327.
- Added resource grant inventory/revoke API, real Qt manager overlay and separate Quick Drawer entry.
- Corrupt/stale grant stores fail closed and are not rewritten. One-time approvals are excluded from persistent inventory.
- No OS resource adapters are connected. CI pending.
- See handoff/P208.86-resource-permission-manager.md.

## Current continuation — P208.85
- Branch: `qa/p208-85-resource-permission-ui`, stacked on P208.84 / PR #326.
- Added `core.resource_permission_requests`, `ResourcePermissionBanner`, thread-safe UI facade signals and MainWindow/runtime binding.
- Broker supports FIFO request review, exact request IDs, expiry, queue capacity, cancellation, stale-ID denial and no-UI fail-closed behavior.
- Persistent choices only for exact-resource read/list. No OS adapters are wired; no end-to-end file/device permission is claimed. CI pending.
- See handoff/P208.85-resource-permission-ui.md.

## Current continuation — P208.84
- Branch: `qa/p208-84-resource-capability-policy`, stacked on P208.83 / PR #320.
- Added `app/core/resource_capabilities.py` and `tests/test_p208_84_resource_capabilities.py`.
- Policy is separate from P030 data-sharing consent; default-deny, assistant-scoped exact-resource grants, one-time atomic consumption/90-second expiry, read-only persistent grants, revocation, corruption fail-closed and privacy-minimized audit.
- UI approval and file/folder/link/phone-app adapters are not connected. No end-to-end OS access is claimed. Exact code/test commit `8b2bb44ce8b5a66157a6633ccc35890376db740a` passed Ubuntu/Windows run 51374861192: compileall and 43 tests per platform (12 P208.84, 15 P030, 6 P031, 4 P178, 6 P197).
- See handoff/P208.84-resource-capability-policy.md.

## Current continuation — P208.83
- Branch: `qa/p208-83-parallel-assistant-conversations`, stacked on P208.82 / PR #318.
- Exercises the production `MainWindow._open_assistant_conversation` path and real Qt conversation windows with a real profile-scoped registry/store.
- Uses a deterministic fake provider to verify simultaneous JARVIS/EDITH requests, one lazy shared service, isolated windows/transcripts, window reuse and fail-closed behavior after session deletion.
- Conversation-window test commit `21126373f4e92bc04ff883b8e365182e1c2a3eca` and expanded workflow commit `e00bd62aaf8b76ce7e6094add3752017ece18f59` passed run 51370784002. Expanded GitHub Actions run [51370784002](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51370784002) passed on Ubuntu and Windows: 95 tests per platform across P208.83 (1), P208.82 (3), P202 (13), P206 (3), P208.1 (11), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16); compileall passed. The initial attempt exposed a test assertion bug; corrected commit passed.
- Live provider, full MainWindow startup and owner-device acceptance remain separate.
Upstream integration risk: P208.1 / PR #230 still reports `mergeable=false` against P208 / PR #228 despite its P202/P206 test fixes and passing CI. It is five commits behind the parent branch; no force-push or merge was performed. Reconcile this history before integrating the full stack.
- See handoff/P208.83-parallel-assistant-conversations.md.

## Current continuation — P208.82
- Branch: `qa/p208-82-conversations-temp-root-integration`, stacked on P208.81 / PR #317.
- Adds real offscreen integration coverage for `MainWindow._open_assistant_conversations`, using the actual Qt hub, settings/quota/session stores and registry under isolated temporary roots.
- Verifies session creation/persistence/reload, JARVIS/EDITH separation, lazy provider construction, corrupt-settings fail-closed behavior and first-run cancellation without creating default roots.
- Corrected implementation/workflow head `5a26d5a0fb476bf781fdcae8f6c57bfac3e38094` passed Ubuntu/Windows in run 51365381640: P208.82 (3), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16) tests per platform; compileall passed. The first attempt exposed missing CI-only psutil; it was added and the corrected run passed.
- Full MainWindow constructor, live provider and owner-device acceptance remain separate.
- See handoff/P208.82-conversations-temp-root-integration.md.

## Current continuation — P208.81
- Branch: `qa/p208-81-recovery-review-qt-harness`, based on P208.80 head `21363b1dd09d020408066cb3db921bb107724cca`; stacked child of PR #316.
- Adds real PyQt6 offscreen interaction tests for the production profile-removal review method: keyboard selection, missing-store gating, No-default cancellation, confirmed retry with fresh inventory, stale fingerprint rejection, and empty state.
- All paths use temporary config/avatar roots and controlled lifecycle dependencies. Ubuntu/Windows Python 3.12 workflow added, including P208.80/P208.79/P208.77/P208.71/P208.10 regression suites.
- Exact-head commit `50327503e85eb4d707bbc61b1e5b477bb16cbd29` passed Ubuntu/Windows push run 51363885792 and PR run 51363896326; inherited P208.58–P208.69 workflow passed both platforms in run 51363896957. Five P208.81 Qt tests passed per OS.
- Windows correctly skipped one P208.77 capability-dependent recursive-cleanup test because descriptor-safe `shutil.rmtree` is unavailable; fail-closed retention tests passed.
- Full application startup, physical desktop, screen-reader and owner-device acceptance remain separate.
- Keep Draft and stacked; do not merge or retarget before P208.80 parent validation/review.
- Next: P208.82 full application boot and Conversations/recovery-store initialization against isolated temporary config/data roots, using real stores/lifecycle where safe.

## Current continuation — P208.79
P208.79 adds explicit, guarded retry for verified committed-removal journals. The UI requires confirmation, re-scans inventory, compares journal fingerprint and archive/quarantine state, then calls the lifecycle service with the expected fingerprint. The service rejects journal replacement before cleanup; failures preserve the journal. Cross-platform regression CI added; exact-head results pending. See handoff/P208.79-confirmed-recovery-retry.md.

## Current continuation — P208.78
P208.78 surfaces descriptor-safe cleanup capability and advisory recovery guidance in the pending-removal review table/details. The screen remains read-only; no retry or deletion action was added. Unsafe journal/path states, retained registry entries, and uninspected/incomplete archive evidence require manual review. Seven classifier tests and Ubuntu/Windows CI added; exact-head status pending. See handoff/P208.78-recovery-review-guidance.md.

## Current continuation — P208.77
P208.77 adds recovery retry contract tests: fail-closed repeated attempts and transient cleanup errors must preserve both journal and quarantined data; a missing quarantine can complete a committed recovery; successful retry is idempotent where descriptor-safe recursive deletion is supported. Ubuntu/Windows CI added; exact-head status pending. See handoff/P208.77-recovery-retry-contract.md.

## Current continuation — P208.76
P208.76 removes the unsafe recursive-deletion fallback: directory cleanup is allowed only when the runtime advertises descriptor-safe `shutil.rmtree`; otherwise the journal/quarantine are retained for safe retry or review. Four focused tests and Ubuntu/Windows CI added. Exact-head CI pending; Windows cleanup may intentionally remain pending. See handoff/P208.76-platform-safe-cleanup.md.

## Current continuation — P208.75
P208.75 shares filesystem path validation across the read-only inventory and destructive recovery. Recovery journal reads are bounded and identity-checked before decoding; quarantine root/entry checks are repeated around cleanup. Five tests and Ubuntu/Windows CI added; exact-head CI pending. Recursive path-based deletion remains a known residual race, explicitly deferred to P208.76. See handoff/P208.75-recovery-path-safety.md.

## Current continuation — P208.74
P208.74 adds six deterministic filesystem race tests and Ubuntu/Windows CI. Coverage includes journal and avatar path-chain changes, parent symlink replacement between lstat/open, no outside JSON decoding, fail-closed classification and unchanged persistent data. CI pending; no local test or owner-device GUI success claimed. Branch qa/p208-75-recovery-path-safety; stacked PR chain #307–#309, with P208.74 PR to follow. See handoff/P208.74-path-race-tests.md.

## Current continuation — P208.73
P208.73 path-chain hardening is committed on qa/p208-72-archive-evidence-review as the next stack layer over P208.72 / PR #308 and P208.71 / PR #307. Complete journal/avatar ancestor chains are validated and rechecked for identity changes; six tests and Ubuntu/Windows CI are added. Exact-head CI pending; owner-device GUI acceptance not claimed. See handoff/P208.73-path-chain-validation.md.

## Current continuation — P208.72
Branch: `qa/p208-72-archive-evidence-review`, stacked on P208.71 / PR #307. Read-only archive evidence cross-check implemented. The review reports schema/identity matches, missing, ambiguous, unreadable and not-initialized states; incomplete evidence blocks a clean committed-review classification. Six focused tests and Ubuntu/Windows CI added; exact-head checks pending. No owner-device GUI acceptance claimed. See `handoff/P208.72-archive-evidence.md`.

## Current continuation — P208.71

Branch: `qa/p208-71-removal-journal-review`, stacked on P208.70 / PR #306. Read-only pending-removal journal scanner and accessible desktop review dialog implemented. Includes safe journal/quarantine validation and explicit manual-review classification; no automatic recovery or cleanup. Focused Ubuntu/Windows CI pending. Next: P208.72 archive-evidence cross-check.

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

# BATMAN 1.0 — current branch-aware status (23 December 2026)

## Integration and development state
- Default branch `main` HEAD: `19418052013f87eefbd8f20e3b82ae92ec49d635` (`Add P208.45 result-share audit export handoff`). This is a documentation handoff commit, not the head of the active storage implementation.
- The active storage stack remains unmerged and ordered: P208.45 / PR #281 → P208.46 / PR #282 → P208.47 / PR #283 → P208.48 / PR #284.
- P208.48 branch: `qa/p208-48-memory-retention-no-silent-trim`, stacked directly on P208.47. Do not merge out of order.
- P208.48 replaces automatic memory-entry pruning with a non-destructive capacity refusal, preserves complete fact values and all session summaries, and reports refused writes rather than acknowledging success.
- Exact-head P208.48 CI is pending. No local test run, Windows owner-device GUI acceptance, or full interface acceptance is claimed.

## Remaining storage work
- P208.48 does not yet provide a configurable memory quota, verified memory export, or a comprehensive memory review/delete workflow.
- The next planned work is P208.49 verified assistant-memory export, followed by P208.50 explicit review/delete and quota admission after every memory writer is audited.
- Storage inventory remains partial; do not claim universal quota enforcement across all application data.

## Product acceptance boundaries
- P001–P200 describe the whole product roadmap, not an interface-only roadmap; P208 extends it for verified persistence and recovery gaps.
- Manual Windows/Linux GUI, screen-reader, physical audio, Android pairing, external-drive and browser/WebGL/VRM acceptance remain separate from automated CI.
- The interface is not declared complete. The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

## P208.29 expanded writer coverage
- Further source inspection found persistent stores for task-history SQLite, task JSON/turn history/workdirs, avatar VRM/appearance/accessories, saved Personas and profile long-term memory. The inspected store implementations do not accept quota managers.
- Some storage roots are injected by callers; construction sites remain part of the audit before any central quota implementation.
- This remains source inspection, not a complete repository-wide proof or runtime test result.

# P208.29 source-audit update
- Active audit branch: `qa/p208-29-storage-writer-audit`, stacked on P208.28 / PR #261.
- Source evidence confirms per-root quota reservations are opt-in at writer construction; migration journals/manifests, profile-removal journals and avatar quarantine data are not all included in the current Conversations/Archive/Backups totals.
- This does not establish a complete repository-wide writer inventory. The audit report identifies the next discovery steps.
- P208.28 exact-head CI was still queued at run 51170178616 in the latest observation. No P208.29 tests were run; no merge is proposed.

# BATMAN 1.0 — verified branch-aware status (22 December 2026)

## Integration baseline
- Main HEAD: `910535052c75b7af72d23701547011d40955d0d4`.
- Latest verified integrated feature: P172 / PR #184, merge `dc82c57c98f9f36f3f830419c8ced603ed197e20`; 54/54 exact-head workflows passed.
- The later P173–P208 work is not represented by the mainline integration point unless and until its dependency chain is merged.

## Active continuation
- P208.27 branch: `qa/p208-27-ci-doc-trigger-scope`; PR #260 is Draft; head `7bbd976ace114b069df7f8b5a09bb33e743341c6`; parent P208.26 / PR #259.
- P208.27 removes global shared-document triggers from 24 unrelated workflows and adds a focused audit. Its exact-head snapshot had 24 queued workflow runs and no completed validation.
- P208.28 continuation documentation reconciliation: `qa/p208-28-continuation-doc-reconciliation`, stacked on P208.27; documentation/test consistency work only.
- P208.26 exact head `4cfc9469771da2c844b0aa1d02761a0ed7945e49`; 24 queued workflow runs at the same snapshot. P208.25 and earlier recovery-hardening heads also showed queued runs. Treat the stack as unvalidated until exact-head results complete.

## Product and acceptance boundaries
- P001–P200 are whole-product patches; P208 is a justified extension for additional verified storage/session gaps.
- Session storage is local plaintext, not encryption. The session store and quota code document that limitation.
- Storage quota applies to cooperating writers using reservations; do not claim universal application-wide quota coverage without auditing every persistent writer.
- Manual Windows/Linux UI, screen-reader, physical audio, Android, external-drive and browser/WebGL/VRM acceptance remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

# BATMAN 1.0 — verified status (22 December 2026)

## Integration baseline
- Latest main HEAD is `910535052c75b7af72d23701547011d40955d0d4`; it contains two explicit revert commits undoing an accidentally published P208.12 file. The latest verified integrated feature remains P172, merged as `dc82c57c98f9f36f3f830419c8ced603ed197e20`.
- P173/P174 remain the interface-accessibility sequence on separate branches.
- The storage/profile continuation has a separate P208 sequence beyond the original P001–P200 roadmap because verified product gaps were found.

## Active storage development
- P208.18 PR #251: `qa/p208-18-migration-manifest-reconciliation`, head `f2d77a6bb669c0f4416187360653c21a95251cd3`; exact-head workflows queued at the audit snapshot.
- P208.19: `qa/p208-19-managed-storage-item-move`, stacked on P208.18. It wires the already-existing verified file-move service into Manage Storage for selected archive/backup files only.
- PR #249 and #250 are competing, divergent P208.17 alternatives. Resolve before merging the dependent storage stack.
- CI and manual external-drive acceptance are pending; no local test run is claimed.

## Acceptance boundaries
- Automated tests do not replace owner-device Windows GUI, external-drive, physical audio, Android or VRM acceptance.
- No automatic deletion of retained migration source folders.
- Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and accepted.

---

## P208.5 — manual recovery-backup cleanup (22 December 2026)
- Manage Storage includes external and legacy same-folder recovery backup entries, grouped by assistant profile, with measured file sizes and explicit checkboxes. Legacy copies can be removed without touching the active primary snapshot.
- Permanent backup removal requires the destructive no-backup action and confirmation; the UI warns that the last local recovery copy is being removed.
- Backup deletion is confined to the configured backup root and refuses symlink/non-regular entries.
- The Conversations hub now includes the recovery-backup quota in its admission check and pauses new sessions when either required root is full or cannot be measured.
- Matrix: 142 test methods per pass, 426 per OS, 852 total executions across Ubuntu and Windows. Exact-head CI remains pending.

## P208.5 — recovery migration conflict and path hardening (22 December 2026)
- Live and backup roots are checked before snapshot writes/deletion; load honors deletion/clear markers before touching backup storage.
- Legacy migration never overwrites a different valid backup. It keeps both files and treats the existing valid destination as authoritative for the active recovery path.
- Added symlinked backup-root and conflicting-valid-backup regression tests.
- Matrix: 142 test methods per pass, 426 per OS across three passes, 852 across Ubuntu and Windows. Exact-head runs remain queued.

## P208.5 — legacy recovery backup migration (22 December 2026)
- Startup now copies old same-folder .json.bak snapshots into the user-selected Backups root, verifies content and identity, and retains originals.
- The operation is idempotent, quota-gated, rejects conflicting destinations, and skips deleted/clearing profiles so stale backups cannot be reintroduced.
- Migration failures warn the user without silently deleting legacy copies or blocking readable primary conversation files.
- Current matrix: 142 test methods per pass, three passes on each of Ubuntu and Windows (852 total method executions). A per-profile destination conflict is isolated; other valid assistant backups still migrate. Exact-head CI remains pending.

## P208.5 — recovery-backup root integration (22 December 2026)
- Recovery .bak snapshots are now stored in the configured Backups root, separate from live conversation files.
- Independent live/backup quota reservations prevent a failed backup write from committing a new live snapshot or leaving mutated in-memory session state.
- Load recovers from the selected backup root; profile tombstones prevent stale external backups from resurrecting deleted profiles.
- Backup-root migration is wired into Settings and causes the live session adapter to be rebuilt after the verified copy.
- Current P208.5 test matrix: 142 methods per pass, three passes on each of Ubuntu and Windows (852 total executions). Exact-head CI is pending.

- First-run storage path inspection now rejects symlinked parent components as well as a symlinked target directory; regression coverage added.
## P208.5 follow-up hardening (22 December 2026)
- Fixed the P206 AST test defect that caused the latest P208.4 CI failure on both Ubuntu and Windows; the fix is present on the P208.4 base and P208.5 stack.
- Protected-folder inheritance now covers descendant files in Library inventory.
- Archive writes support safe idempotent retries after a prior archive succeeded but live deletion did not; conflicting data is never overwritten.
- P208.5 matrix: 142 test methods per pass, run three times on Ubuntu and Windows. Current exact-head runs remain queued; do not claim pass until completed.

## P208.5 manual cleanup UI
- Manage Storage lists active conversations across assistant profiles with approximate per-conversation sizes, pinned markers, and measured folder usage by category.
- User selects specific conversations; no automatic pruning exists. Cleanup offers archive-first deletion or a separate explicit no-backup deletion action.
- Clear-history also offers archive-first behavior and blocks on archive failure unless the user explicitly confirms clearing without a backup.
- Assistant-profile removal archive handling and quota enforcement in non-session writers remain outstanding.

## P208.5 archive and migration UX
- Single-conversation deletion now offers a verified archive copy first; if the copy fails, the active conversation remains unless the user explicitly chooses deletion without backup.
- The archive browser supports search, restore, Markdown export and confirmed permanent deletion. Archive metadata retains assistant display name/profile and conversation identity/timestamps.
- Storage location changes now invoke copy/verify/switch migration for one root at a time. New root is activated only after full copy verification and settings save; old root remains untouched.
- Destination free-space and configured category-quota preflight are enforced before copy.
- Conversation-root migration closes old conversation views and rebuilds the registry from the new root when Conversations is reopened.
- Clear-history and assistant-removal archive handling, plus the all-items storage review/cleanup screen, remain pending.

## P208.5 first-run and live UI
- First-run Conversations setup now asks the user to confirm/select conversation, archive and recovery-backup roots and set independent size limits.
- Storage Settings display usage and physical free space per root; the conversation hub shows live Library usage and pauses new sessions at quota exhaustion.
- Users can change quota and warning threshold from the hub. Location fields remain locked until a verified migration path exists.
- Manual item-by-item storage review/cleanup at quota exhaustion is still not implemented. Single-conversation delete and clear-history now offer verified archive first; archive search, restore, export and confirmed permanent deletion are available. Assistant-profile removal archival remains pending.

## P208.5 storage settings follow-up
- Canonical persistent preferences live in `app/core/storage_settings.py`; the duplicate preference model in `storage_quota.py` has been removed.
- Settings support independent conversation/archive/backup paths and quotas, absolute non-overlapping roots, atomic JSON replacement, schema validation, symlink/size checks, and config isolation outside managed data roots.
- Quota reporting includes per-category totals, in-flight reservations, warning state and protected-item metadata.
- Session snapshot writes can opt into quota enforcement through `AssistantSessionStore(quota_manager=...)`; all other writers still require integration.
- Exact-head PR CI after the latest settings hardening remains pending.

# P208.5 storage preferences update (22 December 2026)

- Persistent settings backend now stores conversation, archive, and backup locations and independent quotas.
- Archive and backup are optional until chosen; configured roots must be absolute and non-overlapping.
- Settings use atomic replacement and strict schema validation.
- No UI or migration is complete; current code does not move existing data or select a default folder on behalf of the user.
- Maintain no-auto-delete policy and require explicit item selection for cleanup.

## P208.5 integration follow-up
- The quota manager is now connected optionally to `AssistantSessionStore`; callers that provide it get path-boundary validation and net-growth quota checks for snapshot writes.
- Rejected writes are covered by a regression asserting registry rollback and unchanged disk snapshot.
- Exact-head CI after this integration is not yet verified. The previously successful P208.5 run predates this integration.
- This still does not provide persistent Settings preferences, Settings UI, archive/restore flows, or quota enforcement for all application writers.

# BATMAN 1.0 — project status through P208.5 foundation

## Active persistence stack
- P208.4 / PR #236 remains open and unmerged, stacked on P208.3. Its exact-head tests exposed a pre-existing P206 AST-test defect; the test was corrected on the P208.4 branch. Re-run exact-head CI before considering merge.
- P208.5 / branch `qa/p208-5-library-storage-quota` is stacked on the corrected P208.4 head.
- P208.5 adds a backend quota manager and non-destructive inventory foundation. It is not yet integrated into Settings or all storage writers.
- New P208.5 workflow tests quota accounting and P206 capacity feedback on Ubuntu and Windows, three repetitions.

## Storage safety requirements
- User chooses the library quota and storage location.
- Show used, total, reserved and remaining space; warn before full.
- Never auto-delete, overwrite, or silently prune. At quota exhaustion, block cooperating writes and show review actions.
- User explicitly selects what to delete, export, archive, or move. Pinned/protected items require explicit unprotect/confirmation.
- Keep active conversations, deleted-conversation archive, and recovery backups as distinct storage categories.
- Validate destination capacity and verify copies before deleting originals or switching storage roots.
- Archive copy failure blocks deletion unless user explicitly chooses deletion without a backup.

## Remaining P208.5 work
Persistent quota settings, Settings UI, store enforcement, category-aware usage, archive/restore integration, safe migration, and explicit cleanup review UI are not complete.

# BATMAN 1.0 — project status through P208.4

## Integrated and active
- Latest mainline merge: P173 / PR #188.
- P174–P199: interface/accessibility stack.
- P200–P207: interactive conversation sessions.
- P208 / PR #228: local JSON store adapter.
- P208.1 / PR #230: strict snapshot validation.
- P208.2 / PR #233: automatic persistence and restart restoration.
- P208.3 / PR #234: backup/recovery and recovery warning, stacked on P208.2.
- P208.4 / PR #236: transactional profile deletion, privacy-safe transcript clear, and active-turn deletion guard; branch `qa/p208-4-transactional-profile-delete-v2`, stacked on P208.3. Exact-head CI pending.

## Persistence status
- Conversations are automatically persisted by the session registry and restored when the hub initializes.
- Each assistant has a separate local snapshot and last-known-good backup.
- Valid primary snapshots take precedence; damaged primaries may recover from validated backups with an explicit UI warning.
- Explicit clear/delete updates both copies. P208.4 adds durable `.json.deleted` and `.json.clearing` barriers so interrupted operations cannot restore stale transcripts; GUI deletion is blocked during an active provider turn.
- Both copies invalid: fail closed.
- Unreadable or dangling privacy markers: fail closed.
- Marker guarantees cover application recovery, not encryption or physical disk erasure.
- Files remain plaintext local JSON; no cloud synchronization or encryption.
- Manual Windows restart/recovery acceptance is not complete.

## Next acceptance
Exact-head Ubuntu/Windows CI, then manual Windows close/relaunch/reopen/continue and corruption recovery acceptance. No claim of completed device testing.

---
# BATMAN 1.0 — project status through P208.2

## Integrated and active
- Latest mainline merge: P173 / PR #188.
- P174–P199: interface/accessibility stack.
- P200–P207: interactive conversation sessions.
- P208 / PR #228: local JSON store adapter.
- P208.1 / PR #230: strict snapshot validation.
- P208.2: automatic persistence and restart restoration; branch `qa/p208-2-automatic-session-persistence`, stacked on P208.1. Exact-head CI pending.

## Persistence status
- The app's conversation hub now constructs the registry with the local store and known profile IDs.
- Saved sessions are loaded when the hub initializes.
- All registry mutations persist the owning profile snapshot.
- Failed writes roll back the in-memory mutation.
- Local JSON remains plaintext; owner-device restart acceptance is not yet complete.

## Next acceptance
Exact-head Ubuntu/Windows CI, then manual Windows close/relaunch/reopen/continue acceptance. No claim of completed device testing.
# BATMAN 1.0 — verified project status (22 December 2026)

## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: `3897e717cb3512d610367d952af8e246619622f3`.
- Current main ref: `f3d4e08e668efb025b3884c23f9bf7355248a785`; final commit is a documentation cleanup, not a feature patch.

## Active development
- P174–P199: ordered interface/accessibility stack.
- P200–P207: interactive conversation/session stack.
- P208 / PR #228: opt-in local session store; Ubuntu/Windows exact-head runs queued.
- P208.1 / PR #230: strict snapshot validation follow-up; Ubuntu/Windows exact-head runs queued.
- PR #231: documentation-only P209–P230 post-engine backlog reconciliation.

## Product and acceptance boundaries
- The 200-patch plan covers the complete product, not only the UI. Patches beyond P200 extend the roadmap; they do not redefine the original scope.
- The interface is not declared complete. There is no fixed UI-only patch count in the approved plan; P174–P199 is the current ordered accessibility tranche, not a completion certificate.
- Windows/Linux GUI, screen-reader, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- P208/P208.1 persistence is opt-in and plaintext; startup restore is not implemented.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Integrated baseline
- Mainline latest merged patch: P173 / PR #188, merge `3897e717cb3512d610367d952af8e246619622f3`.
- Main currently points to `f3d4e08e668efb025b3884c23f9bf7355248a785`; the latest commit removes an accidentally published unmerged P203 handoff. It does not integrate the later PR stack.
- P174–P199 remain an ordered interface/accessibility stack; P200–P207 are the interactive-conversation stack.
- P208 / PR #228 is open on its P207-based branch; exact-head Ubuntu/Windows CI is pending.
- P208.1 / PR #230 is stacked on P208 and hardens session snapshot validation. Exact-head CI is pending.

## Acceptance and safety boundaries
- P208/P208.1 storage remains opt-in, local and plaintext; no automatic startup restore is enabled.
- Windows/Linux GUI, screen-reader, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: 3897e717cb3512d610367d952af8e246619622f3.
- P173 exact-head validation: 34/34 workflows passed.
- P172 exact-head validation: 54/54 workflows passed.

## Active development
- P174–P181: PRs #189–#196; P182–P186: PRs #197–#201.
- P187: PR #202, keyboard accessibility for icon actions, routines, tasks and app tiles.
- P188: PR #203, first-run setup accessibility; exact-head CI pending.
- P189: content, quiz, camera/video and runtime recovery accessibility; stacked on P188.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue source and automated-test development while owner-device sessions are deferred.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- The interface is not declared complete. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: 3897e717cb3512d610367d952af8e246619622f3.
- P173 exact-head validation: 34/34 workflows passed.
- P172 exact-head validation: 54/54 workflows passed.

## Active development
- P174–P181: PRs #189–#196.
- P182–P186: PRs #197–#201.
- P187: PR #202, keyboard accessibility for icon actions, routines, tasks and app tiles.
- P188: first-run setup accessibility, stacked on P187; exact-head CI pending.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue source and automated-test development while owner-device sessions are deferred.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- The interface is not declared complete. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: `3897e717cb3512d610367d952af8e246619622f3`.
- P173 exact-head validation: 34/34 workflows passed.
- P172 exact-head validation: 54/54 workflows passed.

## Active development
- P174–P181: PRs #189–#196 in dependency order.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: assistant HUD status accessibility.
- P185 / PR #200: painted HUD metric/status accessibility.
- P186 / PR #201: file-drop and camera-preview accessibility.
- P187: keyboard operation and accessible state for action, routine, task and app-tile widgets.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue source and automated-test development while owner-device sessions are deferred.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- The interface is not declared complete. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---



## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: `3897e717cb3512d610367d952af8e246619622f3`.
- P173 exact-head validation: 34/34 workflows passed.
- P172 exact-head validation: 54/54 workflows passed.

## Active development
- P174–P181: PRs #189–#196 in dependency order.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: assistant HUD status accessibility.
- P185 / PR #200: painted HUD metric/status accessibility.
- P186: file-drop and camera-preview accessibility, including keyboard activation.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue source and automated-test development while owner-device sessions are deferred.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- The interface is not declared complete. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---



## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: `3897e717cb3512d610367d952af8e246619622f3`.
- P173 exact-head validation: 34/34 workflows passed.
- P172 exact-head validation: 54/54 workflows passed.

## Active development
- P174–P181: PRs #189–#196 in dependency order.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: assistant HUD status accessibility.
- P185: painted HUD metric/status accessibility on its scoped branch.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue source and automated-test development while owner-device sessions are deferred.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- The interface is not declared complete. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---



## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: `3897e717cb3512d610367d952af8e246619622f3`.
- P173 exact-head validation: 34/34 workflows passed.
- P172 exact-head validation: 54/54 workflows passed.

## Active development
- P174–P181: PRs #189–#196 in dependency order.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184: assistant HUD status accessibility, stacked on P183.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue source and automated-test development while owner-device sessions are deferred.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- The interface is not declared complete. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---



## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: `3897e717cb3512d610367d952af8e246619622f3`.
- P173 exact-head validation: 34/34 workflows passed.
- P172 exact-head validation: 54/54 workflows passed.

## Active development
- P174–P181: PRs #189–#196 in dependency order.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected, dedicated CI queued.
- P183: lock-screen accessibility on `qa/p183-lock-screen-accessibility`, stacked on P182.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue source and automated-test development while owner-device sessions are deferred.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- The interface is not declared complete. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

 (22 December 2026)

## Mainline
- Latest merged patch: P173 / PR #188.
- Merge commit: `3897e717cb3512d610367d952af8e246619622f3`.
- P173 exact-head validation: 34/34 workflows passed.
- P172 exact-head validation: 54/54 workflows passed.

## Active development
- P174 / PR #189: audio device panel accessibility; corrected metadata ownership and exact-head checks pending.
- P175 / PR #190: Persona/profile dialog accessibility; Qt runtime dependencies included in CI.
- P176 / PR #191: Customize Assistant accessibility and keyboard hue wheel.
- P177 / PR #192: Plugin Manager accessibility and state-aware toggles.
- P178 / PR #193: permission and confirmation UI accessibility.
- P179 / PR #194: memory viewer accessibility.
- P180 / PR #195: clipboard quick actions accessibility.
- P181 / PR #196: schema-driven Plugin Settings accessibility.
- P182: remote phone pairing accessibility.

## Whole-product scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue source and automated-test development without waiting for owner-device sessions.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM visual checks remain deferred and separate from CI.
- The interface is not yet declared complete. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — current verified status (22 December 2026)

## Mainline
- Latest merged patch: P168
- Merge commit: `d6a8a910008dbd960d0b5a35fe94bd788936b65d` (PR #179).
- Exact-head PR validation: 53/53 workflows completed successfully, zero failures.

## Active work
- P169 branch: `qa/p169-audio-reconnect-feedback`.
- Protects Qt audio-device/provider apply handlers from reconnect callback exceptions and avoids claiming reconnection before the runtime accepts the request.
- Focused tests and Ubuntu/Windows three-repeat workflow are committed; exact-head CI pending.

## Acceptance boundaries
- Persona, Avatar and assistant identity remain independent.
- Manual Windows GUI, physical audio, Android pairing and browser/WebGL/VRM quality remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Next
1. Complete P169 exact-head checks.
2. Merge only after all required checks pass.
3. Continue source/test-backed interface work.

---

# BATMAN 1.0 — current verified status (22 December 2026)

## Mainline
- Latest merged patch: P167
- Main commit: `e0e8c1e260623b41373f64a69795435c21144d09`.
- P167 passed 49 exact-head workflows, including the Windows portable build and three clean `BATMAN.exe` launches. One unrelated workflow was cancelled; no failures remained.

## Active work
- P168 PR #179 is based directly on main. It consolidates Customize partial-save errors, suppresses success logs on partial outcomes, catches unexpected profile- and voice-store exceptions, and defers accent persistence when voice saving fails so Cancel rollback remains consistent. Its ten-file diff is P168-only; exact-head checks pending.

## Acceptance boundaries
- Persona, Avatar and assistant identity remain independent.
- Profile edits remain restart-to-apply.
- Manual Windows GUI acceptance, physical audio, Android pairing and browser/WebGL/VRM quality remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Next
1. Complete and validate P168 on its exact main-based head.
2. Merge P168 only after all required checks pass.
3. Continue source/test-backed interface work.

---

# BATMAN 1.0 — current verified status (22 December 2026)

## Mainline
- Latest merged patch: P166
- Main commit: `0a3d46f4620792e64cdca1183226e79181e3eb0`.
- P166 passed 58/58 exact-head workflows, including A03 Windows portable build and three clean `BATMAN.exe` launches.

## Active work
- P167 PR #178 is based directly on main. At last exact-head check: 15 workflow successes, 11 in progress, 23 queued, one unrelated cancelled, no failures. Focused Ubuntu passed; focused Windows pending. A P106 Windows retry passed and Ubuntu retry was queued.
- P168 PR #179 is stacked on P167. It combines voice and general-config save errors into one partial-save warning and suppresses success logs when any setting fails; accent persistence is deferred when voice save fails to preserve Cancel rollback consistency. Dedicated tests/workflow added; exact-head CI pending.

## Acceptance boundaries
- Persona, Avatar and assistant identity remain independent.
- Profile edits remain restart-to-apply.
- Manual Windows GUI acceptance, physical audio, Android pairing and browser/WebGL/VRM quality remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Next
1. Complete and merge P167 after all required exact-head checks succeed.
2. Retarget and validate P168 on main.
3. Continue source/test-backed interface work.

---

# BATMAN 1.0 — current verified status (22 December 2026)

## Mainline
- Latest merged patch: P166
- Main commit: `0a3d46f4620792e64cdca1183226e79181e3eb0`.
- P166 passed 58/58 exact-head workflows, including A03 portable package build and three clean `BATMAN.exe` launches.

## Active work
- P167 PR #178 is based directly on main. It keeps Customize open when voice or user-name/UI-accent persistence fails after profile persistence, and shows explicit partial-save warnings. Focused tests passed on Ubuntu/Windows before rebase; new exact-head checks are pending.
- P106 compatibility run on the P167 PR exposed a temporary-directory cleanup race in an existing permissions test. This is a test-lifecycle flake, not evidence of a P167 product-code failure; rerun after Windows job completes.

## Acceptance boundaries
- Persona, Avatar and assistant identity remain independent.
- Profile edits remain restart-to-apply.
- Manual Windows GUI acceptance, physical audio, Android pairing and browser/WebGL/VRM quality remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Next
1. Finish P167 exact-head checks and rerun the flaky P106 compatibility job.
2. Merge P167 only after success.
3. Continue source/test-backed interface work.

---

# BATMAN 1.0 — current verified status (22 December 2026)

## Mainline
- Latest merged patch: P165
- Main commit: `386a376498ec685f891530a70607a02c93f8bd88`.

## Active work
- P166 PR #177: exact head `bc464188295e8325bbc9ac816b50a58c7e6cb407`; focused Ubuntu/Windows workflow passed. 57/58 associated workflows succeeded; the remaining A03 Windows x64 portable Alpha workflow is still running. The P103 Windows retry passed after a transient temporary-directory cleanup race; no current failures.
- P167: branch `qa/p167-customize-partial-save-recovery`, stacked on P166. Handles failed voice and general config persistence after profile save, retaining the Customize form and showing explicit partial-save warnings. Tests/workflow/handoff committed; CI pending.

## Acceptance boundaries
- Persona, Avatar and assistant identity remain independent.
- Profile edits remain restart-to-apply.
- Manual Windows GUI acceptance, physical audio, Android pairing and browser/WebGL/VRM quality remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Next
1. Complete P166 exact-head checks and merge only after success.
2. Retarget and validate P167 on main.
3. Continue source/test-backed interface work.

---

# BATMAN 1.0 — verified status (22 December 2026)

## Mainline
- Latest merged patch: P165
- Main commit: `386a376498ec685f891530a70607a02c93f8bd88`
- P164 passed 49/49 exact-head GitHub Actions workflows.
- P165 passed 25/25 exact-head GitHub Actions workflows.

## Active work
- P166 PR #177: branch `qa/p166-customize-validation-recovery`, head `88458bcb5f238727d9f6fa9ffe3e3c7fb001f9c1`, based on main. Retains Customize fields after rejected profile saves; adds source-level UI regression tests and Ubuntu/Windows workflow. Focused P166 workflow passed on both platforms; broader exact-head compatibility workflows remain in progress.

## Interface acceptance
- Persona, Avatar and assistant identity remain independent.
- Profile edits remain restart-to-apply.
- Multiple independent desktop conversations/live identity switching are not claimed.
- User-facing end-to-end acceptance remains incomplete. Windows owner-device, Android pairing, physical audio and browser/WebGL/VRM acceptance remain separate.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Next
1. Complete P166 exact-head checks and merge only after required workflows pass.
2. Perform manual Windows GUI acceptance.
3. Continue interface work from verified source/test gaps.

---

# BATMAN 1.0 — verified status (22 December 2026)

## Mainline
- Latest merged patch: P164
- Main commit: `2df79340707655737df84f2a38d618a735f716ad`
- P164 passed 49/49 exact-head GitHub Actions workflows before merge.

## Active work
- P165 PR #176: branch `qa/p165-profile-registry-name-invariant`, head `1a3ba390ddb7f424626c935194fce7416535510c`, now based on main. Implements registry-boundary duplicate-name prevention. Focused CI passed on prior base; retargeted exact-head CI pending.
- P166: branch `qa/p166-customize-validation-recovery`, stacked on P165. Retains Customize fields after rejected profile saves; adds source-level UI regression tests and Ubuntu/Windows workflow. CI pending.

## Interface acceptance
- Persona, Avatar and assistant identity remain independent.
- Profile edits remain restart-to-apply.
- Multiple independent desktop conversations/live identity switching are not claimed.
- User-facing end-to-end acceptance remains incomplete. Windows owner-device, Android pairing, physical audio and browser/WebGL/VRM acceptance remain separate.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Next
1. Complete P165 exact-head checks and merge.
2. Retarget P166 onto main and complete exact-head checks.
3. Continue interface work from verified source/test gaps.

---

# BATMAN 1.0 — current verified status

Date: 22 December 2026

## Mainline
- Branch: `main`
- Commit: `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`
- Latest merged patch: P163

## Active development
- P164: PR #175, branch `qa/p164-profile-edit-name-uniqueness`, head `2a6367a42ae6933a59383825216792b7d88577b5`. Dedicated P164 workflow passed; broader compatibility workflows were still in progress at audit time.
- P165: branch `qa/p165-profile-registry-name-invariant`, based on the P164 head. Registry writes now reject case-insensitive duplicate display names before file replacement; three regression tests and an Ubuntu/Windows workflow were added. Exact-head CI pending.
- Required dependency order: P164 → P165.

## Interface and acceptance
- Assistant identity, Persona and Avatar remain separate.
- Profile changes remain restart-to-apply; no live desktop identity switching or multiple independent desktop chat sessions are claimed.
- Multi-recipient delegation does not imply shared memory, shared conversation or automatic result forwarding.
- The approved roadmap is 200 patches; no fixed interface-only patch count is verified.
- End-to-end interface acceptance is incomplete. Owner-device Windows installation, physical audio, Android pairing and browser/WebGL/VRM visual quality remain separate acceptance checks.
- Autonomous Self-Development Engine remains deferred until the interface is complete and accepted.

## Next
1. Finish P164 exact-head compatibility checks and merge only after all required workflows pass.
2. Retarget P165 to the merged P164 mainline and complete Ubuntu/Windows CI.
3. Continue source/test-backed interface work; preserve device acceptance boundaries.

---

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


## P208.23 active candidate (22 December 2026)
- Branch: `qa/p208-23-recovery-activation-rollback-guard`, stacked on P208.22 / PR #255.
- Adds a second source SHA-256/inventory verification immediately after the storage-settings switch. Race-time source changes trigger rollback to the original root.
- If rollback cannot be persisted, the system retains both folders and the recovery journal and raises an explicit manual-review error.
- Exact-head Ubuntu/Windows CI pending. Manual Windows GUI/external-drive acceptance remains outstanding. No test success claimed.


# P208.30 active implementation — 23 December 2026
- Branch `qa/p208-30-unified-storage-inventory`, stacked on P208.29 / PR #262 at `f645562f8bc537540a790171756574336c4f7c86`.
- Read-only cross-root aggregation is implemented in `app/core/unified_storage_inventory.py` with explicit incomplete/unavailable reporting and no mutation.
- Focused tests and Ubuntu workflow are committed; exact-head CI pending. Do not claim validation until the workflow completes.
- P208.27's failed trigger audit was traced to a false positive: its substring test matched the literal `  push:` inside its own Python check. The check now matches only a standalone top-level YAML line on the P208.27 branch; the dependent stack still needs exact-head validation.

- P208.27 corrected exact-head audit now passes (run `51183381798`); all 24 associated P106/P133–P156/P208.27 workflow runs completed successfully on the corrected SHA. Earlier failed/cancelled attempts are historical.


## P208.31 — task persistence audit (23 December 2026)
- Added a source-backed audit of TaskHistoryStore and TaskStore persistence, default retention and inventory boundaries.
- Task history SQLite is metadata-only; TaskStore stores task JSON, turns and workdirs beneath a caller-provided root. Their paths must be registered separately and without double counting.
- Existing automatic retention (500 task-history records by default; 100 finished TaskStore records) is not quota-triggered cleanup, but needs explicit product-policy review before claiming task artifacts are fully user-controlled.
- Constructor sites remain untraced. No application code, quota behavior or retention behavior changed. Documentation-only audit; no tests run.

- Follow-up traced the desktop runtime paths: task workspace `app/memory/tasks`, reports `app/reports`, and task-history DB `data("memory", "task_history.sqlite3")`. The DB is a sibling file, so the memory parent must not be registered as a root overlapping the task directory.

## P208.32 — safe file inventory (23 December 2026)
- Implemented read-only file-root measurement, including SQLite database and WAL/SHM/journal sidecars, with fail-closed symlink/type/parent checks.
- Added focused tests and Ubuntu workflow; exact-head validation pending. No writer integration, quota admission or automatic cleanup is introduced.
- See `handoff/P208.32.md`.

- Initial P208.32 exact-head Ubuntu run `51190200843` passed on its implementation head. A subsequent handoff evidence commit requires final-head revalidation; no final-head pass claimed yet.

## P208.49 — assistant memory export (23 December 2026)
- Added a verified local JSON export service for one selected assistant profile. It validates UTF-8 JSON object content, rejects symlink path components and unsafe source types, refuses existing destinations, atomically publishes the copy, and verifies SHA-256.
- Added a read-only profile memory path resolver so selecting an export source does not initiate legacy migration.
- Added an EXPORT MEMORY JSON action to the assistant memory viewer with a destination picker and explicit local-only / source-preserved confirmation.
- Added nine focused service regressions and extended the inherited assistant-memory workflow to compile the app/tests and run P208.49 plus the preceding memory/storage suites.
- P208.48 exact-head CI remains queued at last inspection; P208.49 exact-head CI is not yet available until its PR is opened. No tests are claimed as passed.

## P208.50 — assistant memory review and manual deletion (23 December 2026)
- Added a strict review snapshot that reads the selected profile memory without migrating the memory file or writing the profile registry. Corrupt JSON, non-object roots, malformed categories, and malformed session history block edits instead of silently displaying an empty store.
- Added profile-scoped, fingerprint-checked deletion for one selected fact or one selected session summary. A stale view is rejected; unrelated categories and session entries are preserved.
- Extended MemoryOverlay to show all session summaries alongside facts, ask for explicit confirmation before each deletion, and refresh safely after the operation.
- Escaped saved keys and values before rendering rich-text labels to prevent stored content from being interpreted as UI markup.
- Added twelve focused memory-review regressions and extended the inherited P208.47 workflow to compile app/tests and run P208.50 before P208.49 and the previous storage suites.
- P208.49 exact-head CI run 51280712399 passed on commit c7d36e5. P208.50 exact-head CI run 51281946019 passed on head 4b87f9b65d77a015e90bf62ec32a527d16d307f0 (compile and assistant-memory-storage job). Desktop/owner-device acceptance remains outstanding.


## P208.51 — per-assistant memory quota (23 December 2026)
- Added `app/core/assistant_memory_quota.py`: a versioned, validated, atomic settings store outside memory roots, with independent quota values per assistant profile and a 10 MiB default.
- The service reports exact measured bytes, quota, remaining capacity, warning threshold and full state without creating settings or memory files during a read.
- Integrated quota admission into `memory_manager.save_memory`, covering fact updates, session summaries and explicit deletes that persist a smaller file. Admission reserves only net growth; a rejected write preserves the original file. Shrinking a file remains allowed when usage is already above a lowered quota.
- MemoryOverlay now displays usage/quota/remaining space and offers a per-assistant MB quota editor. Changing a quota never trims or deletes existing data.
- Added seventeen focused tests for default read-only behavior, per-profile and legacy-store isolation for both reads and writes, complete profile-root accounting, memory/settings file and parent-directory symlink rejection, warning/usage reporting, exact boundary, over-quota rejection, quota reduction, manual shrink, corrupt settings and session writes.
- Extended the inherited Ubuntu workflow to compile the app/tests and run P208.51 before P208.50 and earlier memory/storage regressions. Exact-head CI is pending; no local or Windows acceptance is claimed.
- Branch: `qa/p208-51-assistant-memory-quota`, stacked on `qa/p208-50-assistant-memory-review` / PR #286.


## P208.52 — unified storage audit summary
- Added `app/core/storage_review_audit.py` to assemble configured Library roots and source-verified task, assistant-config/Persona/avatar, and memory roots into one inventory.
- The existing `UnifiedStorageInventoryService` performs the global overlap check before scanning. If roots overlap or cannot be resolved, the dialog refuses to show a combined total.
- Manage Storage now renders a single inventory snapshot: complete total only when every root is measurable; otherwise a clearly labeled partial total with unavailable roots named.
- Each root distinguishes a configured quota value from usage-only measurement. No usage-only root is presented as quota-enforced, and the aggregate is explicitly not a shared quota.
- Added six P208.52 regression tests and extended the inherited Ubuntu memory/storage workflow. Exact-head CI pending; no desktop acceptance claimed.
- Branch: `qa/p208-52-unified-storage-audit-summary`, stacked on P208.51 / PR #287.

- Archive and Backups retain the existing fallback to the configured Conversations quota when their own quota setting is absent; the audit labels this inheritance explicitly.


## P208.80 — recovery review readiness (23 December 2026)
- Fixed the review dead-end where the archive store remained lazily uninitialized: after Conversations has initialized its session registry/store, opening the removal review now initializes the configured archive store before building the initial evidence inventory.
- If archive setup is missing, the review remains read-only and displays an explicit reason instead of exposing an unexplained disabled action.
- Added a live recovery-availability status label with distinct guidance for missing session stores, unverified archive evidence, eligible retry, and manual-review blocks.
- Connected both mouse cell clicks and current-cell changes so keyboard row navigation updates the retry action state.
- The retry action remains disabled by default and can only enable after verified archive evidence and the existing fail-closed preflight; the confirmation still defaults to No and the fresh inventory/fingerprint check remains mandatory.
- Corrected the inherited Windows lifecycle regression assertion to match the actual fail-closed descriptor-safe rmtree support error. No cleanup policy was weakened.
- Added six P208.80 source/wiring regressions and a new Ubuntu/Windows Python 3.12 workflow running P208.74–P208.80 plus the legacy lifecycle suite.
- Branch: qa/p208-80-recovery-review-readiness, stacked on P208.79 / PR #315. Exact-head CI pending; no interactive Qt or owner-device acceptance claimed.


## User-facing interface acceptance snapshot — 23 December 2026

- **Persona Library:** real `PersonaLibraryDialog` plus persistent `persona_library` store, built-in preset catalog, search, create/edit/import/delete, linked-profile references and explicit detach behavior are present. The UI text explicitly separates Persona behavior from avatar, voice, identity and memory. Relevant tests include P067, P072, P089–P098, P175, P194–P196 and P208.55/P208.66.
- **Avatar Studio:** real `AvatarCreatorDialog`, per-assistant VRM model store, profile selection, import/restore/archive lifecycle, HUD preview and motion state are present. P208.56/P208.57 workflows passed Ubuntu/Windows. However, the P208.57 run skipped nine Avatar Creator Qt dialog tests because PyQt6 was not installed in that workflow. Owner-device/WebEngine/VRM visual acceptance remains unverified.
- **Assistant conversations:** P208.83 passed Ubuntu/Windows with concurrent JARVIS/EDITH windows and a deterministic fake provider. This is not proof of simultaneous live external-model sessions or full MainWindow startup.
- **OS permissions:** P208.84–P208.86 establish policy, approval UI and persistent grant management, but no file/folder/browser/phone-app adapter is connected yet.
- **Patch count:** repository docs do not define a fixed interface-only patch count. P001–P200 are whole-product patches; P200 is not a UI completion certificate. Current overall continuation is P208.86 and the interface is not declared complete or user-accepted. The Autonomous Self-Development Engine remains blocked.
- Resource approval prompts now automatically expire after 90 seconds, deny the pending action and hide/advance the queue; timer cleanup is tested.
- P208.86 CI has been expanded to install PyQt6 and rerun Persona Library/Avatar Studio UI and archive integration suites; the older P208.57 nine skipped UI tests are now included in the new exact-head run. PyQt6-WebEngine and owner-device visual acceptance remain separate.\n
- Persistent resource grant parsing also rejects non-canonical stored identities and stale/malformed profile rows; corrupt records are preserved and fail closed rather than being silently discarded during later grant/revoke operations.


## P208.87 integration preflight finding — verified source audit
- `core.action_loader._CTX_KEYS` currently has only `player/speak/response/session_memory`.
- `main.py` action dispatch passes only `{"player": self.ui}`; plugin dispatch passes only `player` and `session_memory=None`. No trusted assistant `profile_id` reaches handlers.
- Trusted process identity is available from cached `core.runtime_identity.runtime_profile().id`.
- Therefore P208.87 must propagate runtime-owned profile identity through action and plugin dispatch before P208.88 can connect file read/folder list. Never use model-supplied profile IDs. Independent assistant conversation windows remain text-only and do not inherit desktop tools.

- An earlier working note claimed P191-P208 were "empty" (nothing to merge). That was
  wrong. The claim came from a damaged local clone (a shallow fetch plus a corrupt pack)
  that made the patch comparison under-count. Verified against the GitHub API and a
  fresh full clone: `tests/test_p190_task_history_accessibility.py` was the last P19x
  test on main, and every P191-P208 test file was genuinely absent.
- P191-P208 are real work and are now on main through the integration merge `db8e1ac`:
  the interface, accessibility and session line plus the storage, lock and permission
  line, with the Avatar Studio live hologram and detail sliders preserved.
- Method rule that follows from it: never judge a branch by a clone that has been
  shallow-fetched or repacked under memory pressure. Re-clone fully and compare with
  `git cherry` before reporting that a branch carries no work.

## Correction log — 2026-12-27 (patch-number reuse)

- `HANDOFF.md` reserves P127-P129 for "camera hand tracking and air gestures": P127
  opt-in webcam hand landmarks with local processing and a camera-active indicator,
  P128 a bounded air-gesture vocabulary with debounce and visible feedback, P129
  per-assistant response profiles over one shared tracker.
- The P127, P128 and P129 commits that actually landed on main are viseme and
  speech-state work (`P127: rebase viseme interruption reset`, `P128: rebase late
  viseme frame guard`, `P129: rebase speech-state viseme cleanup`). No hand-tracking
  or gesture-classification code exists in `app/`; the MediaPipe usage in
  `app/core/avatar.py` and `app/core/avatar_mesh.py` builds avatar landmark rings, not
  hand tracking.
- So the air-gesture plan was written, its numbers were reused for a different feature,
  and the gesture work was never implemented or renumbered. Air gestures need their own
  patch numbers and their own handoff before any claim of progress.
- Camera support itself is real and separate: `app/core/cameras.py` lists cameras by
  name, keeps the user's choice, opens the device through both Windows camera APIs and
  detects whether a camera is actually filming.

## Reference document — owner specification (2026-12-27)

- The owner supplied the full Arabic specification and avatar guide. It is now the
  reference for progress, not the 208-patch list: `docs/BATMAN-1.0-Specification-AR-2026-12-27.pdf`.
- Every requirement in it is mapped to the code in `docs/REQUIREMENTS-MATRIX.md`:
  194 requirement rows — 38 implemented, 82 partial, 64 not started, 10 governance.
- Where the specification and the patch list disagree, the specification decides. A
  requirement that exists only in the patch list still counts.
## Approved Freefall integration stream (23 December 2026)
- User approved integrating Freefall as a Computer Use backend within BATMAN's patch roadmap, not as a separate project.
- Reserved P231–P240 while preserving P209–P230. Plan covers provider/MCP adapter, Dry-run, BATMAN permission broker, app-scoped Background, task recovery, UI, multi-assistant conflicts, deferred Drive consent and Windows acceptance.
- BATMAN remains authoritative for permissions and privacy. No live Freefall execution or Windows acceptance is claimed. See `handoff/FREEFALL-PATCH-ROADMAP.md`.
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
