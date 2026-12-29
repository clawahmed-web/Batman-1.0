## P208.87 handoff — 23 December 2026
P208.87 propagates the immutable runtime-owned assistant profile ID to action and plugin handlers. The value comes only from `runtime_profile().id`; invalid identity fails closed. Legacy handlers remain compatible through signature introspection. Main Live dispatch, plugin dispatch and plugin-orchestrated tool dispatch all carry the same profile ID. No OS adapter is connected. Ten focused tests and Ubuntu/Windows CI are added; local tests were not run and exact-head CI is pending. P208.88 remains gated on passing CI. See `handoff/P208.87-trusted-action-profile-context.md`.

## P208.86 handoff — 23 December 2026
P208.86 adds a separate OS-resource permission manager overlay and Quick Drawer entry, not the P030 data-sharing manager. It lists persistent exact-resource grants and provides per-grant revoke. One-time approvals are ephemeral and excluded. Invalid/stale store rows now fail closed and are preserved. No OS adapter is connected. CI pending. See handoff/P208.86-resource-permission-manager.md.

## P208.85 handoff — 23 December 2026
P208.85 adds a distinct OS-resource permission request broker and accessible UI banner. It is not P030 cross-assistant consent or core.confirm. The broker uses exact request IDs, FIFO display, expiry, cancellation, stale-ID protection, default-deny without UI and execution-time re-authorization. Persistent approval is restricted to exact-resource read/list. No resource adapters are connected yet. CI pending. See handoff/P208.85-resource-permission-ui.md.

## P208.84 handoff — 23 December 2026
P208.84 adds the separate default-deny OS-resource capability policy. Existing P030 permissions are cross-assistant data-sharing consent, P031 AgentHub explicitly does not grant OS permissions, core.confirm is generic irreversible-action confirmation, and file_controller's home-root check is not per-assistant consent. The new manager scopes grants by profile/resource/operation/exact identity; persistent access is read/list only, while mutations, links and app launches require one-time approval. Corrupt persistence fails closed; audit excludes resource identifiers. No adapters or UI are connected yet. See handoff/P208.84-resource-capability-policy.md. Exact code/test commit `8b2bb44ce8b5a66157a6633ccc35890376db740a` passed Ubuntu and Windows in run 51374861192: compileall and 43 tests per platform (12 P208.84, 15 P030, 6 P031, 4 P178, 6 P197).

## P208.83 handoff — 23 December 2026
P208.83 tests the production conversation-window opening method and real modeless Qt dialogs with real profile-scoped stores. A deterministic fake provider proves JARVIS and EDITH sends overlap, share one lazy provider service, preserve separate transcripts, reuse existing windows, and reject sends from a deleted session. Conversation-window test commit `21126373f4e92bc04ff883b8e365182e1c2a3eca` and expanded workflow commit `e00bd62aaf8b76ce7e6094add3752017ece18f59` passed run 51370784002. Expanded GitHub Actions run [51370784002](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51370784002) passed on Ubuntu and Windows: 95 tests per platform across P208.83 (1), P208.82 (3), P202 (13), P206 (3), P208.1 (11), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16); compileall passed. The initial attempt exposed a test assertion bug; corrected commit passed. No live model, full MainWindow startup or owner-device acceptance is claimed. Upstream integration risk: P208.1 / PR #230 still reports `mergeable=false` against P208 / PR #228 despite its P202/P206 test fixes and passing CI. It is five commits behind the parent branch; no force-push or merge was performed. Reconcile this history before integrating the full stack.
See handoff/P208.83-parallel-assistant-conversations.md.

## P208.82 handoff — 23 December 2026
P208.82 exercises the real `MainWindow._open_assistant_conversations` path with the actual Qt hub, local settings/quota/session store/registry and temporary roots. Tests persistence/reload, JARVIS/EDITH profile isolation, lazy provider construction, corrupt-settings fail-closed behavior and first-run cancellation without default-root creation. Corrected implementation/workflow head `5a26d5a0fb476bf781fdcae8f6c57bfac3e38094` passed Ubuntu/Windows in run 51365381640: P208.82 (3), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16) tests per platform, plus compileall. The first attempt exposed a missing CI-only psutil dependency; it was added and the corrected run passed. This does not claim full `MainWindow.__init__`, live provider, physical desktop or owner-device acceptance. See handoff/P208.82-conversations-temp-root-integration.md.

## P208.81 handoff — 23 December 2026
P208.81 adds a real PyQt6 offscreen harness around the production profile-removal review method. It tests keyboard selection and missing-store gating, No-default cancellation, confirmed retry and fresh inventory scan, stale journal fingerprint rejection, and the empty state. All config/avatar paths are redirected to per-test temporary roots; lifecycle mutation is controlled. Ubuntu/Windows Python 3.12 CI also runs P208.80/P208.79/P208.77/P208.71/P208.10 regressions. Exact-head commit `50327503e85eb4d707bbc61b1e5b477bb16cbd29` passed Ubuntu/Windows push run 51363885792 and PR run 51363896326; the inherited P208.58–P208.69 workflow passed both platforms in run 51363896957. All five P208.81 Qt tests passed on each OS. Windows correctly skipped the P208.77 capability-dependent recursive-cleanup test because descriptor-safe `shutil.rmtree` is unavailable; fail-closed retention coverage passed. No full application startup or owner-device acceptance is claimed. See handoff/P208.81-recovery-review-qt-harness.md. See handoff/P208.81-recovery-review-qt-harness.md.

## P208.79 handoff — 23 December 2026
P208.79 adds a No-by-default, explicit recovery confirmation for eligible pending-removal records. The UI rebuilds stores and re-scans inventory after confirmation; a canonical journal fingerprint and archive evidence snapshot prevent stale-row actions. The lifecycle service verifies the fingerprint before cleanup. Failures retain the journal; success refreshes the review. Preflight, lifecycle and GUI regressions plus Ubuntu/Windows CI added; exact-head results pending. See handoff/P208.79-confirmed-recovery-retry.md.

## P208.78 handoff — 23 December 2026
P208.78 adds read-only, platform-aware next-step guidance to pending profile-removal review. It distinguishes guarded retry on a capable runtime, retention/retry elsewhere, finalization of an already-missing quarantine, and manual review. Uninspected or incomplete archive evidence blocks retry guidance. The UI performs no mutation. Seven classifier tests, UI regressions and Ubuntu/Windows Python 3.12 CI added; exact-head results pending. See handoff/P208.78-recovery-review-guidance.md.

## P208.77 handoff — 23 December 2026
P208.77 validates recovery retry semantics after P208.76's platform capability gate. Tests cover repeated unsupported-platform attempts preserving journal/quarantine, transient cleanup errors retaining evidence, missing quarantine allowing committed recovery completion, and idempotent retry on platforms advertising descriptor-safe rmtree. Ubuntu/Windows Python 3.12 CI added; exact-head checks pending. No local or owner-device success claimed. See handoff/P208.77-recovery-retry-contract.md.

## P208.76 handoff — 23 December 2026
P208.76 gates recursive `_remove_path` deletion on `shutil.rmtree.avoids_symlink_attacks`; platforms without descriptor-safe recursive deletion fail closed and preserve recovery evidence. Regular-file and symlink entries are unlinked individually; special entries are rejected. Four focused tests and Ubuntu/Windows Python 3.12 CI added. Windows may intentionally leave cleanup pending if its runtime does not advertise the capability. Exact-head CI pending; no owner-device test claimed. See handoff/P208.76-platform-safe-cleanup.md.

## P208.75 handoff — 23 December 2026
P208.75 introduces shared core.path_safety helpers and hardens recover_pending_cleanup journal reads with bounded no-follow descriptor access, fstat identity checks and parent-chain validation. Quarantine root and entry identity are rechecked before/after cleanup. Five regression tests and Ubuntu/Windows CI added; exact-head results pending. Important: recursive _remove_path/shutil.rmtree remains path-based and not fully race-proof; P208.76 must address descriptor-relative deletion or fail closed. See handoff/P208.75-recovery-path-safety.md.

## P208.74 handoff — 23 December 2026
P208.74 adds deterministic race-injection tests for journal and avatar path-chain changes, including replacing the journal parent with a symlink between lstat and os.open. The identity mismatch must block fdopen/JSON decoding; tests also assert manual-review outcomes and unchanged journal/quarantine data. Ubuntu/Windows CI added; exact-head results pending. Branch qa/p208-75-recovery-path-safety, stacked after PR #309 → #308 → #307. See handoff/P208.74-path-race-tests.md.

## P208.73 handoff — 23 December 2026
P208.73 hardens the read-only profile-removal inventory against symlinked ancestor directories and directory replacement. It snapshots normalized path/device/inode identities for journal and avatar roots, records missing suffixes, and rechecks during inspection. Six regression tests and Ubuntu/Windows CI added; exact-head checks pending. No recovery or data mutation. Intended stack: P208.73 → P208.72 / PR #308 → P208.71 / PR #307. See handoff/P208.73-path-chain-validation.md.

## P208.72 handoff — 23 December 2026
P208.72 adds profile-scoped, read-only archive evidence checks to the pending profile-removal review. Journal IDs are compared against decoded archive records; missing, ambiguous, unreadable and not-initialized states are explicit and fail closed. "Verified" means schema/identity match, not cryptographic integrity. No recovery or data mutation. Branch: `qa/p208-72-archive-evidence-review`, stacked on P208.71 / PR #307. Exact-head Ubuntu/Windows CI pending. See `handoff/P208.72-archive-evidence.md`.

## P208.71 handoff — 23 December 2026

P208.71 adds a read-only pending-removal journal inventory service and main-window review dialog. It validates journal identity/schema/state and quarantine ownership, correlates profile-registry presence, and reports malformed or unsafe entries for manual review. It does not recover, restore, delete or modify data. Branch: `qa/p208-71-removal-journal-review`, stacked on P208.70 / PR #306. Exact-head Ubuntu/Windows CI pending. See `handoff/P208.71-removal-journal-review.md`.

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
- Adds four isolated regressions: corrupted VRM bytes block inventory/export/restore without changing the active model; tampered SHA-256 metadata is rejected; successful restore preserves both the selected historical backup and the replaced current model as separately verified backups; simulated atomic export publication failure leaves no destination or temporary file.
- Extends the Ubuntu/Windows P208.58–P208.63 workflow.
- Exact code/workflow head `e348702e4809aa64a8b4beaa09d9db0502f2c945` passed GitHub Actions run **51330377769** on Ubuntu and Windows. Both passed compileall and all four P208.63 tests (4/4 per OS), plus inherited avatar backup safety suites.
- No deletion, overwrite, or cross-assistant restore behavior was added. Corrupt backups remain retained for review. No owner-device GUI acceptance is claimed.
- P208.64 and P208.65 completed accessibility, keyboard-navigation and inventory-state coverage. Next: P208.67 reviews profile removal, Avatar Studio and retained archive workflows as one lifecycle. Autonomous Self-Development Engine remains deferred until interface completion and explicit approval.

## P208.62 — Retained VRM archive Qt interaction tests
- Branch: `qa/p208-62-vrm-archive-qt-interaction-tests`, stacked on P208.61 / PR #297. Draft and unmerged.
- Adds offscreen PyQt6 interaction tests for backup-selection cancellation, removed-assistant export destination cancellation, restore confirmation defaulting to No, and export-error reporting.
- Tests instantiate the actual `ProfileAssetReviewDialog`; archive services are controlled so tests do not modify real retained backups.
- CI installs PyQt6 and Linux Qt runtime libraries, then runs the suite on Ubuntu and Windows.
- Final PR head `3de8114d6df1ed85eaf0e3bfcc801c666abfeefb` passed GitHub Actions run **51329891958** on both OS runners. These are offscreen automated interactions, not owner-device GUI acceptance.
- Next: P208.63 strengthens archive integrity and rollback behavior.

## P208.61 — Retained VRM archive review UI
- Branch: `qa/p208-61-vrm-archive-review-ui`, stacked on P208.60 / PR #296. Draft and unmerged.
- Extends the existing Assistant Asset Review dialog with `REVIEW RETAINED AVATAR BACKUPS`.
- The picker shows original profile ID, whether the assistant is active or removed, backup ID, byte size, and integrity hash.
- Removed-assistant backups can be exported as ownership-preserving ZIP packages. The source archive remains unchanged and export requires explicit Yes confirmation (default No).
- Restore is offered only when the original assistant ID is active. It requires a separate Yes confirmation (default No) and uses the P208.60 same-owner restore API; there is no cross-assistant reassignment.
- No permanent-delete action is exposed.
- Adds two source-level UI wiring regressions and extends Ubuntu/Windows CI. Exact head `c2b82a6f2405d00cf8f90b489975b645e1e5ad82` passed Ubuntu and Windows in GitHub Actions run 51328580526, including compileall and P208.58–P208.60 suites. No local execution or owner-device GUI acceptance is claimed.
- P208.62 subsequently added offscreen Qt interaction coverage; P208.63 adds archive integrity and rollback regressions. Owner-device GUI acceptance remains outstanding. Do not add permanent deletion.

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

# BATMAN 1.0 — P208.48 handoff
- Active candidate: `qa/p208-48-memory-retention-no-silent-trim`, stacked on P208.47 / PR #283.
- Replaces the 200,000-character auto-trim with a fail-closed `MemoryCapacityError`; existing on-disk memory is preserved on rejected writes, and malformed stores are not overwritten.
- Removes per-fact silent truncation and the three-summary retention cap. Session summaries now use the shared capacity check.
- The live save-memory tool reports `not_saved`; failed shutdown summary writes restore the session log snapshot and surface a UI log message.
- Adds seventeen focused tests plus a workflow for P208.48/P208.47/P208.46/P179. Exact-head CI is pending; manual Windows/GUI acceptance is not claimed.
- Memory export, configurable quota and comprehensive review/delete UI remain unimplemented. Next: P208.49 export, then P208.50 explicit review/delete and quota admission.
- See `handoff/P208.48-memory-retention-no-silent-trim.md` for implementation details and rollback.


## P208.29 expanded writer inventory
- Second pass inspected task history SQLite, task JSON/workdirs, avatar model/appearance/accessory stores, saved Persona JSON and profile long-term memory JSON.
- Those inspected stores do not accept quota managers. Some roots are injected by callers and must be traced before assigning ownership.
- The report was expanded on the same branch; still audit-only, no runtime tests executed.

# BATMAN 1.0 — P208.29 storage writer audit

- Branch: `qa/p208-29-storage-writer-audit`, stacked on P208.28 / PR #261; parent head `821e4354c8bed7160695569486b83f797e6747a9`.
- Added `handoff/P208.29-storage-writer-audit.md` with module-by-module evidence and safe implementation order.
- Confirmed quota managers are optional per writer and scoped to individual roots; migration/profile journals and avatar data are not fully represented in the three-root Storage Review totals.
- Audit only: no runtime tests executed, no universal enforcement claimed. P208.28 CI run 51170178616 was queued at last observation.
- Do not merge around P208.27/P208.28 or earlier storage dependencies. Keep recovery evidence durable; never auto-delete or overwrite when full.

# BATMAN 1.0 — P208.28 continuation documentation reconciliation

- Branch: `qa/p208-28-continuation-doc-reconciliation`, based on P208.27 head `7bbd976ace114b069df7f8b5a09bb33e743341c6`.
- Parent: P208.27 / PR #260, Draft, stacked on P208.26 / PR #259.
- Objective: reconcile top-level continuation documents so mainline, active development, CI evidence and acceptance limitations cannot be confused.
- Changes: current-state blocks added to README.md, PATCHES.md, PROJECT_STATUS.md, HANDOFF.md and NEXT_PATCH.md; a focused documentation consistency test and workflow added.
- No source runtime behavior changes. No PR is merged or retargeted.
- Validation: exact-head Ubuntu workflow pending. No local test or CI success is claimed.
- Rollback: revert the P208.28 commit(s) on this branch; do not reset or force-push parent branches.
- Continue only after P208.27 and its prerequisites have exact-head validation. Preserve the P208.17 divergent-branch reconciliation requirement before merging dependent storage work.

# BATMAN 1.0 — P208.27 handoff

- Active candidate: `qa/p208-27-ci-doc-trigger-scope`, stacked on P208.26 / PR #259.
- CI audit found that the P133–P156 workflows included global `PATCHES.md` and `NEXT_PATCH.md` path filters. Each storage patch changed these shared files, causing 24 unrelated audio/shutdown workflows to queue.
- Removed shared-document path filters from the affected workflows; unrelated approval-cancellation tests were also being queued by documentation-only changes while retaining runtime/test/workflow-specific triggers.
- Added a focused workflow to verify the trigger cleanup. Already queued runs cannot be assumed cancelled; exact-head CI and follow-up fan-out inspection remain pending.

# BATMAN 1.0 — P208.27 handoff

- Active candidate: `qa/p208-27-ci-doc-trigger-scope`, stacked on P208.26 / PR #259.
- CI audit found that the P133–P156 workflows included global `PATCHES.md` and `NEXT_PATCH.md` path filters. Each storage patch changed these shared files, causing 24 unrelated audio/shutdown workflows to queue.
- Removed shared-document path filters from the affected workflows; unrelated approval-cancellation tests were also being queued by documentation-only changes while retaining runtime/test/workflow-specific triggers.
- Added a focused workflow to verify the trigger cleanup. Already queued runs cannot be assumed cancelled; exact-head CI and follow-up fan-out inspection remain pending.

# BATMAN 1.0 — P208.26 handoff

- Active candidate: `qa/p208-26-nested-recovery-directory-identity`, stacked on P208.25 / PR #258.
- Recovery checks now snapshot every nested directory's relative path, device and inode in both source and destination trees, then compare the full snapshot after scans and file hashing.
- Added deterministic tests that replace an empty nested directory during source or destination inventory, proving directory identity changes are not hidden by an unchanged file list.
- CI and local test execution are not yet verified. Manual Windows/external-drive acceptance remains outstanding.

# BATMAN 1.0 — P208.25 handoff

- Active candidate: `qa/p208-25-recovery-root-directory-identity`, stacked on P208.24 / PR #257.
- Recovery verification captures source and destination root directory identities using lstat and rechecks identity plus symlink-free path components after scans and hashing.
- Added deterministic tests that rename and replace either root during inventory. Activation must fail closed while retaining both original trees and the recovery journal.
- CI and local test execution are not yet verified. Manual Windows/external-drive acceptance remains outstanding.

# BATMAN 1.0 — P208.24 handoff

- Active candidate: `qa/p208-24-no-follow-recovery-source-hashing`, stacked on P208.23 / PR #256.
- Recovery source SHA-256 reads now use a no-follow file descriptor where supported and validate identity/type/size/mtime around the read.
- Regressions inject symlink replacement between inventory and open, and after the descriptor is opened but before hashing completes. The operation must fail closed without switching the configured root or deleting the recovery copy/journal.
- CI and local execution are not yet verified. Manual Windows/external-drive acceptance remains outstanding.

# BATMAN 1.0 — active handoff (22 December 2026)

- P208.18 / PR #251 is the current storage-manifest dependency, head `f2d77a6bb669c0f4416187360653c21a95251cd3`; its exact-head workflows were queued at the audit snapshot.
- P208.19 is active on `qa/p208-19-managed-storage-item-move`, stacked on P208.18.
- P208.19 adds an explicitly confirmed verified move action for selected archived conversations and recovery backups. It rejects destinations overlapping configured active storage roots; active conversations remain ineligible.
- Existing export remains copy-only. A move removes the original only after verified destination publication; on failure, both copies are retained and reported.
- P208.17 PR #249 and PR #250 are divergent alternatives. They must be reconciled before merging the P208.18/P208.19 stack; preserve both PR histories and do not merge both alternatives.
- Exact-head CI and manual Windows/external-drive acceptance remain pending. No local test run is claimed.

---

## P208.5 — manual backup cleanup UI
- StorageReviewDialog lists active conversations, external recovery backups and legacy same-folder recovery copies separately. Backup rows identify the assistant and file size.
- Selecting any backup disables Archive & Delete. Recovery backup removal is available only through the explicitly confirmed no-backup action and warns that the last local fallback is being removed.
- Deletion validates the configured root, expected profile-hash path, regular-file status and quota-manager scan before unlinking.
- The hub displays live and recovery quota usage/remaining capacity and blocks new sessions if either required storage root is full or unsafe to measure.
- Matrix: 142 methods per pass, 426 per OS, 852 across both OS jobs. Exact-head Actions is pending.

## P208.5 — latest recovery safety details (22 December 2026)
- SessionStore checks live and backup quota roots before writes and profile deletion. Load checks the deletion/clear marker first so privacy barriers remain authoritative even if backup storage is unavailable.
- Legacy backup migration validates both source and destination. If a different valid backup already exists, it preserves both and does not replace the destination.
- Added tests for external backup-root symlink replacement and preservation of conflicting valid recovery copies.
- Test matrix: 142 methods per pass, 426 per OS, 852 total across Ubuntu and Windows. Exact-head CI is still queued.

## P208.5 — legacy backup migration handoff (22 December 2026)
- AssistantSessionStore.migrate_legacy_backups() copies valid legacy .json.bak files from the live conversation root into the selected external backup root. It preserves source copies and accepts an identical destination on retry.
- It validates profile-hash filename association, snapshot schema, decoded sessions and destination bytes; it skips deleted/clearing profiles and fails on conflicting copies.
- Window startup runs the migration before constructing AssistantSessionRegistry and reports copied/skipped/incomplete outcomes.
- Backup quota exhaustion blocks migration without removing the legacy file; readable primary snapshots remain available.
- Test matrix: 142 methods per pass, 426 per OS, 852 total executions across Ubuntu and Windows. A conflicting destination is reported as skipped without preventing unrelated profiles from migrating. CI still pending.

## P208.5 — recovery-backup root handoff (22 December 2026)
- SessionStore accepts separate backup_directory and backup_quota_manager parameters. Without a separate directory, legacy same-folder .bak behavior remains unchanged for compatibility.
- Window startup passes the configured Backups root and its own StorageQuotaManager.
- Changing backup_root migrates/validates the folder, closes active conversation windows, and rebuilds the registry/store so it cannot keep writing to the old path.
- A backup quota rejection leaves the previous primary snapshot intact and rolls back the attempted in-memory session mutation.
- Profile deletion's tombstone is written in the conversation root before both primary and external backup snapshots are unlinked.
- Latest test matrix: 142 methods per pass, 426 per OS across three passes, 852 across Ubuntu and Windows. Exact-head CI is queued, not yet green.

- First-run storage path inspection now rejects symlinked parent components as well as a symlinked target directory; regression coverage added.
## P208.5 latest engineering handoff (22 December 2026)
- The prior P208.4 workflow failed because P206's AST test comprehension used the wrong class-variable name (node instead of cls). Fixed on both P208.4 and P208.5 branches.
- Protected folder inventory now propagates protection to descendant files.
- Conversation archive publication is idempotent for an exact existing copy, supporting retry after archive success/live-delete failure without overwriting a different transcript.
- P208.5 test matrix now contains 142 test methods per pass (426 test-method executions per OS; 852 across Ubuntu and Windows).
- Exact-head P208.4 and P208.5 workflows are queued; verify their logs before describing them as passing.
- Assistant-profile removal archival and complete quota enforcement for all additional persistent writers remain pending.

## P208.5 manual cleanup follow-up
- Manage Storage now lists active conversations across profiles, largest estimated size first, with explicit checkboxes and pinned markers.
- The user can choose Archive & Delete Selected or the separate Delete Selected Without Backup action; each action requires confirmation. Archive failures skip those items rather than deleting them.
- Clear History now offers Archive then Clear, Clear without archive, or Cancel; archive failure blocks the clear unless the user explicitly chooses no backup.
- Archive browser supports search, restore, Markdown export and confirmed permanent deletion.
- Assistant-profile removal archive handling and non-session writer quota enforcement are still outstanding.
- Exact-head CI for the latest expanded workflow is pending in the Actions queue.

## P208.5 latest verification and safety note (22 December 2026)
- Archive copies now validate their profile-folder hash and conversation-ID filename against the embedded snapshot; archive roots reject symlinked path components.
- Archive records preserve assistant display name as well as profile ID, original conversation ID, title, timestamps and transcript.
- Migration now accepts a validated settings override so a selected root and quota edits are committed together only after the destination copy is verified. Destination quota is preflighted before copy.
- Added tests for archive path identity, symlinked archive roots, assistant display-name export, migration override, and source scan failure.
- The latest PR head must pass the expanded Ubuntu/Windows workflow. Earlier queued/green runs do not certify this latest head.

## P208.5 archive and migration implementation
- Single-conversation delete now offers a verified archive copy before deleting the live record. Archive failure does not delete unless the user explicitly chooses the no-backup option.
- Archive records preserve assistant display name/profile, session ID, title, created/updated/closed times, pin state and messages.
- Archive browser supports search, restore, Markdown export and confirmed permanent deletion.
- Settings can migrate one storage root at a time through staging copy, SHA-256 verification, quota/free-space preflight, settings switch after success, and source retention.
- Conversation root migration closes existing conversation windows and resets the registry so the next Conversations open loads the verified destination.
- Still pending: clear-history/assistant deletion archive prompts, item-level size-aware storage review/cleanup, and enforcement in non-session writers.
- Exact-head P208.5 and stacked P208.4 workflows are still queued; do not claim latest CI green yet.

## P208.5 UI update
- First-run Conversations setup now displays a folder-and-quota dialog for live conversations, deleted archive and recovery backups.
- The dialog reports used bytes and physical free space for each configured root.
- Conversation hub shows live usage and remaining quota; it pauses new session creation when full or when storage cannot be scanned safely.
- Storage Settings can change the conversation quota and warning threshold immediately.
- Location fields are intentionally read-only after initial setup until the copy/verify/switch migration path is implemented.
- Manual item-by-item Library cleanup UI remains outstanding. Archive-before-delete and archive-before-clear are implemented; archive search, restore, export and confirmed permanent deletion are available. Assistant-profile removal archival and live migration acceptance remain pending.

# P208.5 latest implementation note (22 December 2026)

- Persistent storage choices are consolidated in `app/core/storage_settings.py` (`LibraryStorageSettings`, `LibraryStorageSettingsStore`); no duplicate settings model remains in `storage_quota.py`.
- Settings separate conversation, archive and backup roots, allow independent quotas, reject overlapping paths, validate schema/version, and use atomic replacement. Config files must remain outside managed data roots; symlink and oversized config files are rejected.
- Quota manager reports category usage, remaining and reserved bytes, warnings, and protected inventory; it does not perform cleanup.
- Session store supports optional quota-manager integration and blocks over-quota snapshot growth while preserving registry rollback.
- The newest P208.5 changes and tests have been pushed to PR #237. Exact-head Ubuntu/Windows CI must be checked again; earlier green runs predate the latest settings and integration changes.
- UI, archive-before-delete, restore/search/export, all-writer enforcement, and migration remain pending.

# BATMAN 1.0 — P208.5 storage quota continuation (22 December 2026)

## Branch and PR
- Branch: `qa/p208-5-library-storage-quota`
- PR: #237, draft, stacked on P208.4 / PR #236.
- Do not merge out of order. P208.4 and earlier persistence prerequisites must merge first.
- P208.5 adds a backend quota manager, category usage reporting, non-destructive inventory, protected-item flags, and quota reservations.
- Session snapshot writes now accept an optional quota manager and reserve estimated net growth before writing primary/backup snapshots. A quota failure propagates through the registry's existing rollback path.
- The manager scans without following symlinks, counts symlink directory entries themselves, and fails closed if it cannot scan the library completely.
- No automatic deletion, overwrite, or move is implemented.

## Validation status
- An early Windows run exposed an incorrect test expectation about a quota with one byte remaining; the assertion was corrected to verify the remaining capacity and preserved snapshot.
- The later run at exact head `f4b3c882e085fad8fdb5543fc29e2148e242d420` passed quota and P206 focused tests on Windows and Ubuntu, but it predates subsequent store integration and expanded regression coverage.
- Current exact-head CI must be checked again. Do not describe P208.5 as fully green until all six persistence/quota regression suites pass on both operating systems at the same PR head.
- Settings UI, persistent user preferences, archive/restore workflow, storage-location migration, physical disk-space preflight, and user-facing manual cleanup selection remain unimplemented.

## Safety boundaries
- Quota is enforced only for cooperating writers using reservations; it is not an OS-level disk quota and cannot prevent external applications from filling the drive.
- Usage includes measured file entries, not filesystem allocation overhead.
- The review inventory labels protected items but deliberately offers no destructive API. The UI must require explicit item selection and confirmation before delete/move/export.
- Live conversations, deleted archive, and recovery backups must remain distinct categories and must be capacity-checked before copy/migration.

---

# BATMAN 1.0 — handoff update (22 December 2026)

## P208.5 Library quota foundation
- Active branch: `qa/p208-5-library-storage-quota`; draft PR #237, stacked on P208.4 / PR #236.
- `app/core/storage_quota.py` implements user-configurable quota bytes, usage snapshots, remaining/reserved capacity, warning/full states, safe inventory, and cooperating-writer reservations.
- `AssistantSessionStore` accepts an optional quota manager, verifies its storage path is inside the managed library, and reserves only net snapshot growth before atomic primary/backup writes.
- A failed quota check propagates through the registry's existing rollback path, so an unaccepted exchange does not remain in memory.
- Inventory is non-destructive. Protected paths are labels only; there is no automatic cleanup.
- P208.5 CI initially passed on Ubuntu and Windows before session-store integration. The integration and expanded regression workflow have since changed; their exact-head result must be checked again.
- P208.4's P206 AST test was corrected; latest P208.4 exact-head Ubuntu/Windows run succeeded. PR #236 remains unmerged pending dependency order and any remaining checks.

## Still not implemented
- Persistent quota settings and Settings UI.
- UI to choose live storage and archive locations.
- Archive-before-delete, restore/search/export archive, and permanent archive deletion.
- Full category accounting across all app files and attachments.
- Quota enforcement in every writer outside AssistantSessionStore.
- Manual cleanup review screen, safe move/migration and destination verification.
- Owner-device Windows acceptance.

# BATMAN 1.0 — developer handoff through P208.4

## Current stack
- P173 is the latest integrated mainline patch.
- P174–P199 interface/accessibility stack; P200–P207 interactive conversation stack.
- P208 / PR #228: local JSON store.
- P208.1 / PR #230: snapshot validation.
- P208.2 / PR #233: automatic persistence and restart restore.
- P208.3 / PR #234: backup/recovery, stacked on P208.2.
- P208.4 / PR #236: `qa/p208-4-transactional-profile-delete-v2`, stacked on P208.3; exact-head CI must pass before merge.

## P208.4 implementation
- `.json.deleted` is committed before profile snapshot removal and blocks primary/backup restoration after interrupted deletion.
- `.json.clearing` hides both snapshots during privacy-sensitive transcript clear; both copies are committed before marker removal.
- A future explicit save completes an interrupted clear without exposing old transcript data.
- Dangling or unreadable marker entries fail closed.
- GUI deletion is rejected while the selected conversation window has an active provider turn.
- The marker protocol is an application-level recovery barrier, not encryption or secure physical erasure.

## P208.3 implementation
- Each profile has a primary snapshot and a `.json.bak` last-known-good snapshot.
- Before replacing a valid primary, its bytes are atomically written to backup.
- Atomic writes flush and fsync the temporary file, replace in the same directory, and fsync the parent directory where supported.
- Loading prefers a valid primary. If primary is missing/corrupt, a validated backup is returned and the profile is exposed through `recovered_profiles`.
- The conversation hub displays a warning identifying affected assistants and explains that changes newer than the backup may be missing.
- Saving after recovery repairs the primary but does not rotate corrupt bytes over the backup.
- Explicit clear/delete operations update both primary and backup to the erased state; store-level profile deletion removes both files.
- Both copies invalid: fail closed; no silent empty-history replacement.

## Validation
- Added tests for primary corruption recovery, primary precedence, first-save behavior, both-copy corruption, profile isolation, and repair after recovery.
- Added a desktop UI regression for the recovery warning.
- Exact-head Ubuntu/Windows CI pending; no tests are claimed passed.
- Manual Windows restart and recovery acceptance remains required.

## Privacy and rollback
Local profile-isolated plaintext JSON. No cloud sync or encryption. Revert P208.3 to return to P208.2; primary snapshot schema remains version 1.

---
# BATMAN 1.0 — developer handoff through P208.2

## Current stack
- P173 is the latest integrated mainline patch.
- P174–P199 interface/accessibility stack; P200–P207 interactive conversation stack.
- P208 / PR #228: local JSON store.
- P208.1 / PR #230: snapshot validation.
- P208.2 / PR pending: `qa/p208-2-automatic-session-persistence`, stacked on P208.1.

## P208.2 implementation
- `AssistantSessionRegistry` accepts an optional store and explicit profile restore list.
- On initialization, it loads profile snapshots and enforces runtime capacity.
- All registry mutations persist the complete snapshot for the owning profile.
- Failed writes restore the previous in-memory row (or remove a failed creation) and raise a controlled RuntimeError.
- The main conversation hub initializes the registry with `AssistantSessionStore(data("conversations"))`; restore occurs lazily the first time Conversations is opened.
- Tests cover restart restore, profile isolation, clear/delete durability, write-failure rollback and capacity rejection.
- Exact-head CI is pending; no tests are claimed passed.

## Remaining acceptance
Manual Windows restart test is mandatory. Storage is plaintext local JSON, not encrypted. No task-history or private-memory coupling. Preserve the dependency order through P208.2 and keep the Self-Development Engine deferred until interface completion and acceptance.

---

# BATMAN 1.0 — current developer handoff (22 December 2026)

## Integrated baseline
- Mainline latest merged patch: P173 / PR #188, merge commit `3897e717cb3512d610367d952af8e246619622f3`.
- Main branch currently points to `f3d4e08e668efb025b3884c23f9bf7355248a785`; its latest commit removes an accidentally published unmerged P203 handoff document. The mainline feature baseline remains P173.
- P174–P199 are an ordered, unmerged interface/accessibility stack.
- P200–P207 are an ordered interactive-conversation stack.
- P208 / PR #228 is open on `qa/p208-explicit-local-session-store`, head `8278656832d644ba4d6c6c3430e6a787c16a0456`, based on P207 / PR #227.
- P208.1 is active on `qa/p208-1-session-store-validation`, stacked on P208. Its implementation, tests, workflow and handoff are committed; exact-head CI is pending.

## Current technical focus
- P208 introduces explicit opt-in JSON persistence, but it is not connected to startup or the in-memory registry.
- P208.1 hardens malformed input handling: strict integer schema version, role type validation, overflow-safe timestamps, canonical session IDs and duplicate-ID rejection.
- Snapshot data remains plaintext; permission hardening is not encryption.
- Preserve independent assistant profiles, session histories, Persona references and private memory. Task history remains a separate subsystem.

## Required continuation
1. Verify P208 exact-head Ubuntu/Windows CI and the full prerequisite chain.
2. Verify P208.1 exact-head CI; repair actual failures before merge.
3. Preserve P174–P199 → P200–P207 → P208 → P208.1 dependency order.
4. Do not claim device, screen-reader, physical audio, Android or VRM acceptance from CI.
5. Keep Autonomous Self-Development Engine deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — developer handoff (22 December 2026)

## Mainline and active stack
- Mainline latest merged patch: P173 / PR #188, commit `3897e717cb3512d610367d952af8e246619622f3`.
- P174–P199 are an ordered, unmerged PR stack. The current top is P199 / PR #219 on `qa/p199-first-run-setup-feedback-v3`.
- P190–P199 implementation summaries and test scopes are in `handoff/P190.md` through `handoff/P199.md`.
- Superseded attempts #206 and #214–#217 are closed unmerged. Use PRs #205, #207–#213, #218 and #219 as the active P190–P199 chain.

## Current verification
- CI identified assertion/fixture/workflow issues in P184, P189, P191, P192, P193, P197 and P199. Fixes are committed to the relevant branches and propagated to descendants where required.
- Reruns on the latest corrected heads are pending. Do not claim those branches passed until the exact current head is green.
- Manual Windows UI/screen-reader, physical audio, Android pairing and browser/WebGL/VRM acceptance remain outstanding.

## Known product gaps
- Multiple delegated assistant tasks and profile-scoped memory exist, but multiple independent simultaneous interactive desktop sessions are not yet claimed.
- Profile changes remain restart-to-apply.
- Continue the full-product roadmap; 200 patches cover the whole product, not just interface work.
- Autonomous Self-Development Engine is explicitly deferred until interface completion and user acceptance.

## Continuation rules
Preserve the P174–P199 dependency order, do not overwrite unrelated branches, and keep patch-specific handoff/test documentation synchronized. Validate exact PR heads before merging.


---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Mainline
P170–P173 are merged on main. P173 merge: 3897e717cb3512d610367d952af8e246619622f3; 34/34 exact-head workflows passed.

## Active ordered interface stack
- P174–P181: PRs #189–#196.
- P182–P186: PRs #197–#201.
- P187: PR #202, keyboard accessibility for icon actions, routine/task rows and app tiles.
- P188: first-run setup accessibility, branch qa/p188-first-boot-accessibility, stacked on P187. See handoff/P188.md.
- Preserve the stack. Retarget each child to main only after its prerequisite merges; validate exact PR head.

## Whole-product scope and acceptance
- The 200-patch plan covers the entire BATMAN 1.0 product, not only the interface.
- Continue source development and automated checks while owner-device sessions are deferred.
- Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM visual acceptance remain separate deferred gates.
- Do not declare the interface complete before its code-level audit is closed. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.
# BATMAN 1.0 — current developer handoff (22 December 2026)

## Integrated baseline
- Latest merged patch: P173 / PR #188, merge `3897e717cb3512d610367d952af8e246619622f3`.
- Current main ref: `f3d4e08e668efb025b3884c23f9bf7355248a785`; the latest commit removes an accidentally published unmerged P203 handoff document.
- P174–P199 are an ordered interface/accessibility stack.
- P200–P207 are an ordered interactive-conversation stack.
- P208 / PR #228: `qa/p208-explicit-local-session-store`, head `8278656832d644ba4d6c6c3430e6a787c16a0456`, based on P207.
- P208.1 / PR #230: `qa/p208-1-session-store-validation`, stacked on P208.
- P208 and P208.1 exact-head workflows are queued; do not claim success.

## Current technical focus
- P208 adds explicit opt-in JSON persistence; it is not wired into application startup or the in-memory registry.
- P208.1 hardens malformed snapshot handling: strict integer schema version, role type validation, overflow-safe timestamps, canonical session IDs and duplicate-ID rejection.
- Snapshots remain plaintext; filesystem permission hardening is not encryption.
- Preserve independent assistant profiles, Persona references, Avatars, private memory and session histories. Task history remains separate.

## Required continuation
1. Verify P174–P199 and P200–P207 exact-head CI in dependency order.
2. Verify P208 and P208.1 exact-head Ubuntu/Windows checks; repair failures before merge.
3. Preserve P174–P199 → P200–P207 → P208 → P208.1 order.
4. Do not claim physical device, screen-reader, audio, Android or VRM acceptance from CI.
5. Keep Autonomous Self-Development Engine deferred until interface completion and user acceptance.
6. Use PR #231 for the post-engine P209–P230 backlog; do not start those items early.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Integrated
P170–P173 are merged on main. P173 merge: `3897e717cb3512d610367d952af8e246619622f3` (34/34 exact-head workflows passed).

## Active ordered stack
- P174–P181: PRs #189–#196, covering audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: HUD status accessibility.
- P185 / PR #200: painted HUD metric/status accessibility.
- P186 / PR #201: file-drop and camera-preview accessibility with keyboard activation.
- P187: keyboard accessibility for icon actions, routine/task rows and application tiles on `qa/p187-keyboard-action-task-rows`. See `handoff/P187.md`.
- Merge P174 → P175 → … → P187 in order, retargeting each child to main after its parent merges and rerunning exact-head CI.

## Whole-product scope and acceptance
- The 200-patch plan covers the entire BATMAN 1.0 product, not only the interface.
- Continue source development and automated checks while owner-device sessions are deferred.
- Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance are separate gates and must not be claimed from CI.
- Do not declare the interface complete until its code-level requirements are audited and implemented. Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

---



## Integrated
P170–P173 are merged on main. P173 merge: `3897e717cb3512d610367d952af8e246619622f3` (34/34 exact-head workflows passed).

## Active ordered stack
- P174–P181: PRs #189–#196, covering audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: HUD status accessibility.
- P185 / PR #200: painted HUD metric/status accessibility.
- P186: file-drop and camera-preview accessibility, including keyboard activation, on `qa/p186-file-drop-camera-accessibility`. See `handoff/P186.md`.
- Merge P174 → P175 → … → P186 in order, retargeting each child to main after its parent merges and rerunning exact-head CI.

## Whole-product scope and acceptance
- The 200-patch plan covers the entire BATMAN 1.0 product, not only the interface.
- Continue source development and automated checks while owner-device sessions are deferred.
- Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance are separate gates and must not be claimed from CI.
- Do not declare the interface complete until its code-level requirements are audited and implemented. Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

---



## Integrated
P170–P173 are merged on main. P173 merge: `3897e717cb3512d610367d952af8e246619622f3` (34/34 exact-head workflows passed).

## Active ordered stack
- P174–P181: PRs #189–#196, covering audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: assistant HUD state description.
- P185: painted HUD metric/status widgets on `qa/p185-painted-widget-accessibility`. See `handoff/P185.md`.
- Merge P174 → P175 → … → P185 in order, retargeting each child to main after its parent merges and rerunning exact-head CI.

## Whole-product scope and acceptance
- The 200-patch plan covers the entire BATMAN 1.0 product, not only the interface.
- Continue source development and automated checks while owner-device sessions are deferred.
- Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance are separate gates and must not be claimed from CI.
- Do not declare the interface complete until its code-level requirements are audited and implemented. Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

---



## Integrated
P170–P173 are merged on main. P173 merge: `3897e717cb3512d610367d952af8e246619622f3` (34/34 exact-head workflows passed).

## Active ordered stack
- P174–P181: PRs #189–#196, covering audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182 / PR #197: remote phone pairing accessibility; corrected malformed assertion in `88242299fc1d8654fc02f2e2877d19c823429268`.
- P183 / PR #198: lock-screen accessibility, stacked on P182.
- P184: HUD status accessibility, branch `qa/p184-hud-status-accessibility`, stacked on P183. See `handoff/P184.md`.
- Merge P174 → P175 → … → P184 in order, retargeting each child to main after its parent merges and rerunning exact-head CI.

## Whole-product scope and acceptance
- The 200-patch plan covers the entire BATMAN 1.0 product, not only the interface.
- Continue source development and automated checks while owner-device sessions are deferred.
- Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance are separate gates and must not be claimed from CI.
- Do not declare the interface complete until its code-level requirements are audited and implemented. Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

---



## Integrated
P170–P173 are merged on main. P173 merge: `3897e717cb3512d610367d952af8e246619622f3` (34/34 exact-head workflows passed).

## Active ordered stack
- P174–P181: PRs #189–#196, covering audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182 / PR #197: remote phone pairing accessibility; test assertion corrected in `88242299fc1d8654fc02f2e2877d19c823429268`; dedicated CI queued.
- P183: lock-screen accessibility on `qa/p183-lock-screen-accessibility`, stacked on P182. See `handoff/P183.md`.
- Merge P174 → P175 → … → P183 in order, retargeting each child to main after its parent merges and rerunning exact-head CI.

## Whole-product scope and acceptance
- The 200-patch plan covers the entire BATMAN 1.0 product, not only the interface.
- Continue source development and automated checks while owner-device sessions are deferred.
- Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance are separate gates and must not be claimed from CI.
- Do not declare the interface complete until its code-level requirements are audited and implemented. Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

---

 (22 December 2026)

## Mainline
- P170 / PR #181 merged; 43/43 exact-head workflows passed.
- P171 / PR #182 merged as `3fb47aa12937e7dc2643058e70b20694e6b08149`; 52/52 exact-head workflows passed.
- P172 / PR #184 merged as `dc82c57c98f9f36f3f830419c8ced603ed197e20`; 54/54 exact-head workflows passed.
- P173 / PR #188 merged as `3897e717cb3512d610367d952af8e246619622f3`; 34/34 exact-head workflows passed.

## Active sequence
- P174 / PR #189: microphone/speaker selection, live test, routing, volume and apply/close accessibility. See `handoff/P174.md`.
- P175 / PR #190: Persona Library and Create Assistant Profile dialogs. See `handoff/P175.md`.
- P176 / PR #191: Customize Assistant controls and keyboard hue-wheel support. See `handoff/P176.md`.
- P177 / PR #192: Plugin Manager accessibility and state-aware toggles. See `handoff/P177.md`.
- P178 / PR #193: sensitive-action confirmation, assistant data-sharing approval and persistent grant manager. See `handoff/P178.md`.
- P179 / PR #194: profile-scoped memory viewer and fact-specific removal. See `handoff/P179.md`.
- P180 / PR #195: clipboard quick-action labels and transformation descriptions. See `handoff/P180.md`.
- P181 / PR #196: schema-driven Plugin Settings fields, actions and status accessibility. See `handoff/P181.md`.
- P182: remote phone pairing QR, manual credentials, expiry and firewall feedback. See `handoff/P182.md`.
- Merge in order P174 → P175 → P176 → P177 → P178 → P179 → P180 → P181 → P182; retarget stacked branches after prerequisites merge.

## Project-wide scope and acceptance
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Continue code and automated tests without waiting for owner-device sessions.
- Windows GUI, physical microphone/speaker, Android pairing and browser/WebGL/VRM visual acceptance remain deferred and separate from CI.
- Do not declare the interface complete until code-level requirements are audited and implemented. Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

---

# BATMAN 1.0 — active handoff (22 December 2026)

- P168 PR #179 merged into `main` as `d6a8a910008dbd960d0b5a35fe94bd788936b65d`; all 53 exact-head PR workflows passed with zero failures.
- P169 is active on `qa/p169-audio-reconnect-feedback`. It guards the audio reconnect callback used by audio-device and provider apply actions, reports unavailable/failed reconnect requests truthfully, and avoids allowing callback exceptions to escape Qt signal handlers.
- P169 focused tests and Ubuntu/Windows ×3 workflow are committed. Exact-head validation is pending.
- Physical microphone/speaker and owner-device GUI acceptance remain separate from CI.
- Do not start Autonomous Self-Development Engine before interface completion and user acceptance.

---

# BATMAN 1.0 — active handoff (22 December 2026)

- Mainline P167 merged as `e0e8c1e260623b41373f64a69795435c21144d09`; 49 exact-head workflows succeeded, including A03 portable package and three clean desktop launches. One unrelated workflow was cancelled; no failures remained.
- P168 PR #179 is now based directly on main with an eight-file P168-only diff. It combines voice/config persistence failures into one warning, avoids success logs on partial saves, catches unexpected profile and voice exceptions, and defers accent persistence after voice failure to preserve Cancel rollback consistency. Exact-head CI pending.
- Manual Windows GUI acceptance remains separate from CI. Do not start Autonomous Self-Development Engine before interface completion and user acceptance.

---

# BATMAN 1.0 — active handoff (22 December 2026)

- Mainline P166 merged as `0a3d46f4620792e64cdca1183226e79181e3eb0`; 58/58 exact-head workflows passed, including Windows portable build and three clean launches.
- P167 PR #178 is based directly on main. Its last exact-head snapshot showed 15 successful workflows, 11 in progress, 23 queued, one unrelated cancelled and no failures. Focused Ubuntu passed; focused Windows pending. P106 Windows retry passed; Ubuntu retry queued.
- P168 PR #179 is stacked on P167. It consolidates voice and user-name/UI-colour persistence failures into one warning and one partial-save log, while suppressing success logs for partial outcomes and deferring accent persistence if voice saving fails, preserving Cancel rollback consistency. Exact-head CI pending.
- Merge P167 first, then retarget and validate P168 on main. Keep manual Windows GUI acceptance separate from CI.
- Do not start Autonomous Self-Development Engine before interface completion and user acceptance.

---

# BATMAN 1.0 — active handoff (22 December 2026)

- Mainline P166 merged as `0a3d46f4620792e64cdca1183226e79181e3eb0`; 58/58 exact-head workflows passed, including the Windows portable build and three clean launches.
- P167 PR #178 is rebased directly onto main. It retains Customize after voice or general config persistence errors and warns about partial saves. Focused tests passed on the identical pre-rebase tree; new exact-head checks are pending.
- A broad P106 compatibility workflow exposed a flaky temporary-directory cleanup race in `tests/test_p030_permissions.py`; rerun the failed Ubuntu job after its Windows companion finishes. Do not misclassify this as a P167 runtime regression.
- Manual Windows GUI acceptance remains outstanding. Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — active handoff (22 December 2026)

- Mainline is P165 at `386a376498ec685f891530a70607a02c93f8bd88`.
- P166 PR #177 is at `bc464188295e8325bbc9ac816b50a58c7e6cb407`. Focused Windows/Ubuntu checks passed; 57/58 associated workflows passed and the final A03 Windows x64 portable Alpha job is still running. P103 Windows retry passed; no current failures. Do not merge until the final workflow completes successfully.
- P167 is committed on `qa/p167-customize-partial-save-recovery`, stacked on P166. It preserves Customize after voice or user-name/UI-accent persistence failures and explicitly reports partial saves. See `handoff/P167.md`.
- After P166 merges, retarget P167 to main and rerun its exact-head checks.
- Keep manual Windows GUI acceptance distinct from CI. Do not start Autonomous Self-Development Engine before interface completion and user acceptance.

---

# BATMAN 1.0 — current verified continuation (22 December 2026)

- Mainline is at P165: `386a376498ec685f891530a70607a02c93f8bd88`.
- P164 PR #175 merged as `2df79340707655737df84f2a38d618a735f716ad` after 49/49 exact-head workflows passed.
- P165 PR #176 merged as `386a376498ec685f891530a70607a02c93f8bd88`. Its exact-head run set contained 25/25 successful workflows, including focused registry and profile/Persona/restart regressions.
- P166 is active on `qa/p166-customize-validation-recovery`, PR #177, current head `88458bcb5f238727d9f6fa9ffe3e3c7fb001f9c1`. It keeps Customize open after rejected profile saves so users can correct values without losing form contents.
- P166 focused Ubuntu/Windows workflow passed on the current head. Broader exact-head compatibility workflows are still running; no failures were observed at the latest audit.
- P166 is directly based on main after P165 integration. No force-push used.
- The approved roadmap is 200 patches; interface acceptance remains incomplete. Autonomous Self-Development Engine remains deferred.

## Next
1. Complete all relevant P166 exact-head compatibility checks.
2. Merge P166 only after required checks pass; retain manual Windows GUI acceptance as a separate gate.
3. Continue source/test-backed interface gaps.

---

# BATMAN 1.0 — current verified continuation (22 December 2026)

- P163 is the latest mainline patch before current profile-validation work.
- P164 PR #175 passed all 49 exact-head workflows and was merged into main as `2df79340707655737df84f2a38d618a735f716ad`.
- P165 PR #176 is open on `qa/p165-profile-registry-name-invariant`, head `1a3ba390ddb7f424626c935194fce7416535510c`, retargeted to main after P164 merge. Its focused P165 workflow passed; one unrelated P106 workflow was still in progress on the prior stacked-head run. Retargeted exact-head checks must be inspected before merge.
- P166 is active on `qa/p166-customize-validation-recovery`, stacked on P165. It keeps Customize open after rejected profile saves so the user can correct values without losing form contents.
- P165 → P166 dependency order remains mandatory. No force-push used.
- The approved roadmap is 200 patches; interface acceptance remains incomplete. Autonomous Self-Development Engine remains deferred.

## Next
1. Complete P165 exact-head CI after retargeting and merge only after all required checks pass.
2. Retarget P166 to main after P165 merge; rerun P166 exact-head checks.
3. Continue source/test-backed interface gaps; maintain separate owner-device acceptance.

---

# BATMAN 1.0 — verified continuation state (22 December 2026)

- Main remains at P163: `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`.
- P164 is open as PR #175 on `qa/p164-profile-edit-name-uniqueness`, head `2a6367a42ae6933a59383825216792b7d88577b5`. Its dedicated P164 workflow passed on the exact head; several broader compatibility workflows were still running at the audit snapshot.
- P165 is active on `qa/p165-profile-registry-name-invariant`, stacked directly on the exact P164 head. It adds defense-in-depth uniqueness validation at the profile registry persistence boundary.
- P165 CI has not yet completed. Do not merge P165 before P164; do not merge either patch until required exact-head checks pass.
- The approved roadmap is 200 patches; no fixed interface-only patch count is verified. Full interface acceptance remains incomplete; owner-device Windows, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate.
- Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and accepted.

## Immediate continuation
1. Complete P164 exact-head compatibility checks and merge P164 only when all required checks pass.
2. Rebase/retarget P165 onto the merged P164 mainline without force-pushing; then complete P165 Ubuntu/Windows CI.
3. Continue source/test-based interface work and keep device acceptance distinct from CI.

---

# BATMAN 1.0 — verified continuation state (22 December 2026)

- Repository: `clawahmed-web/Batman-1.0`; integration baseline: `main`.
- Main head: `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`; latest merged patch: P163.
- P163 PR #174 merged as `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2` after all 48 exact-head pull-request workflows passed, with zero failures. This included the dedicated P163 Ubuntu/Windows tests, A02 Windows source Alpha, A03 portable Alpha and P027–P030 actual UI capture.
- P163 compares the complete persisted assistant Profile with the process-frozen runtime Profile. Editing the active assistant's display name, Persona instructions or saved Persona reference now exposes APPLY & RESTART and uses the same full-profile comparison in the action guard. The current process identity remains frozen until graceful restart.
- P164 is active on `qa/p164-profile-edit-name-uniqueness`. It closes a verified validation gap: `create_profile()` rejects case-insensitive duplicate display names, but `edit_profile()` did not. P164 applies the same uniqueness rule during edits, excluding the profile being edited, and rejects duplicates before writing the registry.
- Assistant identity, Persona and Avatar remain separate. Each assistant keeps its own memory. Multi-recipient delegation does not imply shared memory, shared conversation or automatic result forwarding.
- The approved roadmap is 200 patches; no fixed interface-only patch count is verified.
- End-to-end interface acceptance remains incomplete. Owner-device Windows, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and accepted.

## Immediate continuation
1. Validate P164 duplicate-name rejection, same-profile edits, unique renames and no-partial-write behavior on Ubuntu and Windows, repeated three times.
2. Run P071 custom-profile, P067 Persona editor and P163 restart-state regressions on both platforms.
3. Inspect every exact-head workflow; fix failures without weakening assertions.
4. Merge only after all required exact-head checks pass; then inspect the next source/test-backed interface gap.

> Historical ledger below: retain for traceability; older dated status snapshots are superseded by this continuation block.

> Historical ledger below: retain for traceability; older dated status snapshots are superseded by this continuation block.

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

# BATMAN 1.0 — استكمال الشات / Handoff

## 18 December 2026 · A04a integration checks

[A04a](handoff/A04a.md) adds Windows provider and local Qwen3 tests. Three local runs passed 38 regression and four integration tests each. Verify Windows evidence before accepting any additional features. A04 remains open.

## 18 December 2026 · A03 Windows packaging verified

The build at 938eb10 passed 38 tests three times, three native setup launches and clean exits in [run 50257829463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50257829463). The A02 appearance check confirmed the existing animated head and three saved accents. See [A03 evidence and limits](handoff/A03.md), [file hashes](handoff/evidence/A03/verification.json), [A02 captures](handoff/A02.md) and [MARK capabilities](handoff/MARK-CAPABILITIES.md). The next outstanding checks are a clean Windows device and A04 live parity. P027/P028 functionality is now integrated in current main; the old candidate commits are historical and must not be cherry-picked. New avatar and mobile ideas remain proposals. Older entries below are historical.


**تاريخ التسليم:** 16 ديسمبر 2026. **آخر دفعة:** 001–020 (Preview، لم تعتمد بعد على Windows). **التالي:** 021–040 بعد مراجعة الدفعة السابقة. هذا ملخص تسليم تنفيذي شامل للمحادثة، وليس نسخة حرفية من سجل المحادثة.

## 1. قواعد المشروع
- المشروع مستقل تماما: https://github.com/FatihMakes/Mark-LVIII (main، المشروع الأصلي لمطور FatihMakes). المستخدم رفض صراحة دمجه في Abshdy أو تعديل أي من مشاريعه الأخرى. لا تكتب إلى مستودع المطور ولا إلى مستودعات المستخدم الأخرى. اسم المستودع المستهدف المعتمد: clawahmed-web/Batman-1.0 (main). تم إنشاء المستودع والتحقق من صلاحية الكتابة. مستندات الاستكمال مرفوعة، لكن حزمة المصدر وتاريخ Git الأصلي ما زالا في انتظار الاستيراد.
- الهدف تطوير MARK المثبت على Windows، وليس إعادة بنائه من الصفر. سلّم تحديثات ZIP قابلة للتثبيت والتراجع، مع المحافظة على API keys والإعدادات والذاكرة والـAvatar والإضافات السابقة. لا تطلب إعادة تثبيت Python أو Ollama أو MARK إلا إن ثبت ضرورة ذلك.
- استخدم تعليمات خطوة بخطوة باللهجة المصرية، وزر Next قابل للضغط يرسل أمر استكمال واضح. المستخدم يريد التنفيذ الفعلي، لا خطة متكررة فقط. اذكر ما اختبرته حقيقة وما لم تختبره. لا تعتبر الدفعة ناجحة على جهازه حتى يختبرها. لا تعد بالعمل في الخلفية من دون قدرة فعلية.
- اقرأ الأرشيفات المرفقة وملفات README وTEST_REPORT وPATCHES قبل تعديلها. لا تفترض تطابق نسخة جهاز المستخدم مع أحدث main؛ تحقق من نقاط الدمج المحلية واطلب نسخة من الملفات اللازمة فقط دون أسرار عند عدم التطابق.
- الترخيص الذي وثقه المثبت السابق: CC BY-NC 4.0 للاستخدام غير التجاري؛ راجع ملف الترخيص الأصلي قبل التوزيع. بدائل Academy تكتب بشكل مستقل، ولا تنسخ الإضافات المدفوعة أو تتجاوز ترخيصها.

## 2. الجهاز وحالة التثبيت
- جهاز المستخدم المذكور: Intel Core i7 الجيل 11، RAM 16 GB، RTX 3050 4 GB، SSD. ظهر سابقا استهلاك RAM حوالي 84–87% وDisk 86%. لا تشغل ستة موديلات مستقلة؛ استخدم محركا مشتركا وسياقات مستقلة وطابور تنفيذ محلي، وتوازيا محدودا للـAPI حسب الحصة.
- Python 3.12 مثبت؛ كان هناك Python Install Manager في البداية، وحُل عبر `py install 3.12` والتحقق بـ `py -3.12 --version`.
- Ollama مثبت، والموديل `qwen3:4b` محدد في الواجهة (نجاح الاستدلال الفعلي لم يؤكد). الإعداد: Ollama / `http://127.0.0.1:11434/v1` / `qwen3:4b` / API Key فارغ. تشغيل محلي مقترح مع Gemini Online اختياري.
- MARK مثبت وظهرت واجهته فعليا على جهاز المستخدم. إنشاء اختصار Desktop فشل بسبب OneDrive، لا يمنع تشغيل البرنامج. لم يصلح الاختصار بعد.
- Faster Whisper: كان غير مثبت؛ أوصى المساعد بتثبيته في venv، واختيار base لتخفيف الذاكرة أو small لدقة أعلى. نجاح التعرف على الكلام لم يؤكد.
- Piper: تأكد تثبيت المكتبة بظهور `Piper OK`. صوت عربي مقترح `ar_JO-clartts-medium` (أردني لا مصري). تشغيل الصوت نفسه لم يؤكد.
- Gemini: جرى إرشاد المستخدم للحصول على API Key من https://aistudio.google.com/app/api-keys وحفظه. اتصال Gemini الفعلي غير مؤكد. لا تطلب المفتاح أو تعرضه في صور. الاشتراك في ChatGPT Plus لا يشمل OpenAI API تلقائيا.
- External API Bridge: ثبت بالفعل على جهاز المستخدم. اختبار مستقل من CMD نجح في عرض `Enabled external services: weather`، ثم أرجع بيانات Open-Meteo حقيقية (11.1°C وقت الاختبار). استدعاء داخل JARVIS لم يؤكد، وظهر خطأ ذكره المستخدم `failed due to wrong entry method` من دون لقطة/سياق يحسم مصدره. لا تدّع أن السبب الأصلي أصلح.
- Avatar Manager v0.1 سُلّم، لا تأكيد على تثبيته أو تشغيله على جهاز المستخدم.
- Patch 001–020 سُلّم في آخر رد، لا تأكيد على تثبيته على جهاز المستخدم.

## 3. المسارات والأوامر
```text
%LOCALAPPDATA%\Mark-LVIII
%LOCALAPPDATA%\Mark-LVIII\Launch-Mark.cmd
%LOCALAPPDATA%\Mark-LVIII\app
%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe
%LOCALAPPDATA%\Mark-LVIII\app\config\api_keys.json
%LOCALAPPDATA%\Mark-LVIII\app\plugins\external_api_bridge.py
%LOCALAPPDATA%\Mark-LVIII\bridge-services.json
%LOCALAPPDATA%\Mark-LVIII\mark-tools-policy.json
%LOCALAPPDATA%\Mark-LVIII\Workspace
%LOCALAPPDATA%\Mark-LVIII\patch-backups\MARK-P001-020
%LOCALAPPDATA%\Mark-LVIII\app\config\custom_avatars
```
- افتح MARK بواسطة Win+R ثم مسار Launch-Mark.cmd. لا تشغل Install-Mark.cmd مرة أخرى لمجرد تحديث مكتبة.
- إعداد المحركات: SETUP → ENGINE & PROVIDERS → MY OWN SETUP، HEARING / THINKING / SPEAKING؛ أو GEMINI LIVE. أسماء الحقول تختلف بحسب الإصدار؛ تحقق من صورة أو الكود.
- تشخيص Whisper: `"%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe" -m pip install faster-whisper`
- تشخيص Piper: `"%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe" -c "import piper; print('Piper OK')"`
- لا تجمع أسرار المستخدم أو بيانات العمل الحساسة؛ تجنب إدخال بيانات حساسة في COMMAND أو رفع config الحقيقية.

## 4. الأرشيفات المسلّمة (مرفقة داخل حزمة الاستكمال)
1. Mark-LVIII-Windows-Installer.zip: المثبت الأول غير الرسمي، يحمل upstream main وقت التثبيت؛ ليس EXE جاهزا ولا يحتوي كامل المصدر. لا حاجة لإعادة تشغيله حاليا.
2. Mark-LVIII-External-API-Bridge.zip: إضافة REST HTTPS مستقلة، 12/12 اختبارات باستجابات محاكاة. خدمات weather وopenai_models وcustom_inference، مغلقة افتراضيا عند الإنشاء. GET وPOST للاستعلام/الاستدلال المعتمد فقط، حقول مسموحة وثابتة، مفاتيح من environment variables، منع redirects. لا OAuth ولا streaming ولا inbound server. openai_models يعرض الموديلات وليس محرك المحادثة. الاختبار الفعلي من CMD نجح قبل Patch 001–020.
3. Mark-LVIII-Avatar-Manager-v0.1.zip: Install-Avatar.cmd / Enable-3D.cmd / Undo-Avatar.cmd؛ LOOK → AVATAR MANAGER. PNG/JPG/WebP/GIF، MP4/WebM مبدئيا بحسب Qt codecs، OBJ/GLB هندسي بسيط بحد 2500 مثلث، FBX يحتاج تحويل GLB. حالات DEFAULT/LISTENING/THINKING/SPEAKING/SLEEPING، حجم وحركة صوتية بسيطة، لا textures أصلية ولا skeletal animation ولا lip sync حقيقي. 5/5 اختبارات installer synthetic فقط. تنبيه: Undo-Avatar قد يستبدل gui/window.py وgui/hud.py بنسخ قديمة، فلا تشغله بعد ترقيات لاحقة قبل فحص ترتيب التراجع ودمج التغييرات. لا تفقد Patch 001–020.
4. Mark-LVIII-Patch-001-020.zip: أحدث دفعة، تشمل كود mark_tools.py وexternal_api_bridge.py وinstall_patch.py وInstall/Undo-Patch.cmd والتوثيق والاختبارات. 29/29 اختبار محلي (شبكة ومتصفح محاكاة؛ Windows GUI/native model tool calling غير مختبر). لم تكن هذه الدفعة منشورة على GitHub عند إعدادها. عشرون بند نطاق داخل دفعة واحدة، لا 20 commit. لا تتجاوز التحقق من توافق الإصدار.

## 5. Patch 001–020: حالة التنفيذ والتحقق
اقرأ PATCHES.md وREADME.txt داخل الأرشيف. تم تحسين metadata (core tier/brief) وصيغ args للـBridge؛ مسار مباشر للأوامر typed داخل GUI قبل dispatch إلى المحرك؛ worker خلفي مع Qt log signal؛ workspace مقيد، إنشاء فولدرات وملفات، قراءة/list/stat، فتح HTTP(S)، بحث محادثات مُصدرة، سياسة model_read/model_write (false افتراضيا)، audit محدود، تثبيت بتوافق anchor ونسخ احتياطية وتراجع.

إجراءات القبول على جهاز المستخدم: أغلق MARK، فك أحدث ZIP، شغل Install-Patch.cmd، أعد فتح MARK. اختبر من خانة COMMAND داخل MARK وليس Windows CMD:
```
/mark help
/mark mkdir "Test Folder"
/mark create "Test Folder/note.txt" "Hello"
/mark read "Test Folder/note.txt"
/mark list
/mark stat "Test Folder"
/mark open_url https://example.com
/mark services
/mark weather 30.04 31.24
```
إذا كانت weather مفعلة، ينبغي ظهور نتيجة حقيقية. إنشاء الملف تحقق من عدم وجوده؛ إعادة الأمر قد تفشل عمدا لمنع overwrite. لا تُعلن أن فتح الرابط ثبت بمجرد قبول طلب المتصفح. بحث الرسائل من ملف UTF-8 مصدّر داخل Workspace: `/mark find_message "chat.txt" "Hello"` ليس قراءة حية للحساب ولا إثبات وصول رسالة. الأوامر المباشرة تظهر في log وليست ردودا صوتية. صلاحيات workspace ليست sandbox شامل للأدوات القديمة. إن ظهر Unsupported GUI revision لا تجبر التثبيت؛ اطلب gui/window.py بلا مفاتيح. Undo-Patch.cmd يرفض استرجاع الكود عند تغييرات لاحقة، ويحفظ إعدادات المستخدم وWorkspace.

مفتوح: إثبات نجاح التثبيت على Windows؛ إصلاح السبب الجذري لـWrong Entry Method؛ استدعاء طبيعي بالعربي والإنجليزي (لا يكتفى بـ/mark)؛ إصلاح اختصار OneDrive؛ اختبار المحركات والصوت؛ اختبار الـAvatar؛ ربط الرسائل الحية وقراءة حالة الإرسال عبر API/واجهة مصرح بها؛ Global permissions؛ Multi-Agent.

## 6. المواصفات المعتمدة للمساعدين المتعددين
المستخدم طلب عدة مساعدين في نفس التطبيق، شخصيات مستقلة وطريقة رد مميزة، تبديل بينهم، تشغيل متزامن وتوزيع task لكل مساعد، ويتعاملوا مع بعض. مواصفات مقترحة في الشات:
| Assistant | الشخصية | الدور | اللون المقترح |
|---|---|---|---|
| JARVIS | رسمي، هادئ، منظم، يحافظ على أسلوب الأصل | المدير والتوزيع والتحكم | أزرق |
| EDITH | مرحة واجتماعية | الرسائل والإشعارات والتواصل | سماوي |
| FRIDAY | عملية وسريعة ومباشرة | التنفيذ والملفات والإنتاجية | برتقالي |
| ULTRON | رخم، تنح، ساخر وناقد | المراجعة واكتشاف الأخطاء دون ضرر | أحمر |
| VISION | منطقي ومتزن | التحليل والبيانات | بنفسجي |
| KAREN | ودودة وصبورة | المواعيد والتذكيرات | أخضر |
الأربعة الأوائل طلبهم المستخدم صراحة؛ VISION وKAREN وتخصصاتهم وألوانهم اقتراحات المساعد. دعم Custom assistant، الاسم والشخصية واللهجة والصوت والـAvatar والمحرك والذاكرة والصلاحيات والPlugins لكل واحد. واجهة ASSISTANTS في Dock مع تشغيل/إيقاف واختيار ومراقبة مهام؛ Solo/Team/Council/Task/Auto/Custom. Shared Task Dashboard: تعيين مهمة، إيقاف، تعديل، نقل، نتيجة لكل مساعد. فصل ذاكرة كل مساعد عن الذاكرة المشتركة، لا مشاركة أسرار بين حسابات. المستخدمون الحقيقيون مستقلون عن شخصيات المساعد، حسابات وإعدادات وملفات خاصة ومشاركة مصرح بها. خصص لاحقا الحسابات والصلاحيات. خلفية تشغيل المساعدين لا تعني ستة نماذج محلية؛ queue وحصة موارد مشتركة، مع منع تعارض الماوس/الكيبورد والملفات. لا ادعاء نجاح action بلا تحقق.

## 7. توسيع الوظائف وHUD والإضافات
- الأدوات الأصلية التي تم فحصها: actions/file_controller.py يحتوي create_folder وغيرها؛ actions/browser_control.py يحتوي go_to وget_text وغيرها؛ actions/send_message.py يحتوي send_message ويجب التمييز بين started/done/unverified/failed. ظهور عجز عن إنشاء فولدر أو فتح رابط قد يكون اختيار أداة/ميزانية tool/schema/dispatch وليس عدم وجود الكود.
- اقرأ core/plugin_loader.py: `PLUGIN` dict مع parameters.type=OBJECT و`run(parameters, player=None, session_memory=None)`؛ `tier` و`brief` metadata. core/action_loader.py: `TOOL` dict مع handler. providers/schema.py يترجم declarations ويقلل الميزانية للمحركات المحلية. main.py يستدعي registry في مسارات live وlocal. ui.py واجهة JarvisUI و`write_log` يستخدم Qt signal. gui/window.py يحتوي `_send` و`_open_appearance`، وgui/hud.py رسم HUD. احرص على أن تدخل التغييرات فوق الموجودة بالفعل، بما في ذلك Avatar Manager.
- HUD: Avatar Manager Pro، lip sync حقيقي، dynamic HUD، Theme Manager، Floating Avatar، Mini Mode، Dashboard Editor، Plugin Store، Avatar Studio، Voice Studio؛ ألوان وشخصية خاصة لكل مساعد، تحسينات الحركة والأداء.
- AI: AI Hub (OpenAI/Gemini/Claude/Ollama)، Router، Offline Fallback، Deep Research، Coding/GitHub Manager، إدارة مفاتيح API، تحسين المصرية والذاكرة والـKnowledge Base.
- Office: Excel/VBA، Word/PowerPoint، PDF/OCR، ترجمة، File Organizer، Downloads، Clipboard، الإشعارات. Workflow Builder، Task Scheduler، Plugin Builder/Store، Update Manager، backups، Performance Manager، Security Center، سجل الإجراءات.
- Messaging: قراءة الرسائل المصرح بها، تحقق من حالة الإرسال الحقيقية المتاحة، فتح الروابط، إرسال/رد بعد موافقة المستخدم، Email/Calendar، Mobile Dashboard/Phone Link. لا تتجاوز سياسات المنصات ولا ترفع ملفات حساسة إلى API دون موافقة. تقييد الصلاحيات حسب المستخدم والمساعد، موافقات على حذف/إرسال/تثبيت/إجراءات حساسة، ومنع تنفيذ تعليمات خارجية غير موثوقة كأوامر المستخدم.
- بدائل Academy المقترحة: WhatsApp عبر تكامل مصرح به؛ Telegram Bot API (ليس وصولا عاما لكل رسائل الحساب)، Gmail OAuth، Calendar API، Screen Agent عبر Playwright+OCR+Vision، Face Lock عبر Windows Hello، Gesture Control عبر MediaPipe، Holo Desk، Planet Watch، Game Updater، Smart Lights عبر Home Assistant، 3D Printer عبر OctoPrint. توفر الوظائف وتكاليفها تعتمد على الخدمة والجهاز. ذكر سابقا أن المطور يختبر 28 إضافة Academy لكن القائمة الكاملة غير متاحة علنا. رابط العضوية: https://whop.com/fatihmakes/products/fatihmakes-academy/ . الأسعار السابقة المذكورة $14.99/$29.99/$39.99 شهريا ليست مضمونة حاليا، أعد التحقق إن سئلت عنها. لا تدّع أن البدائل منفذة.

## 8. خارطة الـ200 Patch
| النطاق | الهدف | الحالة |
|---|---|---|
| 001–020 | إصلاح الأخطاء والأدوات وتوسيع التحكم | Preview سُلّم؛ قبول Windows معلق |
| 021–040 | Multi-Assistant Engine | التالي |
| 041–060 | الشخصيات والأصوات والذاكرة | مخطط |
| 061–080 | Task Orchestrator وCouncil Mode | مخطط |
| 081–100 | HUD وAvatar Studio | مخطط |
| 101–120 | بدائل Academy Plugins | مخطط |
| 121–140 | الإنتاجية والتواصل | مخطط |
| 141–160 | AI Hub والمحركات | مخطط |
| 161–180 | الحسابات والصلاحيات والأداء | مخطط |
| 181–200 | اختبارات وتحديثات ومثبت نهائي | مخطط |

## 9. أمر الاستكمال للشات الجديد
اقرأ ملف HANDOFF كاملا واستخرج الأرشيفات. استكمل MARK LVIII المستقل من Patch 001–020 دون إعادة المشروع أو المساس بمشاريعي الأخرى. راجع ملفات الكود والاختبارات الفعلية، افصل قبول Windows غير المؤكد عن الاختبارات المحلية، أصلح أي تعارض مع Avatar Manager أو External API Bridge، ثم نفذ فعليا Patch 021–040 (Multi-Assistant Engine: الشخصيات الست، اختيار وتفعيل المساعدين، السياقات والذاكرة والإعدادات المستقلة، محرك مشترك، طابور المهام وحدود الصلاحيات). جهز ZIP تراكمي متوافق يحافظ على الدفعة السابقة والبيانات، واختبر كل تغيير بقدر الإمكان. اذكر النتائج والقيود بدقة، وأرفق زر Next لاستكمال 041–060. لا تستخدم بيانات حسابات أو API keys، ولا تدّع تثبيت أو اختبار Windows غير منفذ. لا تكتب في مستودع غير مصرح به. عند ضرورة بيانات من جهاز المستخدم اطلب فقط الملف/الخطأ المحدد دون أسرار. 


## قرار التسمية وتخصيص الأسماء (16 ديسمبر 2026)
- اسم المشروع BATMAN 1.0، المستودع Batman-1.0. اسم المنتج لا يغير مسار تثبيت MARK الحالي في هذه المرحلة.
- لكل مساعد معرف ثابت لا يتغير عند إعادة التسمية، واسم عرض قابل للتعديل واسم ينطق به ويعرف نفسه به، وشخصية وصوت ولهجة منفصلة.
- Wake Word مخصص لكل مساعد هدف لاحق؛ يجب فصل اسم العرض عن محرك التنشيط وتوضيح الكلمات المدعومة فعليا.
- كل باتش جديد يحفظ في المستودع مع كوده واختباره وملف handoff وCommit مستقل؛ حزم ZIP التراكمية عند اكتمال دفعات قابلة للتثبيت.

## Current import status (2026-12-16)
All 35 manifest paths and handoff/020.md verified on main. Original source, tests and release ZIPs present. 46 local tests passed; Windows acceptance remains pending. Original six local commits are documented, not imported as identical remote commit IDs. Read CONTENTS_CHECKLIST.md and handoff/IMPORT-VERIFICATION.md for exact evidence. No new patches started during import.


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


## A04b — phone audio protocol hardening
The `/ws/phone-audio` endpoint now rejects empty PCM frames, odd-byte payloads and frames above 64 KiB before enqueueing. The normal browser frames (approximately 2–8 KiB) remain within the limit. Added Windows CI tests for unauthenticated command rejection, invalid WebSocket token, valid PCM16 queueing, and malformed/oversized frame rejection. CI must pass before marking A04b complete. No physical phone/microphone test is claimed; the user must run the real-device checklist after the workflow passes.


## 19 December 2026 · A04 Qwen3 Windows acceptance result

- Windows run [50464935656](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464935656) completed successfully: all three English arithmetic prompts, all three Arabic Egypt-capital prompts, and all three context-retention prompts passed against actual local Qwen3 weights with Ollama cloud disabled.
- Observed replies: English `42`; Arabic `القاهرة`; context `LIME-27`. The three Arabic responses took about 128–154 seconds; English about 32–47 seconds; context about 76 seconds. This is hosted Windows CI performance, not the owner's RTX 3050 benchmark.
- Run [50464930916](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464930916) remains a recorded failure: after a timeout retry, Qwen returned `قاهرة` (without the expected definite article) in all three Arabic cases, so the semantic assertion correctly failed. This was not a timeout-only false alarm.
- A04 provider validation is now green on run 50464935656. A04b protocol validation is green on run 50464607097. Physical Android pairing, live microphone, interruption and disconnect cleanup remain unverified until tested on the owner's devices.
- P027/P028 are still candidate changes only. Reconcile them onto current main; do not cherry-pick their stale base. Next execution stage: apply runtime identity and Batman branding (P027), then six-profile restart-boundary selector (P028), with regression and actual Qt evidence.


## 19 December 2026 · P027/P028 implementation and CI acceptance

- Implemented on `qa/p027-p028-autonomous`, PR [#1](https://github.com/clawahmed-web/Batman-1.0/pull/1).
- P027 unifies the selected profile identity across the desktop window, assistant-name reader and Gemini Live system instruction. BATMAN 1.0 branding replaces the upstream MARK LVIII title. Name edits persist by profile ID and apply after restart; persona text is a style preference only and cannot change safety or permissions.
- P028 adds a six-choice desktop header selector (JARVIS, EDITH, FRIDAY, ULTRON, VISION, KAREN), restart notice, and explicit shared-memory disclosure.
- CI run [50467659864](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467659864) passed both jobs. Compile + regression: 44 tests passed in each of three runs (132 successful executions; four A04-specific FastAPI tests intentionally skipped in this dependency-free suite). Actual Qt MainWindow was launched and captured three times; selector count/IDs, persisted VISION selection and frozen current runtime identity all verified.
- Duplicate PR validation run [50467664982](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467664982) also passed both jobs. Screenshot artifact: [BATMAN-P028-real-Qt-screenshots](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467659864/artifacts/17300794372).
- P029 now isolates memory and session summaries by profile. Concurrent multi-agent sessions and live switching remain unimplemented. Physical Windows owner-device acceptance remains separate.
- Next implementation unit: P029 — isolate conversation memory by stable assistant profile ID, preserving the existing default memory data and providing a safe, non-destructive migration/rollback path.


## 19 December 2026 · P029 profile-memory isolation — CI passed

- PR [#2](https://github.com/clawahmed-web/Batman-1.0/pull/2) implements per-profile memory stores at `memory/profiles/<profile-id>/long_term.json`.
- All memory APIs now resolve by registered stable profile ID: load/save/update, recall search, memory-panel listing/forget, session-summary save and one-time pop. Default calls use the process-cached active profile, matching the restart boundary from P027/P028.
- Legacy `memory/long_term.json` is copied atomically into JARVIS's namespace on first JARVIS access; original remains untouched. Other assistants get independent empty stores. Unknown profile IDs are rejected. Profile writes use temporary-file replacement.
- Initial run [50468041961](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468041961) caught a test query mismatch (underscore vs normalized spaces); the test was corrected to query the normalized key term. No production search behavior was weakened.
- Passing run [50468115388](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468115388): compile and 49-test suite passed three times (45 passed + 4 intentional A04-specific skips per run); actual Qt MainWindow captured three times. Screenshot artifact [BATMAN-P028-real-Qt-screenshots](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468115388/artifacts/17301024314).
- No encryption is added; files remain plaintext on the local installation as before. No multi-agent orchestration or automatic memory sharing is implemented.
- Next P030: permission/consent foundation — per-operation approval, scoped Always Allow by recipient assistant and permission category, revocation, and no silent cross-assistant transfer. Audit existing tool/action paths before enforcement.


## 19 December 2026 · P030 permission consent — implementation validated

- PR [#3](https://github.com/clawahmed-web/Batman-1.0/pull/3) adds a fail-closed human consent gate for cross-assistant sharing.
- Default is a new approval for each operation. Persistent grants are keyed by exact sender profile + recipient profile + scope; no recipient-wide or global grant.
- Scopes eligible for persistent grants: memory, tasks, files, conversation_context. File sharing is not filesystem/device access. adult_fantasy is always once-only.
- Consent banner identifies both assistants and scope, and offers Allow Once / Always Allow / Deny. Permission Manager lists and revokes each grant. No UI = deny. Only one pending request, 90-second expiry.
- Metadata-only audit; payload is never persisted to audit. Grant store uses atomic writes. No encryption claim.
- CI run [50469532976](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469532976) passed: 58-test suite × 3 (54 pass + 4 intentional A04-specific skips per run), plus actual Qt MainWindow and consent UI captured three times. Artifact [BATMAN-P030-consent-and-profile-UI](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469532976/artifacts/17302276668).
- Initial UI runs exposed and fixed the PermissionManagerOverlay layout lifecycle and row-widget ownership; the final run verifies a visible REVOKE button and successful revocation.
- No actual Agent Communication Hub transfer is wired yet; P030 provides the consent gate only. Next P031 must call request_share before any cross-assistant data transfer.


## P030 final cross-platform acceptance — 19 December 2026

- Final CI [run 50469942176](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176) passed all three jobs: Linux regression, Windows memory/permission regression, and actual Qt UI capture.
- Linux: 58 tests × 3 (54 pass + 4 intentional A04-specific skips per run).
- Windows: P029 memory suite (5 tests) + P030 consent suite (9 tests), both repeated 3 times: 42 successful test executions total. The first Windows run exposed Unicode emoji in memory diagnostic print statements; these were replaced with ASCII-safe diagnostics and the final Windows run passed.
- Actual Qt: P028 MainWindow + P030 consent/permission manager capture passed 3 times. Artifact [BATMAN-P030-consent-and-profile-UI](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176/artifacts/17303150220).
- P030 is ready to merge. P031 remains the first patch that wires request_share into actual assistant-to-assistant transfers.


## P030 merged and P031 implementation candidate — 19 December 2026

- P030 merged to main: `677d9e04783a9b888021fcb222d3f98bc2195aa0`. Final acceptance run [50469942176](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176) passed Linux, Windows security regression and actual Qt captures.
- P031 branch `qa/p031-agent-communication-hub` adds the AgentHub routing foundation and six focused tests. All cross-profile transfers route through P030 consent with exact sender, recipient and scope. Payloads are in-memory only, JSON-safe and limited to 64 KiB; recipient registration is rechecked after approval.
- P031 CI is pending. No production assistant adapters, live multi-agent dispatch, simultaneous tasks, or OS file/device access are claimed.
- After P031 CI acceptance, P032 should connect trusted runtime adapters to AgentHub and verify independent assistant context plus concurrent task lifecycle. Do not bypass the permission gate.


## P031 accepted — 19 December 2026

- Merged to main as `7ace3034ee9e577f883ffecf5eebe5d76905bd81` after [CI run 50470252463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50470252463) passed Linux full regression (64 tests × 3; four intentional skips per run) and Windows P029/P030/P031 tests (20 tests × 3).
- The AgentHub routes all cross-profile message/task/memory/file transfers through P030 consent, validates JSON-safe payloads up to 64 KiB, snapshots before approval and rechecks recipient registration at delivery.
- No built-in model adapters or autonomous assistant loops are yet wired. P032 is bounded concurrent task scheduling and lifecycle management; later work must connect actual model/provider instances.


## P032 candidate — 19 December 2026

- Branch `qa/p032-agent-task-runtime` adds bounded concurrent task scheduling with explicit per-profile handlers and task lifecycle Futures.
- All task submission passes through P031 AgentHub and P030 consent; queue capacity and worker count are bounded. No persistent task queue or auto-approval.
- Four tests and a three-pass Linux/Windows CI workflow are added. Acceptance is pending.
- The scheduler is not yet connected to the desktop live provider; no production multi-assistant model routing is claimed. P033 is provider/runtime adapter integration with profile-specific prompts and isolated contexts.


## P032 accepted — 19 December 2026

- Merged to main as `25304f70e9d56563a7bf14f15588a8b88d9668ff` after [CI run 50470576849](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50470576849) passed Linux 69 tests × 3 (four intentional A04 skips each pass) and Windows P029–P032 security/runtime tests (25 tests × 3).
- Scheduler provides bounded concurrent execution, task IDs/status/Futures, queue caps, and shutdown resolution. All cross-profile tasks still require P030/P031 consent.
- P033 is provider integration: connect trusted per-profile adapters to actual provider instances and isolated conversation context. Live profile switching is not yet claimed.


## 19 December 2026 · P033 candidate handoff

Current main baseline: `12d3b48ac4480fddf41b28352132469493c8f7cf` (P032). P033 is isolated on `qa/p033-agent-provider-dispatch` and adds provider-backed recipient handlers, per-profile volatile task context, recipient-specific persona/memory, bounded text-only requests, and six tests. The provider is obtained from the existing selected LLM provider configuration; no API key is copied to source or logs. Each handler reads only the recipient profile's memory and does not receive tool declarations. 

P033-specific CI passed in [run 50476390399](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476390399): Linux 75 tests × 3 (four intentional skips per pass); Windows P029/P030/P031/P032/P033 suites 5 + 9 + 6 + 5 + 6 tests × 3. Local test execution was not available in this session. A separate repository-wide PR UI workflow is still running; do not merge until it completes. Next: P034 desktop delegation UI and task status/result presentation, retaining explicit P030 consent and P032 bounded execution. Physical laptop, microphone, Android pairing and avatar checks remain separate acceptance work.


## 19 December 2026 · P033 merged; P034 candidate

- P033 PR [#6](https://github.com/clawahmed-web/Batman-1.0/pull/6) merged to main as `60b65e58517cc7e03a230b28e752ea2a04019f75`.
- The PR-head P033 workflow [50476481585](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476481585) and P027–P030 real-UI regression workflow [50476481630](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476481630) both completed successfully.
- P034 branch: `qa/p034-desktop-agent-task-panel`. Added the desktop ASSISTANT TASKS header action, Qt task panel, bounded task board, and explicit P030 consent UI binding. Tasks remain text-only and route through P032/P031/P030.
- Validation added: five board tests and one offscreen Qt panel smoke test; full Linux regression ×3 and Windows task-board/dispatch/UI tests ×3 are configured. Do not accept until the workflow completes.
- Limit: the hosted Qt smoke test is not an owner's physical-device acceptance. No live phone, microphone, or hardware behavior is implied.


## 19 December 2026 · P034 merged; P035 candidate

- P034 PR [#7](https://github.com/clawahmed-web/Batman-1.0/pull/7) merged to main as `d1808ddf0db2776e8c772ebe3fbdbbb01efb7535`.
- P034 Linux full regression and Windows focused suites passed three times in [run 50497637070](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497637070).
- Companion actual UI capture, Windows memory/permissions, and regression all passed in [run 50497637098](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497637098).
- P035 branch: `qa/p035-task-lifecycle-controls-main`. Implements permission-request ID propagation, pending-approval cancellation, terminal-only retry, stale terminal history cleanup, and UI controls.
- Safety boundary: tasks already approved/running cannot be force-cancelled. Retry always creates a fresh consent request.
- Validation pending: full Linux regression ×3 and Windows lifecycle/dispatch/UI tests ×3. No local laptop or live model execution is claimed.


## 19 December 2026 · P035 merged; P036 candidate

- P035 PR [#8](https://github.com/clawahmed-web/Batman-1.0/pull/8) merged to main as `4c4fd0b6c03107d390b72cce636fdd49adec1184`.
- All P035 Linux and Windows lifecycle checks passed in [50497997235](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497997235); companion desktop, runtime, security and UI workflows also passed.
- P036 branch: `qa/p036-private-task-history-main`. Introduces SQLite-backed metadata-only task history with bounded capacity, startup recovery to `interrupted`, explicit retention pruning, and clear-all control.
- Privacy boundary: persisted fields are task ID, sender/recipient profile IDs, status, and timestamps only. No task payload, prompt, result, conversation, key, or credential is written.
- Desktop task panel wires the store and exposes retention and clear controls. Six focused storage tests and three-pass Linux/Windows CI are included.
- Physical owner-device acceptance and real model/voice operation remain separate; hosted CI does not establish those.


## 19 December 2026 · P036 merged; P037 candidate

- P036 PR [#9](https://github.com/clawahmed-web/Batman-1.0/pull/9) merged to main as `6f51f56c8fb256ddcd01dce7e6aac2991fe30a66`.
- P036 Linux and Windows suites passed in [50503702568](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503702568) and [50503698020](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503698020); companion task-panel, lifecycle, and UI/security workflows also passed.
- P037 branch: `qa/p037-interrupted-task-recovery-main`.
- Adds a manual recovery path for metadata-only interrupted task records. The old task payload is not stored; users must enter replacement text. Resubmission creates a new task and follows the ordinary P030 consent path.
- Recovery is restricted to interrupted records owned by the active sender profile. No background replay or implicit approval is added.
- Focused tests and Linux/Windows three-pass workflow are in place. Wait for both jobs before merge.


## 19 December 2026 · P037 merged; P038 candidate

P037 PR #10 merged to main as `0c3169d888a7b82dcb603f6bab1c77b9739450b5`. Latest-SHA P037 Linux and Windows suites passed, along with P034 and P035 companion checks.

P038 branch: `qa/p038-task-history-search-delete`.
- Sender-scoped task-history search and status filter.
- Individual deletion of owned terminal records only; active and cross-profile records are protected.
- Metadata-only persistence remains unchanged.
- Await focused Windows and full Linux CI before merge.


## 19 December 2026 · P039 candidate — safe task-history export

- Adds an explicit Save As action for JSON or CSV export of the active assistant's filtered history.
- Export schema is allow-listed to task ID, sender profile, recipient profile, status, and timestamps only. Task text, prompts, model results, and conversation content are excluded.
- CSV cells beginning with spreadsheet formula prefixes are escaped to reduce formula injection risk.
- Implements profile-scoped retention/clear store methods invoked by the P038 board; clearing affects only terminal records owned by the active sender and preserves active work.
- Requires full Linux regression ×3 and focused Windows export/history + Qt UI tests ×3 before merge.


## 19 December 2026 · P039 merged; P040 candidate

P039 PR [#12](https://github.com/clawahmed-web/Batman-1.0/pull/12) merged to main as `79ff376b847916bdfdb8544d1ce36ac08ddfd438`. Linux full regression and Windows focused history/UI tests passed three times each. JSON/CSV export is metadata-only and requires an explicit Save As action. No physical owner-device acceptance is claimed.

P040 completes task-history status filtering by exposing all lifecycle states, including requesting approval, awaiting approval, and running. Require Linux regression ×3 and Windows task-panel tests ×3 before merge.


## 19 December 2026 · P040 merged; P041 candidate
- P040 merged as `c0858b9408f25fb587575acf93cd7eb06a01e617`; Linux and Windows test jobs both passed three repetitions.
- Current branch baseline: `c0858b9408f25fb587575acf93cd7eb06a01e617`.
- P041 branch `qa/p041-avatar-appearance-foundation` adds a profile-scoped appearance configuration store for the future full-body humanoid editor. It does not add a 3D model or claim rendering.
- CI gate: Linux full regression ×3 and Windows focused P041 suite ×3. Physical phone/microphone testing remains owner-device acceptance, not a CI claim.


## 19 December 2026 · P041 merged; P042 candidate
- P041 merged as `75d8b2fe2e215c3a3e52bd75c7d201b1c6c82e6e`; Linux and Windows focused P041 tests passed ×3.
- A02 run [50508300241](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50508300241) exposed a source packaging omission: the extracted Windows copy lacked `app/core/runtime_identity.py`, causing the real GUI import to fail.
- P042 branch `qa/p042-alpha-package-runtime-modules` adds the missing runtime module and the P041 appearance profile module to the Alpha allow-list, with fixture assertions.
- A02 acceptance remains open until a new main-branch clean-package GUI run succeeds three times.


## 19 December 2026 · P042 merged; P043 candidate
- P042 merged as `2c90da54d3791e110b3f8ea25184f680badbaa43`.
- A02 run [50508757335](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50508757335) confirmed P042's package build, fresh extraction/checksums and dependency install, then failed at the next omitted import, `core.permissions`.
- P043 branch `qa/p043-complete-alpha-extension-inventory` adds all 13 project-added Python extension modules absent from the pinned upstream manifest and asserts every one is packaged.
- A02 remains open until the post-merge Windows GUI launches pass three times.


## 19 December 2026 · P043 merged; P044/P045 in progress
- P043 merged as `ec67e9b08818b87cdcb5aa72f65da1dffaf9120e`; A02 run [50509177461](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50509177461) passed source build, three clean extracts, dependency installation and three actual GUI launches.
- A03 run [50509177416](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50509177416) built the portable artifact but the smoke script waited for obsolete `MARK LVIII` branding while the live window title was `JARVIS — BATMAN 1.0`.
- P044 PR #17 hardens phone audio lifecycle and diagnostics; CI pending.
- P045 corrects the A03 smoke assertion and setup README; require a fresh three-launch A03 run.


## 19 December 2026 · P044 merged; P045 candidate
- P044 PR #17 merged as `d43de6660c70c78946b245598e26229052adeb36`.
- P044 CI: Linux full regression ×3 and Windows A04b dashboard suite ×3 passed; P027–P030 companion UI regression passed.
- Phone audio now reports authenticated stream health, rejects expired tokens and concurrent mic streams, counts dropped/invalid frames, flushes buffered audio on disconnect and restores desktop mic through a sentinel.
- Physical Android mic, Wi-Fi, speaker playback and interruption remain untested on the owner's devices.
- P045 updates A03 smoke assertion to match `JARVIS — BATMAN 1.0`.


## 19 December 2026 · P045 merged; P046 candidate
- P045 PR #18 merged as `a1cc4df27eed0ede4a7e127dba4f3c0b10b32a6d`; Linux full regression, Windows portable tests ×3 and companion UI checks passed.
- P045 corrected the A03 smoke title assertion to `BATMAN 1.0`; a fresh A03 clean launch is still pending.
- P046 branch `qa/p046-phone-mic-dashboard-health` adds mobile dashboard mic status and counters from the authenticated P044 endpoint.


## 19 December 2026 · P046 merged; P047 candidate
- P046 PR #19 merged as `021115cf800719bd3149d154023489ac4f33da17`; Linux full regression, Windows dashboard tests ×3 and companion UI capture passed.
- Mobile dashboard exposes MIC OFF/LIVE/BUSY, received/dropped/invalid counts and queue depth from the authenticated P044 endpoint.
- P047 branch `qa/p047-phone-mic-level-meter` adds transient RMS/peak input level and a visual meter; no audio is persisted.
- Owner-device Android microphone, Wi-Fi, speaker playback and interruption acceptance remains open.


## 19 December 2026 · P047 merged; P048 candidate
- P047 PR #20 merged as `de422fa940fd9b0516d9dbdd93058e690e97c588`; Linux full regression ×3, Windows phone-audio/dashboard suites ×3 and companion UI checks passed.
- A02 run [50510690034](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50510690034) passed three source extractions and real desktop launches.
- A03 run [50510689992](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50510689992) passed portable packaging and three clean executable launches.
- A04 integration and phone audio suites passed; the actual Ollama/Qwen3 weights exercise remains pending.
- P048 branch `qa/p048-phone-speaker-self-test` adds local speaker playback diagnostics; physical phone testing remains owner acceptance.


## 19 December 2026 · P048 merged; P049 candidate
- P048 PR #21 merged as `9da7129390620efba1e24b074b84ae0a2f85eca6`; Linux full regression ×3, Windows speaker UI tests ×3 and companion UI capture passed.
- P049 branch `qa/p049-pinned-avatar-creator-pack` pins VRM Avatar Maker `1435345c66da752e0e7a3b6cbae2c09bb1766c98`; MIT editor, CC0 avatar assets, vendor notices retained.
- The optional pack is about 158 MB uncompressed and is not included in the base installer. The workflow builds and publishes it as a separate release asset.
- A02/A03 clean Windows packaging passed; A04 provider test with actual Qwen3 weights remains in progress.


## 19 December 2026 · P049 merged; P050 candidate
- P049 merged as `ce6eee0b32f62dc90a6d879cf3f902c2a0521dc3`; GitHub Release [avatar-creator-pack-v1](https://github.com/clawahmed-web/Batman-1.0/releases/tag/avatar-creator-pack-v1) published successfully.
- Pack SHA-256: `05c2ddf57566fb59ccdc72e8d8820615e477857e0a7a4b550414b42232d85f83`; compressed size 136,023,544 bytes.
- P050 adds the local installer with checksum verification, safe ZIP extraction, atomic replacement and explicit opt-in. Adds module to Alpha and portable manifests.
- P051 will launch the editor locally and save VRM files by assistant profile.


## 19 December 2026 · P050 merged; P051 candidate
- P050 merged as `f071ebd1c0628023027245721cf0f7e7d18791b3`; checksum-verified pack installer included in source and portable manifests. Linux full regression and Windows installer/build suites ×3 passed.
- P051 branch `qa/p051-vrm-avatar-creator-integration` adds AVATAR STUDIO, a loopback-only static editor server and per-profile VRM model storage/validation.
- Imported models are stored separately for six assistant profiles; in-app 3D rendering is the next patch, not yet complete.


## 19 December 2026 · P053 merged; P054 candidate
- P053 merged as `6be3050050af0311ca8824c2de634711554a0f88`; Linux regression, Windows preview/server/dialog/source/portable suites and companion UI capture passed.
- Review identified P051 dialog startup bug: `self.server` accessed `self.models` before the store was initialized. P054 corrects the order and adds an actual offscreen Qt dialog construction/close test.
- P053 preview remains in a local browser window; it is not yet embedded in the main BATMAN HUD.


## 19 December 2026 · P055 candidate
- Adds the in-app full-body VRM preview dialog using PyQt6-WebEngine; no third-party model upload or cloud rendering.
- Adds the WebEngine dependency and required runtime files to the Windows portable package gate.
- A browser fallback remains available when WebEngine is missing in a source environment. Linux regression and Windows dialog/portable packaging tests are pending ×3.
- Main HUD replacement and full-body facial/body animation remain future work.


## 19 December 2026 · P056 candidate
- Adds per-profile USE AS MAIN AVATAR action and embeds the local full-body VRM view in the main HUD stack.
- RETURN TO HOLOGRAM restores the original head; camera/video interruptions return to the active avatar visual.
- MainWindow owns and stops the local preview server on restore or shutdown.
- Automated Linux and Windows widget tests are pending ×3. Physical VRM/GPU rendering on the owner's Windows PC remains unverified.


## 19 December 2026 · P057 candidate
- Connects the main window SPEAKING/idle state to the full-body VRM HUD widget.
- Animates the VRM `aa` expression while speech is active and resets it at speech end; applies state after WebEngine page load if needed.
- No audio capture or persistence. This is not phoneme-level lip sync.
- Requires Linux regression ×3 and Windows avatar widget tests ×3 before merge.


## 19 December 2026 · P058 candidate
- Adds periodic VRM blink expression and subtle breathing motion to the full-body preview.
- Preserves speech-reactive mouth animation and head idle movement.
- No raw audio processing, remote rendering or emotion inference.
- Requires Linux full regression ×3 and Windows avatar preview tests ×3.


## 19 December 2026 · P059 candidate
- Adds RESET VIEW controls to AVATAR preview and main HUD.
- Camera position and orbit target reset in the local page; no VRM reload or server restart.
- Adds JavaScript hook and Qt button regression coverage.
- Requires Linux regression ×3 and Windows avatar tests ×3.


## 19 December 2026 · P060 candidate
- Adds atomic, profile-scoped full-body HUD preferences in `hud_selection.json`.
- Restores the current runtime profile's saved VRM on startup.
- RETURN TO HOLOGRAM disables that profile's full-body selection; app shutdown preserves it.
- VRM deletion clears the preference. Invalid preference data fails closed.
- Requires Linux full regression ×3 and Windows model-store/Qt tests ×3.


## 19 December 2026 · P061 candidate
- Integrates AvatarProfileStore's per-profile expression setting with AVATAR STUDIO, local preview and main HUD.
- Adds neutral/happy/thinking/concerned/focused selector; settings persist independently per assistant.
- Applies standard VRM expression mappings at restrained weights and preserves speech/idle animation.
- Requires Linux full regression ×3 and Windows avatar/profile tests ×3.


## 19 December 2026 · P062 candidate
- Adds RELOAD MODEL buttons to in-app preview and main HUD.
- Handles WebGL renderer creation failure and graphics context loss with user-visible status.
- Reload reuses the local preview endpoint; no cloud request or model reimport.
- Requires Linux full regression ×3 and Windows avatar tests ×3.


## 19 December 2026 · P063 candidate
- Auto-fits camera and orbit target to the imported VRM's world-space bounds.
- Adjusts clipping planes, zoom limits and floor footprint to model dimensions.
- RESET VIEW restores the computed fit.
- Requires Linux full regression ×3 and Windows avatar preview tests ×3.


## 19 December 2026 · P064 implementation started

- Current accepted baseline: main 5788746ca336525dfa990d25df7f0769d78664c0 (P063 merged via PR #36; its P053–P063 companion workflows reported success).
- PR #11 / P038 is historical and already merged; current project progress is P063, not P038 or P044.
- P064 branch: qa/p064-aspect-aware-vrm-camera-fit.
- Scope: correct camera framing for different viewport aspect ratios and avatar dimensions; retain local-only rendering and per-profile settings.
- Automated tests and Windows/physical-device visual acceptance are pending. Do not merge until CI passes on the PR head.


## 19 December 2026 · P065 profile selector copy repair

- Current main already includes P027/P028 identity and selector behavior, P029 isolated memory/session stores, and P030 scoped permissions. The old P027/P028 candidate commits are stale and must not be cherry-picked.
- P065 corrects the profile selector tooltip and selection log, which incorrectly said memory was shared after P029 had shipped separate stores.
- The selector remains next-startup only; no live profile switching or concurrent assistant sessions are introduced.
- Actual UI capture now asserts the separate-memory disclosure. Require three Linux regression runs, three Windows profile-memory runs and three GUI captures before merge.


## 19 December 2026 · P052 retest after P065

- P065 merged as `18e640e4f68fef421f942cb3bda1a645b2ec44d3`; the profile selector now correctly states that each assistant has separate memory, and its Linux/Windows/UI suites passed.
- The previous P052 PR became dirty because both patches appended to the same handoff/roadmap files. P052 has been reapplied on `qa/p052-qwen3-after-p065`, directly based on the P065 mainline.
- Preserve the Arabic variants matcher, 360-second request timeout, 60-minute Ollama job budget and PR-triggered actual-weight Qwen3 validation. Do not accept A04 until the full local-model job passes.


## 20 December 2026 · Current handoff — P074

- Current main after P072/P073: `8e2f9a025d040c6c9e4b8c5606a5881054eeff81`.
- P074 PR #52: https://github.com/clawahmed-web/Batman-1.0/pull/52
- Branch: `qa/p074-avatar-appearance-editor`.
- Scope: AVATAR STUDIO controls for body/face presets, hair/outfit preference, height/shoulders/waist/musculature, and hair/eye/skin/outfit colors; persist via `AvatarProfileStore` per assistant. Compatible body/face bone mapping and named material color mapping only.
- Validation: dedicated Linux + Windows Qt workflow, three repetitions. Do not merge until the latest head's jobs pass. Actual Windows owner-PC VRM visual review remains outstanding.
\n\n## 20 December 2026 · P075 handoff\n- P074 merged as `e3e39b77cd41ab9aeb945dcbfbcef88380d53abd`; latest Windows and Linux jobs passed on tested head `30993600210adf36606b58ff0a6d6a16d6555933`.\n- P075 branch: `qa/p075-vrm-capability-inspector`. Adds active-model inspection for bones, expressions, meshes and materials; preview reports only detected capabilities.\n- Hair/outfit mesh replacement remains unsupported, not simulated. Await P075 Linux/Windows workflows ×3 before merge.\n\n\n## 20 December 2026 · P076 handoff\n- P075 merged as `1203441398f0727f9d36af4e0aab85818dc146c2`; Linux and Windows workflows passed, focused suites ×3.\n- P076 branch: `qa/p076-vrm-asset-manifest`. Adds profile-scoped licensed GLB accessory catalog with SHA-256 verification, no external resource URLs, and optional model compatibility hash.\n- Important limitation: cataloguing is not rendering. Assets are explicitly `catalogued_not_attached` until a safe model-specific attachment/mapping workflow is implemented and visually accepted.\n- Await Linux and Windows checks ×3 before merge.\n

## 20 December 2026 · Current handoff — P083 merged

- Current main: `33566af97535858859486199fc79aabaeb9da600`.
- P083 PR #63 merged after the dedicated Linux and Windows workflows both passed the focused accessory preview regressions three times.
- P083 provides transient live preview of accessory XYZ position, rotation, scale and humanoid anchor changes. It uses the same profile/model-bound validation as saved mappings; persistence remains explicit via APPLY / SAVE POSITION.
- P077–P082 merged status and limitations are recorded in `PATCHES.md`.
- No arbitrary clothing/hair mesh replacement, skinned-mesh retargeting, or collision detection is claimed.
- Owner-PC visual acceptance with a real VRM and compatible GLB remains outstanding. Do not label CI or static UI contract tests as device visual acceptance.
- P084 has not started. Select scope after reviewing the next real user-facing gap in the current Avatar Studio; prefer functional visual feedback and test it on Linux/Windows before merge.
- Four-hour focused delivery model remains the planning target, not a claim of continuous unattended execution.

## 20 December 2026 · Current handoff — P088 merged

- Current main: `034371b23c9bbff97ee25b1e583e2dc82957f165`.
- P088 PR #70 merged after exact-head Ubuntu and Windows workflows passed three focused regression repetitions per platform.
- P084–P088 accessory editor lifecycle now covers persisted transform restoration, explicit discard, saved/unsaved status, reset after attach/removal, and neutral transform controls after removal.
- P088 CI is not owner-device visual acceptance. Test with an actual VRM and compatible GLB on the owner's Windows PC before claiming visual acceptance.
- P089 has not started. Review a concrete remaining runtime gap and add behavior-level tests before implementation.
- Four-hour focused delivery model remains a planning target, not a claim of continuous unattended execution.


## 20 December 2026 · Current handoff — P089 merged

- Current main: `66ecf579fc150ea313f512c3ec9498ee0dc99d28`.
- P089 PR #72 merged after dedicated Ubuntu and Windows persona-library tests passed three repetitions each on the exact PR head.
- The persistent Persona Library storage/API exists. The UI manager and apply-to-assistant flow are the next unfinished slice (P090).
- Persona remains separate from Avatar, assistant identity, voice and memory.
- P089 does not constitute owner-device acceptance.
- Four-hour focused delivery model remains a planning target, not a claim of continuous unattended execution.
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

# BATMAN 1.0 — استكمال الشات / Handoff

## 18 December 2026 · A04a integration checks

[A04a](handoff/A04a.md) adds Windows provider and local Qwen3 tests. Three local runs passed 38 regression and four integration tests each. Verify Windows evidence before accepting any additional features. A04 remains open.

## 18 December 2026 · A03 Windows packaging verified

The build at 938eb10 passed 38 tests three times, three native setup launches and clean exits in [run 50257829463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50257829463). The A02 appearance check confirmed the existing animated head and three saved accents. See [A03 evidence and limits](handoff/A03.md), [file hashes](handoff/evidence/A03/verification.json), [A02 captures](handoff/A02.md) and [MARK capabilities](handoff/MARK-CAPABILITIES.md). The next outstanding checks are a clean Windows device and A04 live parity. P027/P028 functionality is now integrated in current main; the old candidate commits are historical and must not be cherry-picked. New avatar and mobile ideas remain proposals. Older entries below are historical.


**تاريخ التسليم:** 16 ديسمبر 2026. **آخر دفعة:** 001–020 (Preview، لم تعتمد بعد على Windows). **التالي:** 021–040 بعد مراجعة الدفعة السابقة. هذا ملخص تسليم تنفيذي شامل للمحادثة، وليس نسخة حرفية من سجل المحادثة.

## 1. قواعد المشروع
- المشروع مستقل تماما: https://github.com/FatihMakes/Mark-LVIII (main، المشروع الأصلي لمطور FatihMakes). المستخدم رفض صراحة دمجه في Abshdy أو تعديل أي من مشاريعه الأخرى. لا تكتب إلى مستودع المطور ولا إلى مستودعات المستخدم الأخرى. اسم المستودع المستهدف المعتمد: clawahmed-web/Batman-1.0 (main). تم إنشاء المستودع والتحقق من صلاحية الكتابة. مستندات الاستكمال مرفوعة، لكن حزمة المصدر وتاريخ Git الأصلي ما زالا في انتظار الاستيراد.
- الهدف تطوير MARK المثبت على Windows، وليس إعادة بنائه من الصفر. سلّم تحديثات ZIP قابلة للتثبيت والتراجع، مع المحافظة على API keys والإعدادات والذاكرة والـAvatar والإضافات السابقة. لا تطلب إعادة تثبيت Python أو Ollama أو MARK إلا إن ثبت ضرورة ذلك.
- استخدم تعليمات خطوة بخطوة باللهجة المصرية، وزر Next قابل للضغط يرسل أمر استكمال واضح. المستخدم يريد التنفيذ الفعلي، لا خطة متكررة فقط. اذكر ما اختبرته حقيقة وما لم تختبره. لا تعتبر الدفعة ناجحة على جهازه حتى يختبرها. لا تعد بالعمل في الخلفية من دون قدرة فعلية.
- اقرأ الأرشيفات المرفقة وملفات README وTEST_REPORT وPATCHES قبل تعديلها. لا تفترض تطابق نسخة جهاز المستخدم مع أحدث main؛ تحقق من نقاط الدمج المحلية واطلب نسخة من الملفات اللازمة فقط دون أسرار عند عدم التطابق.
- الترخيص الذي وثقه المثبت السابق: CC BY-NC 4.0 للاستخدام غير التجاري؛ راجع ملف الترخيص الأصلي قبل التوزيع. بدائل Academy تكتب بشكل مستقل، ولا تنسخ الإضافات المدفوعة أو تتجاوز ترخيصها.

## 2. الجهاز وحالة التثبيت
- جهاز المستخدم المذكور: Intel Core i7 الجيل 11، RAM 16 GB، RTX 3050 4 GB، SSD. ظهر سابقا استهلاك RAM حوالي 84–87% وDisk 86%. لا تشغل ستة موديلات مستقلة؛ استخدم محركا مشتركا وسياقات مستقلة وطابور تنفيذ محلي، وتوازيا محدودا للـAPI حسب الحصة.
- Python 3.12 مثبت؛ كان هناك Python Install Manager في البداية، وحُل عبر `py install 3.12` والتحقق بـ `py -3.12 --version`.
- Ollama مثبت، والموديل `qwen3:4b` محدد في الواجهة (نجاح الاستدلال الفعلي لم يؤكد). الإعداد: Ollama / `http://127.0.0.1:11434/v1` / `qwen3:4b` / API Key فارغ. تشغيل محلي مقترح مع Gemini Online اختياري.
- MARK مثبت وظهرت واجهته فعليا على جهاز المستخدم. إنشاء اختصار Desktop فشل بسبب OneDrive، لا يمنع تشغيل البرنامج. لم يصلح الاختصار بعد.
- Faster Whisper: كان غير مثبت؛ أوصى المساعد بتثبيته في venv، واختيار base لتخفيف الذاكرة أو small لدقة أعلى. نجاح التعرف على الكلام لم يؤكد.
- Piper: تأكد تثبيت المكتبة بظهور `Piper OK`. صوت عربي مقترح `ar_JO-clartts-medium` (أردني لا مصري). تشغيل الصوت نفسه لم يؤكد.
- Gemini: جرى إرشاد المستخدم للحصول على API Key من https://aistudio.google.com/app/api-keys وحفظه. اتصال Gemini الفعلي غير مؤكد. لا تطلب المفتاح أو تعرضه في صور. الاشتراك في ChatGPT Plus لا يشمل OpenAI API تلقائيا.
- External API Bridge: ثبت بالفعل على جهاز المستخدم. اختبار مستقل من CMD نجح في عرض `Enabled external services: weather`، ثم أرجع بيانات Open-Meteo حقيقية (11.1°C وقت الاختبار). استدعاء داخل JARVIS لم يؤكد، وظهر خطأ ذكره المستخدم `failed due to wrong entry method` من دون لقطة/سياق يحسم مصدره. لا تدّع أن السبب الأصلي أصلح.
- Avatar Manager v0.1 سُلّم، لا تأكيد على تثبيته أو تشغيله على جهاز المستخدم.
- Patch 001–020 سُلّم في آخر رد، لا تأكيد على تثبيته على جهاز المستخدم.

## 3. المسارات والأوامر
```text
%LOCALAPPDATA%\Mark-LVIII
%LOCALAPPDATA%\Mark-LVIII\Launch-Mark.cmd
%LOCALAPPDATA%\Mark-LVIII\app
%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe
%LOCALAPPDATA%\Mark-LVIII\app\config\api_keys.json
%LOCALAPPDATA%\Mark-LVIII\app\plugins\external_api_bridge.py
%LOCALAPPDATA%\Mark-LVIII\bridge-services.json
%LOCALAPPDATA%\Mark-LVIII\mark-tools-policy.json
%LOCALAPPDATA%\Mark-LVIII\Workspace
%LOCALAPPDATA%\Mark-LVIII\patch-backups\MARK-P001-020
%LOCALAPPDATA%\Mark-LVIII\app\config\custom_avatars
```
- افتح MARK بواسطة Win+R ثم مسار Launch-Mark.cmd. لا تشغل Install-Mark.cmd مرة أخرى لمجرد تحديث مكتبة.
- إعداد المحركات: SETUP → ENGINE & PROVIDERS → MY OWN SETUP، HEARING / THINKING / SPEAKING؛ أو GEMINI LIVE. أسماء الحقول تختلف بحسب الإصدار؛ تحقق من صورة أو الكود.
- تشخيص Whisper: `"%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe" -m pip install faster-whisper`
- تشخيص Piper: `"%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe" -c "import piper; print('Piper OK')"`
- لا تجمع أسرار المستخدم أو بيانات العمل الحساسة؛ تجنب إدخال بيانات حساسة في COMMAND أو رفع config الحقيقية.

## 4. الأرشيفات المسلّمة (مرفقة داخل حزمة الاستكمال)
1. Mark-LVIII-Windows-Installer.zip: المثبت الأول غير الرسمي، يحمل upstream main وقت التثبيت؛ ليس EXE جاهزا ولا يحتوي كامل المصدر. لا حاجة لإعادة تشغيله حاليا.
2. Mark-LVIII-External-API-Bridge.zip: إضافة REST HTTPS مستقلة، 12/12 اختبارات باستجابات محاكاة. خدمات weather وopenai_models وcustom_inference، مغلقة افتراضيا عند الإنشاء. GET وPOST للاستعلام/الاستدلال المعتمد فقط، حقول مسموحة وثابتة، مفاتيح من environment variables، منع redirects. لا OAuth ولا streaming ولا inbound server. openai_models يعرض الموديلات وليس محرك المحادثة. الاختبار الفعلي من CMD نجح قبل Patch 001–020.
3. Mark-LVIII-Avatar-Manager-v0.1.zip: Install-Avatar.cmd / Enable-3D.cmd / Undo-Avatar.cmd؛ LOOK → AVATAR MANAGER. PNG/JPG/WebP/GIF، MP4/WebM مبدئيا بحسب Qt codecs، OBJ/GLB هندسي بسيط بحد 2500 مثلث، FBX يحتاج تحويل GLB. حالات DEFAULT/LISTENING/THINKING/SPEAKING/SLEEPING، حجم وحركة صوتية بسيطة، لا textures أصلية ولا skeletal animation ولا lip sync حقيقي. 5/5 اختبارات installer synthetic فقط. تنبيه: Undo-Avatar قد يستبدل gui/window.py وgui/hud.py بنسخ قديمة، فلا تشغله بعد ترقيات لاحقة قبل فحص ترتيب التراجع ودمج التغييرات. لا تفقد Patch 001–020.
4. Mark-LVIII-Patch-001-020.zip: أحدث دفعة، تشمل كود mark_tools.py وexternal_api_bridge.py وinstall_patch.py وInstall/Undo-Patch.cmd والتوثيق والاختبارات. 29/29 اختبار محلي (شبكة ومتصفح محاكاة؛ Windows GUI/native model tool calling غير مختبر). لم تكن هذه الدفعة منشورة على GitHub عند إعدادها. عشرون بند نطاق داخل دفعة واحدة، لا 20 commit. لا تتجاوز التحقق من توافق الإصدار.

## 5. Patch 001–020: حالة التنفيذ والتحقق
اقرأ PATCHES.md وREADME.txt داخل الأرشيف. تم تحسين metadata (core tier/brief) وصيغ args للـBridge؛ مسار مباشر للأوامر typed داخل GUI قبل dispatch إلى المحرك؛ worker خلفي مع Qt log signal؛ workspace مقيد، إنشاء فولدرات وملفات، قراءة/list/stat، فتح HTTP(S)، بحث محادثات مُصدرة، سياسة model_read/model_write (false افتراضيا)، audit محدود، تثبيت بتوافق anchor ونسخ احتياطية وتراجع.

إجراءات القبول على جهاز المستخدم: أغلق MARK، فك أحدث ZIP، شغل Install-Patch.cmd، أعد فتح MARK. اختبر من خانة COMMAND داخل MARK وليس Windows CMD:
```
/mark help
/mark mkdir "Test Folder"
/mark create "Test Folder/note.txt" "Hello"
/mark read "Test Folder/note.txt"
/mark list
/mark stat "Test Folder"
/mark open_url https://example.com
/mark services
/mark weather 30.04 31.24
```
إذا كانت weather مفعلة، ينبغي ظهور نتيجة حقيقية. إنشاء الملف تحقق من عدم وجوده؛ إعادة الأمر قد تفشل عمدا لمنع overwrite. لا تُعلن أن فتح الرابط ثبت بمجرد قبول طلب المتصفح. بحث الرسائل من ملف UTF-8 مصدّر داخل Workspace: `/mark find_message "chat.txt" "Hello"` ليس قراءة حية للحساب ولا إثبات وصول رسالة. الأوامر المباشرة تظهر في log وليست ردودا صوتية. صلاحيات workspace ليست sandbox شامل للأدوات القديمة. إن ظهر Unsupported GUI revision لا تجبر التثبيت؛ اطلب gui/window.py بلا مفاتيح. Undo-Patch.cmd يرفض استرجاع الكود عند تغييرات لاحقة، ويحفظ إعدادات المستخدم وWorkspace.

مفتوح: إثبات نجاح التثبيت على Windows؛ إصلاح السبب الجذري لـWrong Entry Method؛ استدعاء طبيعي بالعربي والإنجليزي (لا يكتفى بـ/mark)؛ إصلاح اختصار OneDrive؛ اختبار المحركات والصوت؛ اختبار الـAvatar؛ ربط الرسائل الحية وقراءة حالة الإرسال عبر API/واجهة مصرح بها؛ Global permissions؛ Multi-Agent.

## 6. المواصفات المعتمدة للمساعدين المتعددين
المستخدم طلب عدة مساعدين في نفس التطبيق، شخصيات مستقلة وطريقة رد مميزة، تبديل بينهم، تشغيل متزامن وتوزيع task لكل مساعد، ويتعاملوا مع بعض. مواصفات مقترحة في الشات:
| Assistant | الشخصية | الدور | اللون المقترح |
|---|---|---|---|
| JARVIS | رسمي، هادئ، منظم، يحافظ على أسلوب الأصل | المدير والتوزيع والتحكم | أزرق |
| EDITH | مرحة واجتماعية | الرسائل والإشعارات والتواصل | سماوي |
| FRIDAY | عملية وسريعة ومباشرة | التنفيذ والملفات والإنتاجية | برتقالي |
| ULTRON | رخم، تنح، ساخر وناقد | المراجعة واكتشاف الأخطاء دون ضرر | أحمر |
| VISION | منطقي ومتزن | التحليل والبيانات | بنفسجي |
| KAREN | ودودة وصبورة | المواعيد والتذكيرات | أخضر |
الأربعة الأوائل طلبهم المستخدم صراحة؛ VISION وKAREN وتخصصاتهم وألوانهم اقتراحات المساعد. دعم Custom assistant، الاسم والشخصية واللهجة والصوت والـAvatar والمحرك والذاكرة والصلاحيات والPlugins لكل واحد. واجهة ASSISTANTS في Dock مع تشغيل/إيقاف واختيار ومراقبة مهام؛ Solo/Team/Council/Task/Auto/Custom. Shared Task Dashboard: تعيين مهمة، إيقاف، تعديل، نقل، نتيجة لكل مساعد. فصل ذاكرة كل مساعد عن الذاكرة المشتركة، لا مشاركة أسرار بين حسابات. المستخدمون الحقيقيون مستقلون عن شخصيات المساعد، حسابات وإعدادات وملفات خاصة ومشاركة مصرح بها. خصص لاحقا الحسابات والصلاحيات. خلفية تشغيل المساعدين لا تعني ستة نماذج محلية؛ queue وحصة موارد مشتركة، مع منع تعارض الماوس/الكيبورد والملفات. لا ادعاء نجاح action بلا تحقق.

## 7. توسيع الوظائف وHUD والإضافات
- الأدوات الأصلية التي تم فحصها: actions/file_controller.py يحتوي create_folder وغيرها؛ actions/browser_control.py يحتوي go_to وget_text وغيرها؛ actions/send_message.py يحتوي send_message ويجب التمييز بين started/done/unverified/failed. ظهور عجز عن إنشاء فولدر أو فتح رابط قد يكون اختيار أداة/ميزانية tool/schema/dispatch وليس عدم وجود الكود.
- اقرأ core/plugin_loader.py: `PLUGIN` dict مع parameters.type=OBJECT و`run(parameters, player=None, session_memory=None)`؛ `tier` و`brief` metadata. core/action_loader.py: `TOOL` dict مع handler. providers/schema.py يترجم declarations ويقلل الميزانية للمحركات المحلية. main.py يستدعي registry في مسارات live وlocal. ui.py واجهة JarvisUI و`write_log` يستخدم Qt signal. gui/window.py يحتوي `_send` و`_open_appearance`، وgui/hud.py رسم HUD. احرص على أن تدخل التغييرات فوق الموجودة بالفعل، بما في ذلك Avatar Manager.
- HUD: Avatar Manager Pro، lip sync حقيقي، dynamic HUD، Theme Manager، Floating Avatar، Mini Mode، Dashboard Editor، Plugin Store، Avatar Studio، Voice Studio؛ ألوان وشخصية خاصة لكل مساعد، تحسينات الحركة والأداء.
- AI: AI Hub (OpenAI/Gemini/Claude/Ollama)، Router، Offline Fallback، Deep Research، Coding/GitHub Manager، إدارة مفاتيح API، تحسين المصرية والذاكرة والـKnowledge Base.
- Office: Excel/VBA، Word/PowerPoint، PDF/OCR، ترجمة، File Organizer، Downloads، Clipboard، الإشعارات. Workflow Builder، Task Scheduler، Plugin Builder/Store، Update Manager، backups، Performance Manager، Security Center، سجل الإجراءات.
- Messaging: قراءة الرسائل المصرح بها، تحقق من حالة الإرسال الحقيقية المتاحة، فتح الروابط، إرسال/رد بعد موافقة المستخدم، Email/Calendar، Mobile Dashboard/Phone Link. لا تتجاوز سياسات المنصات ولا ترفع ملفات حساسة إلى API دون موافقة. تقييد الصلاحيات حسب المستخدم والمساعد، موافقات على حذف/إرسال/تثبيت/إجراءات حساسة، ومنع تنفيذ تعليمات خارجية غير موثوقة كأوامر المستخدم.
- بدائل Academy المقترحة: WhatsApp عبر تكامل مصرح به؛ Telegram Bot API (ليس وصولا عاما لكل رسائل الحساب)، Gmail OAuth، Calendar API، Screen Agent عبر Playwright+OCR+Vision، Face Lock عبر Windows Hello، Gesture Control عبر MediaPipe، Holo Desk، Planet Watch، Game Updater، Smart Lights عبر Home Assistant، 3D Printer عبر OctoPrint. توفر الوظائف وتكاليفها تعتمد على الخدمة والجهاز. ذكر سابقا أن المطور يختبر 28 إضافة Academy لكن القائمة الكاملة غير متاحة علنا. رابط العضوية: https://whop.com/fatihmakes/products/fatihmakes-academy/ . الأسعار السابقة المذكورة $14.99/$29.99/$39.99 شهريا ليست مضمونة حاليا، أعد التحقق إن سئلت عنها. لا تدّع أن البدائل منفذة.

## 8. خارطة الـ200 Patch
| النطاق | الهدف | الحالة |
|---|---|---|
| 001–020 | إصلاح الأخطاء والأدوات وتوسيع التحكم | Preview سُلّم؛ قبول Windows معلق |
| 021–040 | Multi-Assistant Engine | التالي |
| 041–060 | الشخصيات والأصوات والذاكرة | مخطط |
| 061–080 | Task Orchestrator وCouncil Mode | مخطط |
| 081–100 | HUD وAvatar Studio | مخطط |
| 101–120 | بدائل Academy Plugins | مخطط |
| 121–140 | الإنتاجية والتواصل | مخطط |
| 141–160 | AI Hub والمحركات | مخطط |
| 161–180 | الحسابات والصلاحيات والأداء | مخطط |
| 181–200 | اختبارات وتحديثات ومثبت نهائي | مخطط |

## 9. أمر الاستكمال للشات الجديد
اقرأ ملف HANDOFF كاملا واستخرج الأرشيفات. استكمل MARK LVIII المستقل من Patch 001–020 دون إعادة المشروع أو المساس بمشاريعي الأخرى. راجع ملفات الكود والاختبارات الفعلية، افصل قبول Windows غير المؤكد عن الاختبارات المحلية، أصلح أي تعارض مع Avatar Manager أو External API Bridge، ثم نفذ فعليا Patch 021–040 (Multi-Assistant Engine: الشخصيات الست، اختيار وتفعيل المساعدين، السياقات والذاكرة والإعدادات المستقلة، محرك مشترك، طابور المهام وحدود الصلاحيات). جهز ZIP تراكمي متوافق يحافظ على الدفعة السابقة والبيانات، واختبر كل تغيير بقدر الإمكان. اذكر النتائج والقيود بدقة، وأرفق زر Next لاستكمال 041–060. لا تستخدم بيانات حسابات أو API keys، ولا تدّع تثبيت أو اختبار Windows غير منفذ. لا تكتب في مستودع غير مصرح به. عند ضرورة بيانات من جهاز المستخدم اطلب فقط الملف/الخطأ المحدد دون أسرار. 


## قرار التسمية وتخصيص الأسماء (16 ديسمبر 2026)
- اسم المشروع BATMAN 1.0، المستودع Batman-1.0. اسم المنتج لا يغير مسار تثبيت MARK الحالي في هذه المرحلة.
- لكل مساعد معرف ثابت لا يتغير عند إعادة التسمية، واسم عرض قابل للتعديل واسم ينطق به ويعرف نفسه به، وشخصية وصوت ولهجة منفصلة.
- Wake Word مخصص لكل مساعد هدف لاحق؛ يجب فصل اسم العرض عن محرك التنشيط وتوضيح الكلمات المدعومة فعليا.
- كل باتش جديد يحفظ في المستودع مع كوده واختباره وملف handoff وCommit مستقل؛ حزم ZIP التراكمية عند اكتمال دفعات قابلة للتثبيت.

## Current import status (2026-12-16)
All 35 manifest paths and handoff/020.md verified on main. Original source, tests and release ZIPs present. 46 local tests passed; Windows acceptance remains pending. Original six local commits are documented, not imported as identical remote commit IDs. Read CONTENTS_CHECKLIST.md and handoff/IMPORT-VERIFICATION.md for exact evidence. No new patches started during import.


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


## A04b — phone audio protocol hardening
The `/ws/phone-audio` endpoint now rejects empty PCM frames, odd-byte payloads and frames above 64 KiB before enqueueing. The normal browser frames (approximately 2–8 KiB) remain within the limit. Added Windows CI tests for unauthenticated command rejection, invalid WebSocket token, valid PCM16 queueing, and malformed/oversized frame rejection. CI must pass before marking A04b complete. No physical phone/microphone test is claimed; the user must run the real-device checklist after the workflow passes.


## 19 December 2026 · A04 Qwen3 Windows acceptance result

- Windows run [50464935656](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464935656) completed successfully: all three English arithmetic prompts, all three Arabic Egypt-capital prompts, and all three context-retention prompts passed against actual local Qwen3 weights with Ollama cloud disabled.
- Observed replies: English `42`; Arabic `القاهرة`; context `LIME-27`. The three Arabic responses took about 128–154 seconds; English about 32–47 seconds; context about 76 seconds. This is hosted Windows CI performance, not the owner's RTX 3050 benchmark.
- Run [50464930916](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464930916) remains a recorded failure: after a timeout retry, Qwen returned `قاهرة` (without the expected definite article) in all three Arabic cases, so the semantic assertion correctly failed. This was not a timeout-only false alarm.
- A04 provider validation is now green on run 50464935656. A04b protocol validation is green on run 50464607097. Physical Android pairing, live microphone, interruption and disconnect cleanup remain unverified until tested on the owner's devices.
- P027/P028 are still candidate changes only. Reconcile them onto current main; do not cherry-pick their stale base. Next execution stage: apply runtime identity and Batman branding (P027), then six-profile restart-boundary selector (P028), with regression and actual Qt evidence.


## 19 December 2026 · P027/P028 implementation and CI acceptance

- Implemented on `qa/p027-p028-autonomous`, PR [#1](https://github.com/clawahmed-web/Batman-1.0/pull/1).
- P027 unifies the selected profile identity across the desktop window, assistant-name reader and Gemini Live system instruction. BATMAN 1.0 branding replaces the upstream MARK LVIII title. Name edits persist by profile ID and apply after restart; persona text is a style preference only and cannot change safety or permissions.
- P028 adds a six-choice desktop header selector (JARVIS, EDITH, FRIDAY, ULTRON, VISION, KAREN), restart notice, and explicit shared-memory disclosure.
- CI run [50467659864](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467659864) passed both jobs. Compile + regression: 44 tests passed in each of three runs (132 successful executions; four A04-specific FastAPI tests intentionally skipped in this dependency-free suite). Actual Qt MainWindow was launched and captured three times; selector count/IDs, persisted VISION selection and frozen current runtime identity all verified.
- Duplicate PR validation run [50467664982](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467664982) also passed both jobs. Screenshot artifact: [BATMAN-P028-real-Qt-screenshots](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467659864/artifacts/17300794372).
- P029 now isolates memory and session summaries by profile. Concurrent multi-agent sessions and live switching remain unimplemented. Physical Windows owner-device acceptance remains separate.
- Next implementation unit: P029 — isolate conversation memory by stable assistant profile ID, preserving the existing default memory data and providing a safe, non-destructive migration/rollback path.


## 19 December 2026 · P029 profile-memory isolation — CI passed

- PR [#2](https://github.com/clawahmed-web/Batman-1.0/pull/2) implements per-profile memory stores at `memory/profiles/<profile-id>/long_term.json`.
- All memory APIs now resolve by registered stable profile ID: load/save/update, recall search, memory-panel listing/forget, session-summary save and one-time pop. Default calls use the process-cached active profile, matching the restart boundary from P027/P028.
- Legacy `memory/long_term.json` is copied atomically into JARVIS's namespace on first JARVIS access; original remains untouched. Other assistants get independent empty stores. Unknown profile IDs are rejected. Profile writes use temporary-file replacement.
- Initial run [50468041961](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468041961) caught a test query mismatch (underscore vs normalized spaces); the test was corrected to query the normalized key term. No production search behavior was weakened.
- Passing run [50468115388](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468115388): compile and 49-test suite passed three times (45 passed + 4 intentional A04-specific skips per run); actual Qt MainWindow captured three times. Screenshot artifact [BATMAN-P028-real-Qt-screenshots](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468115388/artifacts/17301024314).
- No encryption is added; files remain plaintext on the local installation as before. No multi-agent orchestration or automatic memory sharing is implemented.
- Next P030: permission/consent foundation — per-operation approval, scoped Always Allow by recipient assistant and permission category, revocation, and no silent cross-assistant transfer. Audit existing tool/action paths before enforcement.


## 19 December 2026 · P030 permission consent — implementation validated

- PR [#3](https://github.com/clawahmed-web/Batman-1.0/pull/3) adds a fail-closed human consent gate for cross-assistant sharing.
- Default is a new approval for each operation. Persistent grants are keyed by exact sender profile + recipient profile + scope; no recipient-wide or global grant.
- Scopes eligible for persistent grants: memory, tasks, files, conversation_context. File sharing is not filesystem/device access. adult_fantasy is always once-only.
- Consent banner identifies both assistants and scope, and offers Allow Once / Always Allow / Deny. Permission Manager lists and revokes each grant. No UI = deny. Only one pending request, 90-second expiry.
- Metadata-only audit; payload is never persisted to audit. Grant store uses atomic writes. No encryption claim.
- CI run [50469532976](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469532976) passed: 58-test suite × 3 (54 pass + 4 intentional A04-specific skips per run), plus actual Qt MainWindow and consent UI captured three times. Artifact [BATMAN-P030-consent-and-profile-UI](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469532976/artifacts/17302276668).
- Initial UI runs exposed and fixed the PermissionManagerOverlay layout lifecycle and row-widget ownership; the final run verifies a visible REVOKE button and successful revocation.
- No actual Agent Communication Hub transfer is wired yet; P030 provides the consent gate only. Next P031 must call request_share before any cross-assistant data transfer.


## P030 final cross-platform acceptance — 19 December 2026

- Final CI [run 50469942176](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176) passed all three jobs: Linux regression, Windows memory/permission regression, and actual Qt UI capture.
- Linux: 58 tests × 3 (54 pass + 4 intentional A04-specific skips per run).
- Windows: P029 memory suite (5 tests) + P030 consent suite (9 tests), both repeated 3 times: 42 successful test executions total. The first Windows run exposed Unicode emoji in memory diagnostic print statements; these were replaced with ASCII-safe diagnostics and the final Windows run passed.
- Actual Qt: P028 MainWindow + P030 consent/permission manager capture passed 3 times. Artifact [BATMAN-P030-consent-and-profile-UI](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176/artifacts/17303150220).
- P030 is ready to merge. P031 remains the first patch that wires request_share into actual assistant-to-assistant transfers.


## P030 merged and P031 implementation candidate — 19 December 2026

- P030 merged to main: `677d9e04783a9b888021fcb222d3f98bc2195aa0`. Final acceptance run [50469942176](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176) passed Linux, Windows security regression and actual Qt captures.
- P031 branch `qa/p031-agent-communication-hub` adds the AgentHub routing foundation and six focused tests. All cross-profile transfers route through P030 consent with exact sender, recipient and scope. Payloads are in-memory only, JSON-safe and limited to 64 KiB; recipient registration is rechecked after approval.
- P031 CI is pending. No production assistant adapters, live multi-agent dispatch, simultaneous tasks, or OS file/device access are claimed.
- After P031 CI acceptance, P032 should connect trusted runtime adapters to AgentHub and verify independent assistant context plus concurrent task lifecycle. Do not bypass the permission gate.


## P031 accepted — 19 December 2026

- Merged to main as `7ace3034ee9e577f883ffecf5eebe5d76905bd81` after [CI run 50470252463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50470252463) passed Linux full regression (64 tests × 3; four intentional skips per run) and Windows P029/P030/P031 tests (20 tests × 3).
- The AgentHub routes all cross-profile message/task/memory/file transfers through P030 consent, validates JSON-safe payloads up to 64 KiB, snapshots before approval and rechecks recipient registration at delivery.
- No built-in model adapters or autonomous assistant loops are yet wired. P032 is bounded concurrent task scheduling and lifecycle management; later work must connect actual model/provider instances.


## P032 candidate — 19 December 2026

- Branch `qa/p032-agent-task-runtime` adds bounded concurrent task scheduling with explicit per-profile handlers and task lifecycle Futures.
- All task submission passes through P031 AgentHub and P030 consent; queue capacity and worker count are bounded. No persistent task queue or auto-approval.
- Four tests and a three-pass Linux/Windows CI workflow are added. Acceptance is pending.
- The scheduler is not yet connected to the desktop live provider; no production multi-assistant model routing is claimed. P033 is provider/runtime adapter integration with profile-specific prompts and isolated contexts.


## P032 accepted — 19 December 2026

- Merged to main as `25304f70e9d56563a7bf14f15588a8b88d9668ff` after [CI run 50470576849](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50470576849) passed Linux 69 tests × 3 (four intentional A04 skips each pass) and Windows P029–P032 security/runtime tests (25 tests × 3).
- Scheduler provides bounded concurrent execution, task IDs/status/Futures, queue caps, and shutdown resolution. All cross-profile tasks still require P030/P031 consent.
- P033 is provider integration: connect trusted per-profile adapters to actual provider instances and isolated conversation context. Live profile switching is not yet claimed.


## 19 December 2026 · P033 candidate handoff

Current main baseline: `12d3b48ac4480fddf41b28352132469493c8f7cf` (P032). P033 is isolated on `qa/p033-agent-provider-dispatch` and adds provider-backed recipient handlers, per-profile volatile task context, recipient-specific persona/memory, bounded text-only requests, and six tests. The provider is obtained from the existing selected LLM provider configuration; no API key is copied to source or logs. Each handler reads only the recipient profile's memory and does not receive tool declarations. 

P033-specific CI passed in [run 50476390399](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476390399): Linux 75 tests × 3 (four intentional skips per pass); Windows P029/P030/P031/P032/P033 suites 5 + 9 + 6 + 5 + 6 tests × 3. Local test execution was not available in this session. A separate repository-wide PR UI workflow is still running; do not merge until it completes. Next: P034 desktop delegation UI and task status/result presentation, retaining explicit P030 consent and P032 bounded execution. Physical laptop, microphone, Android pairing and avatar checks remain separate acceptance work.


## 19 December 2026 · P033 merged; P034 candidate

- P033 PR [#6](https://github.com/clawahmed-web/Batman-1.0/pull/6) merged to main as `60b65e58517cc7e03a230b28e752ea2a04019f75`.
- The PR-head P033 workflow [50476481585](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476481585) and P027–P030 real-UI regression workflow [50476481630](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476481630) both completed successfully.
- P034 branch: `qa/p034-desktop-agent-task-panel`. Added the desktop ASSISTANT TASKS header action, Qt task panel, bounded task board, and explicit P030 consent UI binding. Tasks remain text-only and route through P032/P031/P030.
- Validation added: five board tests and one offscreen Qt panel smoke test; full Linux regression ×3 and Windows task-board/dispatch/UI tests ×3 are configured. Do not accept until the workflow completes.
- Limit: the hosted Qt smoke test is not an owner's physical-device acceptance. No live phone, microphone, or hardware behavior is implied.


## 19 December 2026 · P034 merged; P035 candidate

- P034 PR [#7](https://github.com/clawahmed-web/Batman-1.0/pull/7) merged to main as `d1808ddf0db2776e8c772ebe3fbdbbb01efb7535`.
- P034 Linux full regression and Windows focused suites passed three times in [run 50497637070](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497637070).
- Companion actual UI capture, Windows memory/permissions, and regression all passed in [run 50497637098](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497637098).
- P035 branch: `qa/p035-task-lifecycle-controls-main`. Implements permission-request ID propagation, pending-approval cancellation, terminal-only retry, stale terminal history cleanup, and UI controls.
- Safety boundary: tasks already approved/running cannot be force-cancelled. Retry always creates a fresh consent request.
- Validation pending: full Linux regression ×3 and Windows lifecycle/dispatch/UI tests ×3. No local laptop or live model execution is claimed.


## 19 December 2026 · P035 merged; P036 candidate

- P035 PR [#8](https://github.com/clawahmed-web/Batman-1.0/pull/8) merged to main as `4c4fd0b6c03107d390b72cce636fdd49adec1184`.
- All P035 Linux and Windows lifecycle checks passed in [50497997235](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497997235); companion desktop, runtime, security and UI workflows also passed.
- P036 branch: `qa/p036-private-task-history-main`. Introduces SQLite-backed metadata-only task history with bounded capacity, startup recovery to `interrupted`, explicit retention pruning, and clear-all control.
- Privacy boundary: persisted fields are task ID, sender/recipient profile IDs, status, and timestamps only. No task payload, prompt, result, conversation, key, or credential is written.
- Desktop task panel wires the store and exposes retention and clear controls. Six focused storage tests and three-pass Linux/Windows CI are included.
- Physical owner-device acceptance and real model/voice operation remain separate; hosted CI does not establish those.


## 19 December 2026 · P036 merged; P037 candidate

- P036 PR [#9](https://github.com/clawahmed-web/Batman-1.0/pull/9) merged to main as `6f51f56c8fb256ddcd01dce7e6aac2991fe30a66`.
- P036 Linux and Windows suites passed in [50503702568](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503702568) and [50503698020](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50503698020); companion task-panel, lifecycle, and UI/security workflows also passed.
- P037 branch: `qa/p037-interrupted-task-recovery-main`.
- Adds a manual recovery path for metadata-only interrupted task records. The old task payload is not stored; users must enter replacement text. Resubmission creates a new task and follows the ordinary P030 consent path.
- Recovery is restricted to interrupted records owned by the active sender profile. No background replay or implicit approval is added.
- Focused tests and Linux/Windows three-pass workflow are in place. Wait for both jobs before merge.


## 19 December 2026 · P037 merged; P038 candidate

P037 PR #10 merged to main as `0c3169d888a7b82dcb603f6bab1c77b9739450b5`. Latest-SHA P037 Linux and Windows suites passed, along with P034 and P035 companion checks.

P038 branch: `qa/p038-task-history-search-delete`.
- Sender-scoped task-history search and status filter.
- Individual deletion of owned terminal records only; active and cross-profile records are protected.
- Metadata-only persistence remains unchanged.
- Await focused Windows and full Linux CI before merge.


## 19 December 2026 · P039 candidate — safe task-history export

- Adds an explicit Save As action for JSON or CSV export of the active assistant's filtered history.
- Export schema is allow-listed to task ID, sender profile, recipient profile, status, and timestamps only. Task text, prompts, model results, and conversation content are excluded.
- CSV cells beginning with spreadsheet formula prefixes are escaped to reduce formula injection risk.
- Implements profile-scoped retention/clear store methods invoked by the P038 board; clearing affects only terminal records owned by the active sender and preserves active work.
- Requires full Linux regression ×3 and focused Windows export/history + Qt UI tests ×3 before merge.


## 19 December 2026 · P039 merged; P040 candidate

P039 PR [#12](https://github.com/clawahmed-web/Batman-1.0/pull/12) merged to main as `79ff376b847916bdfdb8544d1ce36ac08ddfd438`. Linux full regression and Windows focused history/UI tests passed three times each. JSON/CSV export is metadata-only and requires an explicit Save As action. No physical owner-device acceptance is claimed.

P040 completes task-history status filtering by exposing all lifecycle states, including requesting approval, awaiting approval, and running. Require Linux regression ×3 and Windows task-panel tests ×3 before merge.


## 19 December 2026 · P040 merged; P041 candidate
- P040 merged as `c0858b9408f25fb587575acf93cd7eb06a01e617`; Linux and Windows test jobs both passed three repetitions.
- Current branch baseline: `c0858b9408f25fb587575acf93cd7eb06a01e617`.
- P041 branch `qa/p041-avatar-appearance-foundation` adds a profile-scoped appearance configuration store for the future full-body humanoid editor. It does not add a 3D model or claim rendering.
- CI gate: Linux full regression ×3 and Windows focused P041 suite ×3. Physical phone/microphone testing remains owner-device acceptance, not a CI claim.


## 19 December 2026 · P041 merged; P042 candidate
- P041 merged as `75d8b2fe2e215c3a3e52bd75c7d201b1c6c82e6e`; Linux and Windows focused P041 tests passed ×3.
- A02 run [50508300241](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50508300241) exposed a source packaging omission: the extracted Windows copy lacked `app/core/runtime_identity.py`, causing the real GUI import to fail.
- P042 branch `qa/p042-alpha-package-runtime-modules` adds the missing runtime module and the P041 appearance profile module to the Alpha allow-list, with fixture assertions.
- A02 acceptance remains open until a new main-branch clean-package GUI run succeeds three times.


## 19 December 2026 · P042 merged; P043 candidate
- P042 merged as `2c90da54d3791e110b3f8ea25184f680badbaa43`.
- A02 run [50508757335](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50508757335) confirmed P042's package build, fresh extraction/checksums and dependency install, then failed at the next omitted import, `core.permissions`.
- P043 branch `qa/p043-complete-alpha-extension-inventory` adds all 13 project-added Python extension modules absent from the pinned upstream manifest and asserts every one is packaged.
- A02 remains open until the post-merge Windows GUI launches pass three times.


## 19 December 2026 · P043 merged; P044/P045 in progress
- P043 merged as `ec67e9b08818b87cdcb5aa72f65da1dffaf9120e`; A02 run [50509177461](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50509177461) passed source build, three clean extracts, dependency installation and three actual GUI launches.
- A03 run [50509177416](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50509177416) built the portable artifact but the smoke script waited for obsolete `MARK LVIII` branding while the live window title was `JARVIS — BATMAN 1.0`.
- P044 PR #17 hardens phone audio lifecycle and diagnostics; CI pending.
- P045 corrects the A03 smoke assertion and setup README; require a fresh three-launch A03 run.


## 19 December 2026 · P044 merged; P045 candidate
- P044 PR #17 merged as `d43de6660c70c78946b245598e26229052adeb36`.
- P044 CI: Linux full regression ×3 and Windows A04b dashboard suite ×3 passed; P027–P030 companion UI regression passed.
- Phone audio now reports authenticated stream health, rejects expired tokens and concurrent mic streams, counts dropped/invalid frames, flushes buffered audio on disconnect and restores desktop mic through a sentinel.
- Physical Android mic, Wi-Fi, speaker playback and interruption remain untested on the owner's devices.
- P045 updates A03 smoke assertion to match `JARVIS — BATMAN 1.0`.


## 19 December 2026 · P045 merged; P046 candidate
- P045 PR #18 merged as `a1cc4df27eed0ede4a7e127dba4f3c0b10b32a6d`; Linux full regression, Windows portable tests ×3 and companion UI checks passed.
- P045 corrected the A03 smoke title assertion to `BATMAN 1.0`; a fresh A03 clean launch is still pending.
- P046 branch `qa/p046-phone-mic-dashboard-health` adds mobile dashboard mic status and counters from the authenticated P044 endpoint.


## 19 December 2026 · P046 merged; P047 candidate
- P046 PR #19 merged as `021115cf800719bd3149d154023489ac4f33da17`; Linux full regression, Windows dashboard tests ×3 and companion UI capture passed.
- Mobile dashboard exposes MIC OFF/LIVE/BUSY, received/dropped/invalid counts and queue depth from the authenticated P044 endpoint.
- P047 branch `qa/p047-phone-mic-level-meter` adds transient RMS/peak input level and a visual meter; no audio is persisted.
- Owner-device Android microphone, Wi-Fi, speaker playback and interruption acceptance remains open.


## 19 December 2026 · P047 merged; P048 candidate
- P047 PR #20 merged as `de422fa940fd9b0516d9dbdd93058e690e97c588`; Linux full regression ×3, Windows phone-audio/dashboard suites ×3 and companion UI checks passed.
- A02 run [50510690034](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50510690034) passed three source extractions and real desktop launches.
- A03 run [50510689992](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50510689992) passed portable packaging and three clean executable launches.
- A04 integration and phone audio suites passed; the actual Ollama/Qwen3 weights exercise remains pending.
- P048 branch `qa/p048-phone-speaker-self-test` adds local speaker playback diagnostics; physical phone testing remains owner acceptance.


## 19 December 2026 · P048 merged; P049 candidate
- P048 PR #21 merged as `9da7129390620efba1e24b074b84ae0a2f85eca6`; Linux full regression ×3, Windows speaker UI tests ×3 and companion UI capture passed.
- P049 branch `qa/p049-pinned-avatar-creator-pack` pins VRM Avatar Maker `1435345c66da752e0e7a3b6cbae2c09bb1766c98`; MIT editor, CC0 avatar assets, vendor notices retained.
- The optional pack is about 158 MB uncompressed and is not included in the base installer. The workflow builds and publishes it as a separate release asset.
- A02/A03 clean Windows packaging passed; A04 provider test with actual Qwen3 weights remains in progress.


## 19 December 2026 · P049 merged; P050 candidate
- P049 merged as `ce6eee0b32f62dc90a6d879cf3f902c2a0521dc3`; GitHub Release [avatar-creator-pack-v1](https://github.com/clawahmed-web/Batman-1.0/releases/tag/avatar-creator-pack-v1) published successfully.
- Pack SHA-256: `05c2ddf57566fb59ccdc72e8d8820615e477857e0a7a4b550414b42232d85f83`; compressed size 136,023,544 bytes.
- P050 adds the local installer with checksum verification, safe ZIP extraction, atomic replacement and explicit opt-in. Adds module to Alpha and portable manifests.
- P051 will launch the editor locally and save VRM files by assistant profile.


## 19 December 2026 · P050 merged; P051 candidate
- P050 merged as `f071ebd1c0628023027245721cf0f7e7d18791b3`; checksum-verified pack installer included in source and portable manifests. Linux full regression and Windows installer/build suites ×3 passed.
- P051 branch `qa/p051-vrm-avatar-creator-integration` adds AVATAR STUDIO, a loopback-only static editor server and per-profile VRM model storage/validation.
- Imported models are stored separately for six assistant profiles; in-app 3D rendering is the next patch, not yet complete.


## 19 December 2026 · P053 merged; P054 candidate
- P053 merged as `6be3050050af0311ca8824c2de634711554a0f88`; Linux regression, Windows preview/server/dialog/source/portable suites and companion UI capture passed.
- Review identified P051 dialog startup bug: `self.server` accessed `self.models` before the store was initialized. P054 corrects the order and adds an actual offscreen Qt dialog construction/close test.
- P053 preview remains in a local browser window; it is not yet embedded in the main BATMAN HUD.


## 19 December 2026 · P055 candidate
- Adds the in-app full-body VRM preview dialog using PyQt6-WebEngine; no third-party model upload or cloud rendering.
- Adds the WebEngine dependency and required runtime files to the Windows portable package gate.
- A browser fallback remains available when WebEngine is missing in a source environment. Linux regression and Windows dialog/portable packaging tests are pending ×3.
- Main HUD replacement and full-body facial/body animation remain future work.


## 19 December 2026 · P056 candidate
- Adds per-profile USE AS MAIN AVATAR action and embeds the local full-body VRM view in the main HUD stack.
- RETURN TO HOLOGRAM restores the original head; camera/video interruptions return to the active avatar visual.
- MainWindow owns and stops the local preview server on restore or shutdown.
- Automated Linux and Windows widget tests are pending ×3. Physical VRM/GPU rendering on the owner's Windows PC remains unverified.


## 19 December 2026 · P057 candidate
- Connects the main window SPEAKING/idle state to the full-body VRM HUD widget.
- Animates the VRM `aa` expression while speech is active and resets it at speech end; applies state after WebEngine page load if needed.
- No audio capture or persistence. This is not phoneme-level lip sync.
- Requires Linux regression ×3 and Windows avatar widget tests ×3 before merge.


## 19 December 2026 · P058 candidate
- Adds periodic VRM blink expression and subtle breathing motion to the full-body preview.
- Preserves speech-reactive mouth animation and head idle movement.
- No raw audio processing, remote rendering or emotion inference.
- Requires Linux full regression ×3 and Windows avatar preview tests ×3.


## 19 December 2026 · P059 candidate
- Adds RESET VIEW controls to AVATAR preview and main HUD.
- Camera position and orbit target reset in the local page; no VRM reload or server restart.
- Adds JavaScript hook and Qt button regression coverage.
- Requires Linux regression ×3 and Windows avatar tests ×3.


## 19 December 2026 · P060 candidate
- Adds atomic, profile-scoped full-body HUD preferences in `hud_selection.json`.
- Restores the current runtime profile's saved VRM on startup.
- RETURN TO HOLOGRAM disables that profile's full-body selection; app shutdown preserves it.
- VRM deletion clears the preference. Invalid preference data fails closed.
- Requires Linux full regression ×3 and Windows model-store/Qt tests ×3.


## 19 December 2026 · P061 candidate
- Integrates AvatarProfileStore's per-profile expression setting with AVATAR STUDIO, local preview and main HUD.
- Adds neutral/happy/thinking/concerned/focused selector; settings persist independently per assistant.
- Applies standard VRM expression mappings at restrained weights and preserves speech/idle animation.
- Requires Linux full regression ×3 and Windows avatar/profile tests ×3.


## 19 December 2026 · P062 candidate
- Adds RELOAD MODEL buttons to in-app preview and main HUD.
- Handles WebGL renderer creation failure and graphics context loss with user-visible status.
- Reload reuses the local preview endpoint; no cloud request or model reimport.
- Requires Linux full regression ×3 and Windows avatar tests ×3.


## 19 December 2026 · P063 candidate
- Auto-fits camera and orbit target to the imported VRM's world-space bounds.
- Adjusts clipping planes, zoom limits and floor footprint to model dimensions.
- RESET VIEW restores the computed fit.
- Requires Linux full regression ×3 and Windows avatar preview tests ×3.


## 19 December 2026 · P064 implementation started

- Current accepted baseline: main 5788746ca336525dfa990d25df7f0769d78664c0 (P063 merged via PR #36; its P053–P063 companion workflows reported success).
- PR #11 / P038 is historical and already merged; current project progress is P063, not P038 or P044.
- P064 branch: qa/p064-aspect-aware-vrm-camera-fit.
- Scope: correct camera framing for different viewport aspect ratios and avatar dimensions; retain local-only rendering and per-profile settings.
- Automated tests and Windows/physical-device visual acceptance are pending. Do not merge until CI passes on the PR head.


## 19 December 2026 · P065 profile selector copy repair

- Current main already includes P027/P028 identity and selector behavior, P029 isolated memory/session stores, and P030 scoped permissions. The old P027/P028 candidate commits are stale and must not be cherry-picked.
- P065 corrects the profile selector tooltip and selection log, which incorrectly said memory was shared after P029 had shipped separate stores.
- The selector remains next-startup only; no live profile switching or concurrent assistant sessions are introduced.
- Actual UI capture now asserts the separate-memory disclosure. Require three Linux regression runs, three Windows profile-memory runs and three GUI captures before merge.


## 19 December 2026 · P052 retest after P065

- P065 merged as `18e640e4f68fef421f942cb3bda1a645b2ec44d3`; the profile selector now correctly states that each assistant has separate memory, and its Linux/Windows/UI suites passed.
- The previous P052 PR became dirty because both patches appended to the same handoff/roadmap files. P052 has been reapplied on `qa/p052-qwen3-after-p065`, directly based on the P065 mainline.
- Preserve the Arabic variants matcher, 360-second request timeout, 60-minute Ollama job budget and PR-triggered actual-weight Qwen3 validation. Do not accept A04 until the full local-model job passes.


## 20 December 2026 · Current handoff — P074

- Current main after P072/P073: `8e2f9a025d040c6c9e4b8c5606a5881054eeff81`.
- P074 PR #52: https://github.com/clawahmed-web/Batman-1.0/pull/52
- Branch: `qa/p074-avatar-appearance-editor`.
- Scope: AVATAR STUDIO controls for body/face presets, hair/outfit preference, height/shoulders/waist/musculature, and hair/eye/skin/outfit colors; persist via `AvatarProfileStore` per assistant. Compatible body/face bone mapping and named material color mapping only.
- Validation: dedicated Linux + Windows Qt workflow, three repetitions. Do not merge until the latest head's jobs pass. Actual Windows owner-PC VRM visual review remains outstanding.
\n\n## 20 December 2026 · P075 handoff\n- P074 merged as `e3e39b77cd41ab9aeb945dcbfbcef88380d53abd`; latest Windows and Linux jobs passed on tested head `30993600210adf36606b58ff0a6d6a16d6555933`.\n- P075 branch: `qa/p075-vrm-capability-inspector`. Adds active-model inspection for bones, expressions, meshes and materials; preview reports only detected capabilities.\n- Hair/outfit mesh replacement remains unsupported, not simulated. Await P075 Linux/Windows workflows ×3 before merge.\n\n\n## 20 December 2026 · P076 handoff\n- P075 merged as `1203441398f0727f9d36af4e0aab85818dc146c2`; Linux and Windows workflows passed, focused suites ×3.\n- P076 branch: `qa/p076-vrm-asset-manifest`. Adds profile-scoped licensed GLB accessory catalog with SHA-256 verification, no external resource URLs, and optional model compatibility hash.\n- Important limitation: cataloguing is not rendering. Assets are explicitly `catalogued_not_attached` until a safe model-specific attachment/mapping workflow is implemented and visually accepted.\n- Await Linux and Windows checks ×3 before merge.\n

## 20 December 2026 · Current handoff — P083 merged

- Current main: `33566af97535858859486199fc79aabaeb9da600`.
- P083 PR #63 merged after the dedicated Linux and Windows workflows both passed the focused accessory preview regressions three times.
- P083 provides transient live preview of accessory XYZ position, rotation, scale and humanoid anchor changes. It uses the same profile/model-bound validation as saved mappings; persistence remains explicit via APPLY / SAVE POSITION.
- P077–P082 merged status and limitations are recorded in `PATCHES.md`.
- No arbitrary clothing/hair mesh replacement, skinned-mesh retargeting, or collision detection is claimed.
- Owner-PC visual acceptance with a real VRM and compatible GLB remains outstanding. Do not label CI or static UI contract tests as device visual acceptance.
- P084 has not started. Select scope after reviewing the next real user-facing gap in the current Avatar Studio; prefer functional visual feedback and test it on Linux/Windows before merge.
- Four-hour focused delivery model remains the planning target, not a claim of continuous unattended execution.

## 20 December 2026 · Current handoff — P088 merged

- Current main: `034371b23c9bbff97ee25b1e583e2dc82957f165`.
- P088 PR #70 merged after exact-head Ubuntu and Windows workflows passed three focused regression repetitions per platform.
- P084–P088 accessory editor lifecycle now covers persisted transform restoration, explicit discard, saved/unsaved status, reset after attach/removal, and neutral transform controls after removal.
- P088 CI is not owner-device visual acceptance. Test with an actual VRM and compatible GLB on the owner's Windows PC before claiming visual acceptance.
- P089 has not started. Review a concrete remaining runtime gap and add behavior-level tests before implementation.
- Four-hour focused delivery model remains a planning target, not a claim of continuous unattended execution.


## 20 December 2026 · Current handoff — P089 merged

- Current main: `66ecf579fc150ea313f512c3ec9498ee0dc99d28`.
- P089 PR #72 merged after dedicated Ubuntu and Windows persona-library tests passed three repetitions each on the exact PR head.
- The persistent Persona Library storage/API exists. The UI manager and apply-to-assistant flow are the next unfinished slice (P090).
- Persona remains separate from Avatar, assistant identity, voice and memory.
- P089 does not constitute owner-device acceptance.
- Four-hour focused delivery model remains a planning target, not a claim of continuous unattended execution.


## 20 December 2026 · Handoff after P091

- Current main: `fc50c987377a758521fa850cee1d757f6a4d3db1`.
- P089 storage/API, P090 Qt manager, and P091 preset import/search are merged and passed dedicated Ubuntu/Windows Qt CI.
- Persona Library is accessible from assistant creation and customization; selecting a saved persona copies only its instruction text.
- Built-in presets can be copied to editable saved entries; source preset ID is retained. Saved list search filters by name.
- Persona remains independent of avatar, voice, profile identity and memory.
- No owner-device visual acceptance is claimed. Offscreen Qt CI is not the same as a real Windows desktop review.
- Next planned work: P092 cancel/apply and unsaved-edit boundaries for Persona selection.
- Four-hour focused delivery model remains a planning target, not a claim of continuous unattended execution.


## 20 December 2026 · P096 merged; P097 candidate
- P096 PR #83 merged as `2a94fd580713c65faa553e0c16e13e3a5b4f0fd8` after its exact-head Ubuntu and Windows focused workflows passed three repetitions.
- P096 Customize Assistant now shows linked saved Persona names, missing-entry fallback state, and UNLINK that preserves current instructions.
- P097 branch `qa/p097-persona-delete-impact` adds linked-assistant impact disclosure before Persona deletion. It is not merged; await exact-head Ubuntu/Windows CI ×3.
- See `handoff/P097.md`; no owner-device acceptance is claimed.


## 20 December 2026 · P097 merged; P098 candidate
- P097 PR #84 merged as `c9ab25dc715c1e06c171256cccb930e07a0f3c6b` after exact-head workflow `50631088158` passed on Ubuntu and Windows.
- P097 deletion confirmation lists linked assistants; deleting a Persona preserves profile records and copied-instruction fallback.
- P098 branch `qa/p098-explicit-persona-detach` adds an explicit, separately confirmed action to clear only linked Persona references while preserving each assistant's instruction copy.
- P098 is not merged. Await exact-head Ubuntu and Windows regression results ×3. See `handoff/P098.md`.
- No owner-device visual or packaged-build acceptance is claimed.


## 20 December 2026 · P098 merged; P099 candidate
- P098 PR #85 merged as `8da5e8ac0d2da6946d38f2dc0cbf2049ac58781d` after exact-head workflow `50631463256` passed on Ubuntu and Windows.
- P098 DETACH LINKS clears only selected assistant profile Persona references, preserves copied instructions and leaves the saved Persona record intact.
- P099 branch `qa/p099-multi-recipient-delegation-v2` adds a multi-select recipient list for a single delegated task. Every recipient still receives an independent consent request; partial failures are reported without discarding successful submissions.
- P099 is not merged; await exact-head Ubuntu/Windows CI ×3. See `handoff/P099.md`.
- No owner-device visual or packaged-build acceptance is claimed.


## 20 December 2026 · P100 merged; P101 candidate
- Verified main: `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`; P100 PR #89 is merged.
- P101 branch: `qa/p101-batch-overview-sharing`.
- Current candidate adds a batch overview, status aggregation, an explicit share action, recipient-specific re-approval, and privacy-minimal share audit metadata.
- Candidate tests cover board, history store and Qt panel. Cross-platform workflow `.github/workflows/batman-p101-batch-overview-sharing.yml` runs focused suites three times on Ubuntu and Windows.
- Do not merge until exact-head CI passes. No owner-device visual acceptance is claimed.


## 20 December 2026 · P101 merged; P102 candidate
- P101 PR #90 merged as `b6100f5cd77a0bdd8dd226083dce4e9d76207f97`.
- P101 exact-head Ubuntu/Windows focused regressions passed; actual Qt capture and Windows Alpha/portable package jobs also passed.
- P102 branch `qa/p102-share-revocation` adds an explicit revoke action for a share that is still awaiting recipient approval.
- Revocation cannot undo a share after approval or execution. No automatic expiry is claimed.
- Await exact-head P102 CI before merge; no owner-device acceptance is claimed.


---

# Verified mainline update — 20 December 2026 (P102)
- P100: merged commit `1a33f9a0b56c67b466f8c2ebafb36a17bc73e05a`.
- P101: PR #90, merged commit `b6100f5cd77a0bdd8dd226083dce4e9d76207f97`.
- P102: PR #91, merged commit `cbc83e41ca0620477fe6bee17da1d2cb530ac17c`.
- P102 exact-head `92e2a01bef2fa2737212298d915727a150d1fbb9` passed Ubuntu and Windows: 7 UI, 18 board, and 14 SQLite tests repeated three times on each platform.
- P034–P040, P069, P099–P101, actual Qt UI capture, Windows Alpha and Windows x64 portable package/clean-launch workflows passed on the exact P102 head.
- P102 adds explicit pending-share revocation and aligns metadata-only share audit retention/clear/delete behavior. Revocation cannot undo content after recipient approval/execution.
- Automatic expiry is not implemented. CI is not owner-device acceptance.

## P103 engineering focus
Inspect the runtime's actual cancellation/approval synchronization, then test concurrent approve/revoke, duplicate revoke and cancellation failures. Preserve separate recipient approvals and metadata-only sender audit.


## P103 — approval/revocation race safety (20 December 2026)
- Branch: `qa/p103-approval-revocation-race`.
- Inspected `AgentTaskRuntime.cancel` and `permissions.resolve_request`: both approval and revoke compete to atomically remove the same pending request. The winner owns the outcome; approved/running work is not forcibly interrupted.
- Added cleanup of the in-memory permission-request mapping after task completion.
- Added real-runtime threaded tests: 40 approval/revocation races per invocation, duplicate revocation, and failed cancellation resolution followed by normal approval.
- Dedicated Ubuntu/Windows workflow repeats the focused runtime and permission tests three times.
- Await exact-head CI; no merge or owner-device acceptance claimed.


---

# Verified mainline update — P103 merged / P104 in progress (20 December 2026)
- P103 PR #93 merged as `8365c92885989549680230aa154bf32388089bfd`.
- Exact-head workflow `50642498139` passed on Ubuntu and Windows. The real runtime race suite and P030 permission tests each ran three times per platform.
- P103 enforces a single winner between approval and revocation, cleans completed request mappings, and does not forcibly interrupt approved/running work.
- P104 branch `qa/p104-queued-consent-requests` replaces global pending-request rejection with a bounded FIFO consent queue.
- Each request keeps its own recipient, scope, in-memory payload callback, request ID and consent decision. Only the visible request can be approved; queued requests can be cancelled independently.
- The queue expires stale requests fail-closed and caps pending requests at 32. No task content is persisted and queueing never grants permission.
- Runtime shutdown denies every still-pending request owned by that runtime, including queued requests; approved/running work is not forcibly interrupted.
- Consent UI waits until the runtime has registered its request ID before displaying a prompt.
- P104 exact-head Ubuntu/Windows CI is pending. No merge or owner-device acceptance is claimed.


---

# Verified mainline update — P104 merged / P105 in progress (20 December 2026)
- P104 PR #94 merged as `cddf510c61c7528ca555fbb8655e40c9f518c4ae`.
- Exact-head P104 workflow `50644767109` passed Ubuntu and Windows; P030, P031, P032, P034 task-board and P103 runtime suites each ran three times per platform.
- P031 workflow `50644767133` and P069 workflow `50644767122` also passed on Ubuntu and Windows.
- P104 adds a bounded FIFO consent queue (maximum 32), independent queued cancellation, visible-request-only approval, expiry-on-promotion, and runtime-shutdown cleanup.
- Requests are not shown before runtime ID registration. Banner hide/promotion is serialized. Approved/running work is not forcibly interrupted.
- P105 branch `qa/p105-approval-queue-visibility` exposes active-vs-queued consent state in the assistant task list without persisting ephemeral queue state.
- P105 exact-head CI is pending. No owner-device visual acceptance is claimed.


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
- MP3 is decoded to BATMAN's 24 kHz mono PCM using PyAV. Optional packages: `edge-tts` and `av`.
- Provider registry now distinguishes online no-key services from key-required cloud providers.
- Focused metadata and registry tests run three times on Ubuntu and Windows. A live network smoke test verifies 100+ voices, Arabic and British English locales, and successful British-voice MP3-to-PCM synthesis. Physical speaker playback still needs owner-device acceptance.
- See [handoff/P113.md](handoff/P113.md). This provider is currently a pipeline-wide TTS selection; per-assistant voice routing remains a separate follow-up.


## 21 December 2026 — P120 merged / P121 in progress
- P120 PR #119 merged as `c06acae1bc357cc428f059174733b7fcb42f755e`. All 32 exact-head workflow runs passed on `8c6bb3ff3c094e508dcd9deda67bc206a0679346`, including Windows and Ubuntu P120 lifecycle suites.
- P121 is under development on `qa/p121-smart-eye-head-attention`.
- Implemented state-aware eye/head attention, bounded targets, reduced-motion support, missing-eye-bone fallback, additive source-pose-preserving animation layering, and centralized teardown.
- Added dedicated attention tests, preview integration assertions, and Ubuntu/Windows CI ×3.
- Do not merge until exact-head checks pass. Browser/WebGL review with representative VRM rigs and owner-device acceptance remain separate.
- See `handoff/P120.md` and `handoff/P121.md`.


## P122 — humanoid rig diagnostics (21 December 2026)
- Branch: `qa/p122-humanoid-rig-diagnostics`, stacked on `qa/p121-smart-eye-head-attention`.
- Added `app/dashboard/static/avatar_rig_diagnostics.js` and `tests-js/avatar_rig_diagnostics.test.mjs`.
- Diagnostic is read-only. It reports core/optional bones, capability flags and model-specific fallback guidance; unsupported rigs fail closed and retain imported animation.
- Added `.github/workflows/batman-p122-humanoid-rig.yml`, repeating the focused Node suite three times on Ubuntu and Windows.
- Exact-head CI has not yet been observed; no browser/WebGL or owner-device acceptance is claimed.


## P122 integration update — 21 December 2026
- The live preview imports `diagnoseBatmanHumanoidRig` and displays rig status, enabled layers, missing core bones, fallback recommendations and warnings in a dedicated panel.
- The structured report is exposed as `window.batmanVrmRigDiagnostics` for debugging and manual acceptance; diagnostics are read-only.
- Added a Python page-contract assertion and expanded P122 CI to run Node and Python suites three times on Ubuntu and Windows.
- Latest exact-head P122 CI run: queued/in progress at last check. Do not mark complete until both OS jobs pass.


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
- Branch: `qa/p125-audio-viseme-expression-bridge`, stacked on P124.
- The VRM preview no longer fabricates mouth motion from elapsed time. It accepts actual playback viseme frames through `window.setBatmanVisemeFrame`.
- Five standard VRM mouth channels (`aa/ih/ou/ee/oh`) are derived from audio level, openness and lip width; transitions are smoothed, values clamped, silence closes the mouth, and blink/emotion channels remain independent.
- Tests cover audio-shape differentiation, invalid/silent frames, smoothing and preview integration. Dedicated Ubuntu/Windows CI repeats the focused suites three times.
- Not end-to-end yet: desktop Python playback currently feeds the native Avatar HUD, not this browser preview. P126 must connect the producer and receiver using a bounded local transport and stale-session protection.
- CI and visual/hardware acceptance remain separate.


## 21 December 2026 — current P156 continuation
- P154/P155 are merged into main at `4b3991a08797c1da80f06846e2ab23c08f6b1e28`.
- A04 run `50854080607` completed successfully on both integration and Ollama/Qwen3 Windows jobs. Arabic passed after a retry; physical RTX 3050 and real Android audio remain unmeasured.
- P156 adds conservative Arabic-script transcript viseme hints, preserving PCM timing and intensity authority. Work branch: `qa/p156-arabic-viseme-support`.
- Focused tests and exact-head CI are pending. See `handoff/P156.md`.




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


## P208.23 active continuation
- Branch `qa/p208-23-recovery-activation-rollback-guard`, stacked on P208.22 / PR #255.
- Rechecks the original source after settings activation. A race-time source change restores the original configured root and keeps the destination and recovery journal.
- If settings rollback fails, both data roots and the journal remain preserved; the error explicitly requires manual review.
- Exact-head Ubuntu/Windows CI pending; manual Windows/external-drive acceptance remains outstanding.

- P208.27 removes duplicate push triggers from the focused P208.24–P208.27 workflows. Their PR path filters remain active; exact-head jobs are still queued and must complete before merge.


# BATMAN 1.0 — P208.30 handoff
- Branch: `qa/p208-30-unified-storage-inventory`, based on P208.29 head `f645562f8bc537540a790171756574336c4f7c86` (PR #262).
- Added read-only root aggregator `app/core/unified_storage_inventory.py`, focused tests `tests/test_p208_30_unified_storage_inventory.py`, workflow `.github/workflows/p208-30-unified-storage-inventory.yml`, and `handoff/P208.30.md`.
- Each configured root retains its own quota. Missing roots are distinct from unsafe/unreadable roots; unknown measurements make the aggregate incomplete. Overlapping roots are rejected to prevent double counting.
- No writer changes, automatic cleanup, or universal quota claim. Exact-head Ubuntu CI pending.
- P208.27's audit false positive was corrected on its branch by checking an exact standalone YAML line rather than substring presence. Preserve the PR stack and validate each exact head in dependency order.

- P208.27 correction validation completed: audit workflow run `51183381798` passed, and all 24 associated workflows completed successfully on corrected head `45438d5be8629ad1657d63a3a7d1525120c82a`. Historical failed/cancelled attempts do not describe the corrected head.


## P208.31 — task persistence ownership audit (23 December 2026)
- Branch: `qa/p208-31-task-persistence-ownership-audit`, stacked on P208.30 / PR #263.
- Audited `app/core/task_history_store.py` and `app/core/tasks/store.py`; documented SQLite metadata retention, TaskStore JSON/turn/workdir storage, and automatic finished-task pruning.
- No runtime changes or root registrations. TaskStore constructor sites still need tracing before adding a storage root; the SQLite database must be counted independently from its parent memory directory.
- The existing 500/100 record retention bounds are not triggered by quota fullness, but the task artifact deletion policy must be reconciled with user review/export requirements.
- Documentation-only source audit; no tests run. See `handoff/P208.31-task-persistence-ownership-audit.md`.

- Follow-up traced desktop runtime storage: TaskStore root `app/memory/tasks`, generated reports `app/reports`, and TaskHistoryStore SQLite file `data("memory", "task_history.sqlite3")`. Keep the SQLite file distinct from the task directory; add file-level inventory rather than registering the whole memory parent.

## P208.32 — safe single-file inventory
- Branch: `qa/p208-32-safe-single-file-inventory`, stacked on P208.31 / PR #265.
- Adds file-level inventory for a regular DB file plus SQLite sidecars, with fail-closed path validation and explicit missing/unavailable states.
- Focused tests and Ubuntu workflow committed; exact-head CI pending. No Windows/owner-device acceptance claimed.
- This supports later registration of the task-history SQLite file without registering the overlapping memory parent. See `handoff/P208.32.md`.

- Initial exact-head Ubuntu run `51190200843` passed on the implementation head; a subsequent evidence-only handoff commit requires one final rerun before merge.
# BATMAN 1.0 — P208.33 task-storage root registry handoff

- Branch: `qa/p208-33-task-storage-root-registry`, stacked on P208.32 / PR #266.
- Added `app/core/task_storage_roots.py` to describe the verified desktop task workspace, reports directory and task-history SQLite file as three separate usage-only roots.
- Default paths come from the same production helpers used by the desktop TaskEngine and TaskHistoryStore. Tests also allow injected paths.
- The adapter does not register the `memory` parent, avoiding overlap with `memory/tasks`; `UnifiedStorageInventoryService` remains the authoritative overlap validator.
- Added four focused tests and `.github/workflows/p208-33-task-storage-roots.yml`, including P208.30 regression rerun.
- No runtime/UI wiring, writer quota admission, retention change, deletion, or automatic cleanup. Existing 100-task / 500-record retention behavior remains; task review/export is still required.
- Exact-head CI and Windows/owner-device acceptance are pending. Rollback: revert P208.33 commits on this branch; no user data is modified.

# BATMAN 1.0 — P208.34 task storage review integration

- Branch: `qa/p208-34-task-storage-review-integration`, stacked on P208.33 / PR #267.
- StorageReviewDialog._refresh_usage() now includes the P208.33 task-root registry and displays task workspace, reports and SQLite metadata separately as usage-only categories.
- Unavailable roots are explicitly shown as unavailable; no quota/remaining value is fabricated.
- Added formatter tests and source-wiring regression; dedicated workflow repeats P208.34, P208.33 and P208.30 focused suites.
- No task item deletion/export/move UI, writer quota admission, retention changes or automatic cleanup. Existing automatic retention remains unresolved and must be addressed before quota enforcement.
- Cloud/server task roots and owner-device Windows acceptance remain outstanding.

# BATMAN 1.0 — P208.35 task retention audit

- Branch: `qa/p208-35-task-retention-gap-audit`, stacked on P208.34 / PR #268.
- Added `handoff/P208.35-task-retention-gap-audit.md` with source-backed findings for TaskStore, TaskHistoryStore and AgentTaskPanel.
- Confirmed TaskStore count-prunes finished task JSON/turn files/workdirs beyond 100 and truncates task events beyond 200; TaskHistoryStore count-prunes metadata beyond its default 500 records.
- Existing AgentTaskPanel export is metadata-only. Task payloads, checkpoints, workdirs and generated reports still lack unified per-task review/export/delete controls.
- Documentation-only. No retention or writer behavior changed. Next patch should implement a task-bundle inventory and explicit export/delete, then remove silent pruning/truncation and integrate quota admission after root ownership is registered.
- Cloud/server paths and Windows acceptance remain outstanding.

# BATMAN 1.0 — P208.36 task bundle inventory handoff

- Branch: `qa/p208-36-task-bundle-inventory`, stacked on P208.35 / PR #269.
- Added `app/core/task_bundle_review.py` with read-only per-task artifact grouping for task JSON, checkpoints, task workdir and generated report under the configured reports root.
- Each bundle exposes task identity, assistant attribution, status/timestamps, measured bytes, file count, artifact roles and review issues. Active task statuses are flagged for later destructive-action protection.
- Symlinks are not followed; malformed IDs/records, external reports and duplicate IDs are rejected or surfaced for review.
- Added seven focused tests and `.github/workflows/p208-36-task-bundle-inventory.yml`.
- No UI wiring, export/delete/move, quota admission, retention change or automatic cleanup. Cloud/server roots and Windows/owner-device acceptance remain outstanding.

# BATMAN 1.0 — P208.37 verified task-bundle export handoff

- Branch: `qa/p208-37-verified-task-bundle-export`, stacked on P208.36 / PR #270.
- Added `app/core/task_bundle_export.py` to export one terminal, clean task bundle to an existing user-selected destination directory.
- Export includes task JSON, turn checkpoints, workdir files and contained generated report, under separate task-workspace/task-reports folders.
- Active tasks and bundles with unresolved inventory issues are refused. Existing destination folders are not overwritten.
- Each copied artifact is SHA-256 hashed and checked against the exported copy; a manifest records task metadata, paths, sizes and hashes. Files are staged and the final bundle directory is published only after successful copy/verification.
- Added five focused export tests and `.github/workflows/p208-37-task-bundle-export.yml`; P208.36 inventory regressions run again.
- No GUI, delete/move, quota admission or retention changes. Windows/owner-device acceptance remains outstanding.

# BATMAN 1.0 — P208.38 task storage review UI handoff

- Branch: `qa/p208-38-task-review-export-ui`, stacked on P208.37 / PR #271.
- Added `app/gui/task_storage_review_dialog.py`, reachable through the new REVIEW BACKGROUND TASKS button in Manage Storage.
- Lists task bundles with title, assistant, status, file count and measured size. Active tasks and bundles with unresolved inventory issues are non-selectable for export.
- Adds refresh and export-selected flow using QFileDialog and P208.37's verified TaskBundleExportService. Originals are retained; destination collisions and unsafe bundles are refused by the service.
- Added three focused source-wiring tests and a dedicated workflow that reruns P208.36 inventory and P208.37 export tests.
- No task deletion/move, quota admission or retention change. Windows/owner-device GUI acceptance remains outstanding.

# BATMAN 1.0 — P208.39 explicit task deletion handoff

- Branch: qa/p208-39-explicit-task-delete-v3, stacked on P208.38 / PR #272.
- Added app/core/task_bundle_delete.py with explicit confirmation, safe terminal-state checks, live-worker protection, and reversible quarantine under .batman-deleted-tasks.
- Moves task record, matching checkpoints, workdir files and the generated report only when no other task references that report.
- Adds Deleted Items inventory and restore. Restore refuses to overwrite existing files and reloads the restored task into the live TaskStore cache when the desktop engine is present.
- Added nine service/UI tests and .github/workflows/p208-39-explicit-task-delete.yml; CI also reruns P208.36–P208.38 regressions.
- No permanent purge, quota admission or automatic-retention changes. Cloud/server roots and Windows/owner-device acceptance remain outstanding.

# BATMAN 1.0 — P208.40 no-silent-retention handoff

- Branch: qa/p208-40-disable-silent-task-retention, stacked on P208.39 / PR #275.
- TaskStore.create no longer calls automatic _prune; _prune is retained as a compatibility no-op. TaskStore.mutate no longer truncates event arrays to the old 200-event limit.
- TaskHistoryStore.record and record_result_share no longer delete older metadata when max_records is reached. max_records remains a query page-size bound, not a persistence ceiling.
- AgentTaskPanel's APPLY RETENTION action now requires an explicit confirmation before deleting old terminal metadata. Explicit DELETE SELECTED and CLEAR HISTORY remain user-initiated.
- Added seven tests covering >100 completed tasks, no-op legacy prune, >200 events, task/share history persistence, explicit manual prune and confirmation UI.
- Added .github/workflows/p208-40-no-silent-retention.yml. No quota admission, full history pagination, permanent task purge or Windows/owner-device acceptance yet.

- AgentTaskBoard.cleanup_stale is now a compatibility no-op, and AgentTaskPanel.refresh no longer invokes it. This closes the previous 24-hour stale-task metadata deletion path that ran on the 500 ms refresh timer.
- Test coverage expanded to nine checks, including delegated-task stale-cleanup preservation and confirming periodic refresh no longer invokes cleanup.

# BATMAN 1.0 — P208.49 assistant memory export

- Branch: qa/p208-49-assistant-memory-export, stacked on P208.48 / PR #284.
- Adds a complete local JSON export for the selected assistant profile from the Memory viewer.
- Export validates UTF-8 JSON object content, rejects symlink path components and unsafe source files, refuses existing destinations, atomically publishes and verifies SHA-256.
- A read-only profile path resolver avoids initiating legacy migration merely to select the export source.
- Nine focused regressions and the inherited memory/storage workflow were updated. Exact-head CI passed on run 51280712399; no Windows/owner-device acceptance claimed.
- Export is copy-only and local-only. It never deletes or overwrites the source or an existing destination.

# BATMAN 1.0 — P208.50 assistant memory review

- Branch: qa/p208-50-assistant-memory-review, stacked on P208.49 / PR #285.
- Reviews every saved fact and session summary for the selected assistant profile.
- Corrupt or malformed memory stores fail closed; review path resolution does not migrate memory or write the profile registry.
- Manual deletion requires confirmation and verifies the exact reviewed item's fingerprint before writing. Stale entries are rejected.
- Twelve focused regressions and the inherited memory/storage workflow were added. P208.49 parent CI passed; P208.50 exact-head CI run 51281946019 passed. Desktop/owner-device acceptance remains outstanding.
- No automatic deletion, silent trimming, or bulk removal is introduced.


# BATMAN 1.0 — P208.51 per-assistant memory quota handoff

- Branch: `qa/p208-51-assistant-memory-quota`, based on `qa/p208-50-assistant-memory-review` / PR #286. Do not retarget to main or merge ahead of its parents.
- New service: `app/core/assistant_memory_quota.py`. Settings file: `config/assistant_memory_quotas.json`, stored outside the memory roots. Default quota is 10 MiB per profile; warning threshold defaults to 85%.
- `assistant_memory_quota_snapshot(profile_id, memory_path=None)` returns used/quota/remaining bytes, ratio, warning and full state without creating settings or memory files.
- `set_assistant_memory_quota(profile_id, quota_bytes)` changes one profile only. Existing memory is not modified when a quota is changed.
- `memory_manager.save_memory` now reserves the net growth of the target profile memory file before writing. Fact updates, session summaries and explicit manual deletes all use this path. A rejected growth raises `MemoryQuotaExceeded`; corrupt quota settings raise `MemoryQuotaSettingsError`; the old file is preserved.
- A smaller write is allowed when current usage exceeds a newly lowered quota, so the user can manually remove selected facts/summaries and recover space. No automatic trimming or deletion exists.
- MemoryOverlay displays quota usage and offers a per-assistant MB editor. UI acceptance still requires a Windows/owner-device run.
- Added `tests/test_p208_51_assistant_memory_quota.py` (17 cases) and extended `.github/workflows/p208-47-assistant-memory-storage.yml` to run P208.51 before P208.50 and prior storage regressions.
- Exact-head CI pending at handoff. Do not claim tests passed until the run for the final branch head completes successfully.


# BATMAN 1.0 — P208.52 unified storage audit handoff
- Branch: `qa/p208-52-unified-storage-audit-summary`, based on P208.51 / PR #287. Do not merge before the parent.
- New module: `app/core/storage_review_audit.py`. It combines configured conversation/archive/backup roots with the existing verified task, profile/Persona/avatar, and assistant-memory roots.
- The unified inventory service validates that all roots are disjoint before scanning. A duplicate or nested root raises a visible audit error; the UI does not calculate a potentially double-counted total.
- Complete inventories display TOTAL MEASURED STORAGE. Any unavailable root changes the label to PARTIAL STORAGE MEASUREMENT and names the unavailable roots.
- Root rows distinguish configured quota values from usage-only measurement. This is not one shared quota and does not imply enforcement for usage-only categories.
- Added `tests/test_p208_52_unified_storage_audit.py` (6 cases) and added the suite to `.github/workflows/p208-47-assistant-memory-storage.yml` before P208.51 regressions.
- Exact-head CI pending; no Windows/owner-device acceptance claimed.
- Follow-up test-fixture correction: the P208.51 legacy JARVIS quota-isolation test now starts from valid JSON, preserving the fail-closed rule for malformed existing memory files.

- Archive and Backups retain the existing fallback to the configured Conversations quota when their own quota setting is absent; the audit labels this inheritance explicitly.


# BATMAN 1.0 — P208.80 recovery review readiness
- Branch: qa/p208-80-recovery-review-readiness, stacked on P208.79 / PR #315. Do not retarget to main or merge ahead of its parent.
- Fixed archive evidence initialization in the pending profile-removal review. The archive store is intentionally lazy during normal startup; once Conversations has initialized the session registry and session store, the review now initializes the configured archive store before its first inventory scan.
- If session stores are not ready, the UI explicitly directs the user to open Conversations. If archive evidence is not verified, it explains that the configured Archive folder must be checked and leaves recovery disabled.
- Added an availability status label and keyboard-selection signal wiring. Both mouse and keyboard row selection now update whether guarded retry is available.
- No change to destructive cleanup policy. The action remains disabled unless evidence is verified and preflight allows it; confirmation defaults to No; a fresh inventory and journal fingerprint are checked before lifecycle recovery.
- Corrected a Windows lifecycle test to match the existing descriptor-safe rmtree support error. This changes only the assertion, not production behavior.
- Added tests/test_p208_80_recovery_review_readiness.py and .github/workflows/p208-80-recovery-review-readiness.yml for Ubuntu/Windows Python 3.12.
- Exact-head CI pending. Tests are source/wiring regressions, not a substitute for a live Qt GUI run or owner-device acceptance.
- Next: P208.81 adds an offscreen Qt interaction harness and temporary-root application initialization tests.
- The P208.85 resource request broker is now hardened with cancellable 90-second timers; expiry automatically denies/hides the prompt and advances the queue. See P208.86 handoff.
- P208.86 validation now includes PyQt6 Persona Library and Avatar Studio UI/archive integration suites, including cases skipped by the earlier no-Qt P208.57 workflow.\n
- P208.85/P208.86 resource grant storage now rejects stale/malformed rows and non-canonical identities without rewriting original bytes; see P208.85 and P208.86 handoffs.

- P208.87 must first propagate trusted runtime profile identity through action/plugin dispatch; no OS-resource adapter is safe until this is done. Independent assistant conversation windows remain text-only.
## Approved Freefall Computer Use stream (23 December 2026)
- Freefall integration is approved as BATMAN patches P231–P240; existing P209–P230 numbering remains untouched.
- BATMAN retains authority over permissions, confirmations, assistant/session isolation, task lifecycle, privacy and audit. Freefall is a replaceable MCP backend.
- Default Dry-run; Background only for explicitly selected apps after opt-in and Windows validation. Drive remains disabled until a real consent/takeover/Stop UI is tested.
- No automatic Freefall download/install/update and no vendored upstream source. See `handoff/FREEFALL-PATCH-ROADMAP.md`.
- Planning only; no live desktop control or binary execution claimed. P231 has not started.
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
## 20 December 2026 — Development operating model

- New operating model drafted on branch `process/4-hour-delivery-model`: `docs/DEVELOPMENT_OPERATING_MODEL.md`.
- Planning capacity: four focused engineering hours per active development day, allocated 60% implementation, 25% tests/debugging/regression, 15% review/integration/documentation.
- This is a planning target, not a claim of continuous agent execution or guaranteed unattended daily work.
- Progress is now reported by capability state: implemented, CI-verified on latest PR head, merged, and owner-device accepted. Patch count is not completion percentage.
- Independent lanes may run in parallel only with explicit ownership/interfaces; shared files, dependent work, integration and release remain gated.
- Every patch requires focused tests, current-head CI review, truthful evidence, and handoff updates. No PR is called shipped before merge.
- P082 remains open in PR #60 at the time of this handoff; do not start dependent follow-up work from an assumed merged state.
- Process documentation is awaiting review/merge via PR; it is not yet part of main.
## 20 December 2026 · Mainline reconciliation through P082

- Verified `main` at `7640b393670fd0be9801a758467ba2ecbe875e2d`; PR #60 (P082) is merged.
- P077–P082 are merged in the current mainline. See the reconciled status in `PATCHES.md` for exact capability boundaries.
- P077: rigid GLB attachment bound to assistant profile + exact VRM/asset hashes + explicit allowlisted humanoid anchor. No skinned-mesh retargeting.
- P078–P079: preview selection/attach/remove controls and validated bounded transforms.
- P080: size-ratio heuristic only; not collision detection.
- P081–P082: opt-in world-space bounds helper, now exclusive to the selected accessory and refreshed/cleaned up on selection changes/removal.
- P082 Linux and Windows focused accessory regression suites passed ×3 on the PR head before merge.
- PR #61 (`process/4-hour-delivery-model`) remains open; its four-hour allocation is a planning target, not a claim of continuous execution.
- Owner-PC visual acceptance remains outstanding. Do not present unrelated LOOK/JARVIS/MARK captures as BATMAN evidence.
- Next implementation patch is P083. Select its scope only after inspecting the current UI and tests; require Linux/Windows latest-head CI before merge and actual BATMAN capture before claiming a visible UI milestone.
