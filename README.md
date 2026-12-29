## P208.87 — Trusted runtime assistant identity context
- Branch: `qa/p208-87-trusted-action-profile-context`, Draft PR #330 stacked on P208.86 / PR #328.
- Propagates the process-frozen stable assistant profile ID through action and plugin dispatch. Identity comes only from `runtime_profile().id`; model arguments, display names and Persona text are not trusted.
- Existing action/plugin handler signatures remain compatible. Missing, blank or invalid runtime identity fails closed.
- Ten focused tests and Ubuntu/Windows Python 3.12 CI added. Local tests were not run; exact-head CI is queued. No OS adapters are connected. P208.88 file read/folder listing is gated on P208.87 CI.
- See [P208.87 handoff](handoff/P208.87-trusted-action-profile-context.md).

## P208.86 — Resource Permission Manager
- Branch: `qa/p208-86-resource-permission-manager`, stacked on P208.85 / PR #327.
- Adds a distinct `RESOURCE ACCESS` entry and a scrollable manager for persistent exact-resource grants, showing assistant, resource type, operation and canonical identity with per-grant revoke controls.
- One-time approvals remain ephemeral and are not listed. Corrupt or stale-profile grant stores show an error and are not rewritten. Store parsing now fails closed on invalid/stale rows instead of silently discarding them.
- Real offscreen Qt tests and Ubuntu/Windows CI are pending. No file/folder/link/phone-app adapter is connected yet. See handoff/P208.86-resource-permission-manager.md.

## P208.85 — OS-resource permission request broker and UI
- Branch: `qa/p208-85-resource-permission-ui`, stacked on P208.84 / PR #326.
- Adds a FIFO exact-request broker with one visible prompt, 90-second expiry, 32-request cap, cancellation, stale-ID protection, no-UI default-deny and execution-time re-authorization.
- Adds a separate accessible resource permission banner, thread-safe MainWindow signals and runtime binding. Persistent approval is available only for exact-resource read/list operations; mutations, links and app launches are once-only.
- No OS adapters are wired yet; this UI is not yet invoked by production file/app actions. CI pending. See [P208.85 handoff](handoff/P208.85-resource-permission-ui.md).

## P208.84 — OS-resource capability policy
- Branch: `qa/p208-84-resource-capability-policy`, Draft PR #326 stacked on P208.83 / PR #320.
- Added `app/core/resource_capabilities.py`: separate default-deny capability policy, exact assistant/resource/operation grants, 90-second atomically consumed one-time decisions, exact-resource read/list persistent grants only, mutation/link/app launch one-time only, revocation, versioned atomic persistence, fail-closed corruption handling and privacy-minimized audit.
- Added 12 tests. Exact code/test commit `8b2bb44ce8b5a66157a6633ccc35890376db740a` passed [GitHub Actions run 51374861192](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51374861192) on Ubuntu and Windows: compileall plus 43 tests per platform (12 P208.84, 15 P030, 6 P031, 4 P178, 6 P197).
- This is policy-core only: no UI approval or OS adapter is wired. Do not claim file/folder/link/phone app actions are end-to-end protected yet. See [P208.84 handoff](handoff/P208.84-resource-capability-policy.md).

## P208.83 — Parallel assistant conversation windows
- Tests the production window-opening method and real modeless conversation windows.
- Starts JARVIS and EDITH requests concurrently using a deterministic fake provider; verifies lazy shared provider construction, separate windows, profile-isolated transcripts/persistence, reuse on reopen, and safe behavior after session deletion.
- Real profile-scoped session store and registry; temporary storage. Expanded GitHub Actions run [51370784002](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51370784002) passed on Ubuntu and Windows: 95 tests per platform across P208.83 (1), P208.82 (3), P202 (13), P206 (3), P208.1 (11), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16); compileall passed.
Upstream integration risk: P208.1 / PR #230 still reports `mergeable=false` against P208 / PR #228 despite its P202/P206 test fixes and passing CI. It is five commits behind the parent branch; no force-push or merge was performed. Reconcile this history before integrating the full stack.
- See [handoff/P208.83-parallel-assistant-conversations.md](handoff/P208.83-parallel-assistant-conversations.md).

## P208.82 — Conversations initialization integration
- Exercises the actual `MainWindow._open_assistant_conversations` path with the real Qt Conversations hub and real local settings, quota, session-store and registry services.
- Uses isolated temporary config/conversation/archive/backup roots; verifies JARVIS/EDITH separation, persistence/reload, lazy provider construction, malformed-settings fail-closed behavior and first-run setup cancellation.
- Corrected exact implementation/workflow head `5a26d5a0fb476bf781fdcae8f6c57bfac3e38094` passed GitHub Actions run [51365381640](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51365381640) on Ubuntu and Windows. Compileall and all suites passed on both: P208.82 (3 tests), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16). The first attempt failed before test import because CI omitted `psutil`, required by `gui.theme`; P208.82 workflow now installs it and the corrected run passed. The initial failure is documented, not counted as a pass.
- Does not claim full `MainWindow.__init__`, live provider or owner-device acceptance.
- See [handoff/P208.82-conversations-temp-root-integration.md](handoff/P208.82-conversations-temp-root-integration.md).

## P208.81 — Offscreen Qt recovery-review interaction harness
- Exercises the production profile-removal review method with real PyQt6 widgets on Ubuntu and Windows.
- Covers keyboard selection and missing-store gating, No-default cancellation, confirmed retry with a fresh inventory scan, stale journal fingerprint rejection, and the empty state.
- Uses per-test temporary config/avatar roots and controlled lifecycle services; it does not touch real user data.
- Exact-head Ubuntu/Windows CI passed on commit `50327503e85eb4d707bbc61b1e5b477bb16cbd29` (runs 51363885792 and 51363896326); the inherited P208.58–P208.69 workflow also passed (51363896957). Windows correctly skipped one capability-dependent recursive-cleanup test because descriptor-safe `shutil.rmtree` is unavailable; fail-closed tests passed.
- See [handoff/P208.81-recovery-review-qt-harness.md](handoff/P208.81-recovery-review-qt-harness.md).

## P208.79 — Confirmed and revalidated recovery retry
- Added a confirmation-gated retry action for eligible pending-removal rows. The default answer is No; unsupported or ambiguous rows remain disabled/manual-review only.
- The UI re-scans journal, registry, quarantine and archive evidence before retry. A canonical journal fingerprint is passed into the lifecycle service, which rejects a replaced/changed journal before cleanup.
- Failures retain the recovery journal and surface the error; success refreshes the inventory. The action does not restore the removed assistant or delete archived conversations.
- Added stale-snapshot/preflight and lifecycle fingerprint regressions plus Ubuntu/Windows Python 3.12 CI for P208.74–P208.79. Exact-head CI pending.
- See handoff/P208.79-confirmed-recovery-retry.md.

## P208.78 — Platform-aware recovery review guidance
- Pending-removal review now explains whether the current runtime supports descriptor-safe recursive cleanup and recommends guarded retry, retention on a capable platform, finalization of a missing quarantine, or manual review.
- The table and selected-row details show the recommended next step and rationale. The UI remains read-only and never retries or deletes files.
- Added seven classifier tests, UI source regressions, and Ubuntu/Windows Python 3.12 CI for P208.74–P208.78. Exact-head CI pending.
- See handoff/P208.78-recovery-review-guidance.md.

## P208.77 — Recovery retry and evidence-retention contract
- Added tests proving unsupported-platform cleanup failures can be retried without losing the journal or quarantined avatar data.
- Added transient cleanup-error retention, missing-quarantine completion, and idempotent second-call coverage.
- Added Ubuntu/Windows Python 3.12 CI for P208.77 and P208.74–P208.76 regressions. Exact-head CI pending.
- See handoff/P208.77-recovery-retry-contract.md.

## P208.76 — Platform-safe recursive profile cleanup
- Recursive quarantine deletion now requires Python/platform `shutil.rmtree.avoids_symlink_attacks`; unsupported platforms fail closed and preserve recovery evidence instead of using an unsafe fallback.
- Regular files and final symlinks are unlinked as single entries; special filesystem types are rejected.
- Added four focused tests and Ubuntu/Windows Python 3.12 CI. Windows may intentionally retain a cleanup-pending quarantine if descriptor-safe recursive deletion is unavailable.
- See handoff/P208.76-platform-safe-cleanup.md.

## P208.75 — Recovery journal no-follow reads
- Added shared path safety helpers for ancestor-chain validation and bounded no-follow file reads.
- Recovery journal reads now verify parent-chain and file identity before decoding; quarantine cleanup revalidates the avatar root and entry identity.
- Added five recovery-path regression tests and Ubuntu/Windows CI. Recursive path-based directory deletion remains a documented P208.76 risk.
- See handoff/P208.75-recovery-path-safety.md.

## P208.74 — Deterministic profile-removal path race tests
- Added six deterministic race-injection cases covering journal/avatar chain changes, parent-directory replacement between lstat/open, no JSON decode of an outside file, and no persistent data changes.
- Added Ubuntu/Windows CI for P208.74 and the P208.68–P208.73 lifecycle regression stack; exact-head CI pending.
- Symlink-dependent tests skip explicitly where the runner lacks permission. See handoff/P208.74-path-race-tests.md.

## P208.73 — Complete profile-removal path-chain validation
- Added ancestor-by-ancestor lstat validation for journal and avatar quarantine roots; symlinked or non-directory ancestors fail closed.
- Snapshots normalized path/device/inode identities and rechecks chains during enumeration and inspection to detect replacement.
- Added six path-chain regression tests and Ubuntu/Windows CI; exact-head CI pending.
- Read-only only: no journal, archive, quarantine, profile or avatar mutation. See handoff/P208.73-path-chain-validation.md.

## P208.72 — Profile-removal conversation archive evidence
- Branch: `qa/p208-72-archive-evidence-review`, stacked on P208.71 / PR #307.
- Compares journal-recorded conversation IDs with the decoded, profile-scoped archive store.
- Shows verified schema/identity matches, missing records, ambiguous duplicate/foreign identities, and explicit not-initialized/unreadable states.
- Review classification fails closed when archive evidence is incomplete or unavailable. No archive, journal, quarantine or profile data is modified.
- Ubuntu/Windows CI is pending. "Verified" is schema/identity matching, not cryptographic integrity; owner-device GUI acceptance remains separate.
- See [P208.72 handoff](handoff/P208.72-archive-evidence.md).

## P208.71 — Read-only profile-removal journal review
- Branch: `qa/p208-71-removal-journal-review`, stacked on P208.70 / PR #306.
- Adds a header REVIEW action and an accessible, read-only desktop dialog that lists interrupted profile-removal journals even when the affected assistant is no longer registered.
- Shows profile identity, registry presence, validated journal state, archived-conversation count, quarantine status, validation issue and selected record paths.
- Journal and quarantine inspection is fail-closed: regular-file/schema/identity/state checks, `lstat` handling, profile-scoped quarantine path validation, and no symlink following.
- No restore, retry, cleanup, delete or journal mutation is available in this screen.
- Adds focused service/UI tests and Ubuntu/Windows CI including P208.70–P208.68 regressions. Exact-head CI pending; no device GUI acceptance claimed.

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


> Current branch-aware status. Older snapshots below are retained as history; use the active stack below for continuation.

## Integration baseline

- `main` latest merged source patch: **P173 / PR #188**, merge `3897e717cb3512d610367d952af8e246619622f3`.
- Current `main` HEAD is `19418052013f87eefbd8f20e3b82ae92ec49d635`, a documentation-only P208.45 handoff commit. P208.43–P208.45 handoff files on main do not mean their source implementations have merged.
- The P208.43–P208.55 storage/conversation development remains an unmerged stacked branch/PR chain. Do not treat main as the newest implementation state.

## Active development stack

- P208.45 / PR #281 → P208.46 / PR #282 → P208.47 / PR #283 → P208.48 / PR #284 → P208.49 / PR #285 → P208.50 / PR #286 → P208.51 / PR #287 → P208.52 / PR #288 → P208.53 / PR #289 → P208.54 / PR #290 → P208.55 / PR #291 → P208.56 / PR #292 → P208.57 / PR #293 (active draft child).
- P208.51 adds independent assistant-memory quotas; P208.52 adds the overlap-checked unified storage audit; P208.53 adds read-only item-level review for profile, Persona and avatar assets.
- P208.51–P208.56 remain draft/unmerged; P208.56 CI is pending. P208.54 adds narrowly scoped Persona/VRM export. PR #290 exact head `1d47f592110973d12b1459617f0e06bd95b240d8` passed P208.54 Ubuntu/Windows and P208.53 Ubuntu workflows. P208.55 adds strict saved-Persona restore; code head `883e5a2124ca4095727a2c8002ec9f31b84a001f` passed its 18-test suite and inherited regressions on Ubuntu and Windows. PR #291's subsequent documentation head `ed95adcd6ea97289904e503275749435959d6947` passed P208.55, P208.54 and P208.53 PR workflows. Both PRs remain draft and unmerged.
- Preserve dependency order and do not merge children before parents.

## Product scope and acceptance
- P001–P200 describe the whole product roadmap, not an interface-only roadmap. P208 extends it because source review found additional conversation-storage and recovery gaps.
- The active stack contains independent assistant sessions, provider routing, separate conversation windows, search/rename/pinning/export/capacity/clear-history, local persistence, backup recovery, profile lifecycle, quota review, verified migration and recovery-integrity safeguards.
- Owner-device Windows/Linux GUI, screen-reader, physical audio, Android pairing, external-drive and browser/WebGL/VRM acceptance remain separate from automated CI.
- The interface is not declared complete. The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

## P208.55 — safe saved Persona import and restore
- Branch: `qa/p208-55-persona-import-restore`, stacked on P208.54 / PR #290; PR #291 remains draft and unmerged.
- Adds strict import of the versioned `batman.saved-persona.v1` JSON emitted by P208.54. Preserves the stable Persona ID and source-preset provenance.
- The domain API rejects duplicate IDs/names and full libraries before writing; no existing Persona is overwritten. Optional ID/name overrides must be explicit.
- Rejects duplicate JSON keys, unsupported schemas, unknown fields, malformed data, invalid IDs/provenance, oversized files, non-regular files and symlinked paths.
- Adds an import action with a second confirmation defaulting to No. The source export file remains unchanged; no profile or Avatar state is automatically edited.
- Adds 18 focused tests, including symlinked-store refusal and maximum-length Unicode round trip. Earlier 16-test code head passed on Ubuntu and Windows; expanded exact-head validation is pending.
- No owner-device GUI acceptance is claimed.
- Next: a separate VRM import/restore transaction with staging, validation, backup and rollback. Do not reuse AvatarModelStore's current destructive replace behavior without a new transaction.

## P208.54 — safe per-item assistant asset export
- Branch: `qa/p208-54-safe-profile-asset-export`, stacked on P208.53 / PR #289.
- Adds explicit export for exactly one saved Persona as versioned `batman.saved-persona.v1` JSON, using the Persona domain API and a strict field allowlist.
- Adds export for exactly one assistant's VRM model through `AvatarModelStore`; validates VRM bytes, profile ownership, metadata size and SHA-256 before publishing.
- Both actions require an absolute path in an existing folder, correct extension, no symlink components, destination outside managed config storage, and atomic no-replace publication. Existing files are never overwritten; originals remain in place.
- Assistant Asset Review exposes two domain-scoped export actions. Generic profile/config/credential/appearance/accessory export, move and delete remain unavailable. Persona import is implemented separately in P208.55; VRM import remains deferred.
- Adds 20 focused tests covering schema, identifiers, owner checks, integrity, malformed VRM, symlinks, no-overwrite, managed-root boundaries and UI wiring.
- Dedicated Ubuntu/Windows workflow compiles app/tests and runs P208.54 plus P208.53/P208.46/P208.47 regressions. An earlier 16-test P208.54 run passed on both operating systems; expanded 20-test exact-head run is pending.
- No Windows owner-device GUI or user acceptance is claimed.
- Next: design a separate transactional VRM import/restore flow with backup and rollback. Do not add generic delete or move actions.

## Latest continuation — P208.3 (22 December 2026)
- P208.3 adds a validated last-known-good backup for each assistant's local conversation snapshot. A damaged primary snapshot can fall back to the previous validated snapshot; the UI explicitly warns that the newest changes may be missing.
- Snapshot writes use a same-directory temporary file, flush/fsync, atomic replace, and parent-directory fsync where supported. A corrupt primary is never rotated over a known-good backup.
- Recovery remains profile-isolated. If both primary and backup are invalid, loading fails closed rather than silently dropping conversation history.
- P208.3 is stacked on P208.2 / PR #233; exact-head Ubuntu/Windows CI pending. Manual Windows recovery acceptance remains required.

---

## Latest continuation — P208.2 (22 December 2026)
- P208.2 connects the explicit local JSON session store to the interactive session registry. When the conversation hub initializes, it restores each assistant's saved sessions; every create, completed exchange, rename, pin, clear, close and delete is persisted automatically.
- Failed writes roll back the in-memory mutation and surface an error. Storage remains local, profile-isolated and plaintext; no silent volatile fallback.
- P208.2 is open on `qa/p208-2-automatic-session-persistence`, stacked on P208.1 / PR #230. Exact-head Ubuntu/Windows CI is pending.
- Manual Windows restart acceptance is still required.

---

## Latest verified continuation — 22 December 2026
- Integrated mainline: P173 / PR #188, merge `3897e717cb3512d610367d952af8e246619622f3`. The current main ref also contains a follow-up documentation cleanup commit; it does not integrate the later stacked work.
- P174–P199 remain an ordered interface/accessibility PR stack; P200–P207 build profile-isolated interactive conversations and lifecycle controls.
- P208 / PR #228 adds an explicit, opt-in local JSON session store; exact-head Ubuntu/Windows CI is pending.
- P208.1 is active on `qa/p208-1-session-store-validation`, stacked directly on P208. It hardens schema-version, role, timestamp, session-ID and duplicate-ID validation. Exact-head CI is pending.
- Do not merge P208.1 before P208 and its prerequisites. See `handoff/P208.md` and `handoff/P208.1.md`.
- Manual Windows/Linux GUI, screen-reader, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.
- Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

## Current development continuation — 22 December 2026
- Mainline: P173 / PR #188. P174–P199 remain an ordered, unmerged stack.
- P200 adds isolated session storage; P201 adds session-scoped provider routing.
- P202 adds independent modeless Qt conversation windows.
- P203 adds profile-scoped search, rename and provider-lazy history browsing.
- P204 adds profile-scoped pinning and pinned-first ordering.
- P205 adds explicit UTF-8 Markdown export to a user-selected local file.
- P206 adds session capacity feedback and prevents unhandled capacity errors.
- P207 adds confirmed transcript clearing while preserving session metadata.
- P200 and P201 exact-head Ubuntu/Windows workflows passed; P202–P207 workflows remain queued. Manual Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

## Current development continuation — 22 December 2026
- Mainline: P173 / PR #188. P174–P199 remain an ordered, unmerged stack.
- P200 adds isolated session storage; P201 adds session-scoped provider routing.
- P202 adds independent modeless Qt conversation windows.
- P203 adds profile-scoped search, rename and provider-lazy history browsing.
- P204 adds profile-scoped pinning and pinned-first ordering.
- P205 adds explicit UTF-8 Markdown export to a user-selected local file.
- P206 adds session capacity feedback and prevents unhandled capacity errors.
- Exact-head CI for P200–P206 is pending verification. Manual Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

## Current development continuation — 22 December 2026
- Mainline: P173 / PR #188. P174–P199 remain an ordered, unmerged stack.
- P200 adds isolated session storage; P201 adds session-scoped provider routing.
- P202 adds independent modeless Qt conversation windows.
- P203 adds profile-scoped search, rename and provider-lazy history browsing.
- P204 adds profile-scoped pinning and pinned-first ordering.
- P205 adds explicit UTF-8 Markdown export to a user-selected local file.
- Exact-head CI for P200–P205 is pending verification. Manual Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

## Current development continuation — 22 December 2026
- Mainline: P173 / PR #188. P174–P199 remain an ordered, unmerged stack.
- P200 adds isolated session storage; P201 adds session-scoped provider routing.
- P202 adds independent modeless Qt conversation windows.
- P203 adds profile-scoped search, rename and provider-lazy history browsing.
- P204 adds profile-scoped pinning and pinned-first conversation ordering.
- Exact-head CI for P200–P204 is pending verification. Manual Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

## Current development continuation — 22 December 2026
- Mainline: P173 / PR #188. P174–P199 remain an ordered, unmerged stack.
- P200 adds isolated session storage; P201 adds session-scoped provider routing.
- P202 adds separate modeless Qt conversation windows.
- P203 adds profile-scoped conversation search and rename with immediate open-window title updates; history can be browsed before provider setup.
- Exact-head CI for P200–P203 is pending verification. Manual Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

## Current development continuation — 22 December 2026
- Mainline: P173 / PR #188. P174–P199 remain an ordered, unmerged stack.
- P200 adds isolated session storage; P201 adds session-scoped provider routing and atomic turn storage.
- P202 adds a profile-scoped conversation hub and separate modeless Qt conversation windows with worker-thread provider calls.
- Exact-head CI for P200–P202 is pending. Manual Windows/Linux desktop, screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.

---

## Current development continuation — 22 December 2026
- Mainline: P173 / PR #188. P174–P199 remain an ordered, unmerged stack.
- P200 / PR #220 adds the isolated interactive session registry.
- P201 adds session-scoped provider routing, per-session serialization, profile-specific persona/memory context, cross-profile rejection and atomic turn storage.
- P201 is a backend integration step only; independent desktop chat windows and UI wiring remain future work.
- Exact-head CI for P190–P201 is pending. Manual Windows UI/screen-reader, audio, Android and browser/WebGL/VRM acceptance remains outstanding.
- The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.
## Verified continuation — 22 December 2026
- Latest merged patch: P173 / PR #188; merge commit `3897e717cb3512d610367d952af8e246619622f3`.
- Main currently points to `f3d4e08e668efb025b3884c23f9bf7355248a785`; the final commit removes an accidentally published unmerged P203 handoff and does not integrate later stacked PRs.
- P174–P199 are an ordered interface/accessibility stack. P200–P207 add independent interactive conversation sessions and lifecycle controls.
- P208 / PR #228 adds explicit opt-in local JSON persistence, stacked on P207. Its exact-head Ubuntu/Windows workflows are queued.
- P208.1 / PR #230 hardens snapshot validation, stacked on P208. Its exact-head Ubuntu/Windows workflows are queued.
- PR #231 reconciles the post-engine backlog to P209–P230; every item remains gated until the Self-Development Engine is implemented, tested and accepted.
- The 200-patch roadmap covers the whole product, not only the interface. The Autonomous Self-Development Engine remains deferred until interface completion and explicit user acceptance.
- Manual Windows/Linux GUI, screen-reader, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate from CI.

---

# BATMAN 1.0

Independent, non-commercial Windows extension project based on [FatihMakes/Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII). BATMAN is a separate project; do not modify upstream or mix it with Abshdy AI or other assistant projects.

## Current development state

- Latest merged source patch: **P208.45** on `main`; current main head `19418052013f87eefbd8f20e3b82ae92ec49d635`.
- P208.52 is active on PR #288, stacked on P208.51; six focused tests and the inherited memory/storage workflow passed on code head `7906fdffa802bb9b61910d323e18741881634c18`. PR remains draft and unmerged.
- P208.53 is active on `qa/p208-53-profile-asset-review`, stacked on P208.52; read-only item-level review for assistant profiles, Personas and avatar assets is implemented. All seven exact-head PR workflows passed on `1f1ab8e606e876230e44cb7454a5ff3cc19436ff`; no Windows owner-device GUI acceptance is claimed.
- The approved P001–P200 roadmap covers the complete product; it does not define a fixed interface-only patch count. P201 onward continues conversation and storage work.
- The interface is not yet accepted as complete. Owner-device Windows GUI, physical microphone/speaker, Android pairing and browser/WebGL/VRM acceptance remain separate.
- Autonomous Self-Development Engine remains deferred until interface completion and user acceptance.

## Windows Alpha

[Portable x64 build and setup evidence](handoff/A03.md) · [Source Alpha and LOOK screenshots](handoff/A02.md) · [MARK phone, camera and power review](handoff/MARK-CAPABILITIES.md)

Extract the full portable package outside the original MARK installation and open `BATMAN.exe`. The desktop is branded BATMAN 1.0. ALFRED is the default assistant; JARVIS and other assistant profiles remain independently selectable. A provider or separately installed model is required for conversation.

The Alpha is not full product acceptance. Profile/Persona changes remain restart-to-apply; live desktop profile switching and multiple independent interactive desktop sessions are not claimed. Physical microphone/speaker, Android pairing, browser/WebGL VRM rendering and owner-device performance require separate acceptance. See [the approved roadmap](ALPHA_ROADMAP.md).

## Project rules and history

Read [AGENTS.md](AGENTS.md), [HANDOFF.md](HANDOFF.md), [PATCHES.md](PATCHES.md) and [NEXT_PATCH.md](NEXT_PATCH.md) before changing the application. See [the upstream import](handoff/UPSTREAM-IMPORT.md), [contents checklist](CONTENTS_CHECKLIST.md), [original verification](handoff/IMPORT-VERIFICATION.md) and [current status](PROJECT_STATUS.md).

Keep BATMAN, assistant identities (including ALFRED and JARVIS), Personas and Avatars separate. Sensitive actions require explicit approval. Never claim CI proves owner-device, physical audio, Android or visual VRM acceptance. The Autonomous Self-Development Engine is deferred until the user-facing interface is complete and accepted.

The BATMAN desktop defaults to a Gotham-inspired gold-on-black palette; users can choose another accent in Appearance. The default background includes a quiet Gotham skyline, with grid, hex, stars and plain alternatives.


## Current storage audit — P208.29
The active development audit found that storage quotas are per-root and apply to cooperating writers that receive a quota manager; they are not yet a universal cap over every BATMAN data category. Migration/profile journals and avatar data need a unified read-only inventory before enforcement can safely be centralized. See `handoff/P208.29-storage-writer-audit.md`. This audit is on an unmerged branch and is not part of the verified mainline.

The P208.29 audit also identified task history/workdirs, avatar models/appearance/accessories, saved Personas and long-term memory as additional persistent categories needing ownership and quota review.


## P208.30 active work (23 December 2026)
- `qa/p208-30-unified-storage-inventory` is stacked on P208.29 / PR #262 at `f645562f8bc537540a790171756574336c4f7c86`.
- Adds a read-only aggregation layer for separately configured roots, explicit `measured` / `not_created` / `unavailable` states, per-root quota semantics and top-level category totals. It refuses overlapping roots to prevent double counting.
- Focused Ubuntu compile/test workflow is committed; exact-head CI is pending. No runtime UI integration or universal quota enforcement is claimed.
- P208.27's audit failure was traced to a substring check matching its own embedded test expression; the audit was corrected to inspect exact top-level YAML lines on its branch. The parent stack still needs exact-head validation.

- Follow-up validation: corrected P208.27 exact-head audit passed on `45438d5be8629ad1657d63a3a7d1525120c82a` (run `51183381798`); all 24 associated current-head workflows completed successfully. Earlier failed/cancelled runs are historical.

## P208.49 — assistant memory export
The assistant memory viewer offers a verified local JSON export for the selected assistant profile. Export validates the source, rejects unsafe symlink paths and existing destinations, publishes atomically without overwriting, and verifies SHA-256. The read-only path resolver avoids triggering legacy-memory migration. Exact-head CI passed on run `51280712399`; owner-device acceptance remains outstanding.

## P208.50 — assistant memory review and manual deletion
The assistant memory viewer reviews all saved facts and the full session-summary history. Corrupt or malformed stores fail closed. Each deletion requires confirmation and a fingerprint check against the exact reviewed item; stale views cannot delete changed data. Stored text is HTML-escaped. Exact-head CI passed on run `51281946019`; no automatic cleanup or retention trimming is introduced.

## P208.51 — per-assistant memory quota
Each assistant now has an independent, configurable memory quota with measured used, total and remaining space, plus a warning threshold in the Memory viewer. Every memory and session-summary save reserves its net growth before writing. Exceeding the quota blocks the write without deleting, trimming or overwriting existing data. Lowering a quota never changes existing memory, and explicit manual reductions remain possible. Focused CI is pending; Windows/owner-device acceptance is not claimed.


## P208.52 — unified storage audit summary
Manage Storage now builds one overlap-checked read-only inventory spanning configured Conversations, Archive and Backups, background task workspace/reports/history, assistant configuration/Personas/avatars, and assistant memory/legacy memory. The screen reports a combined measured total only when every configured root is measurable; otherwise it labels the result partial and names unavailable roots. Each root is separately marked as having a configured quota value or as usage-only. This aggregate is informational and does not imply one shared quota or enforcement for usage-only roots.

- Scanner hardening addendum: caps journal size at 1 MiB, opens journal descriptors with `O_NOFOLLOW` where supported, checks the opened file identity/type, rejects unhashable/unsupported states and duplicate archive IDs, and rejects unsafe/symlinked avatar roots.
- Focused inventory coverage now includes 16 cases; the UI wiring suite contains 5 checks.
- Resource permission broker requests now have a real 90-second timer; expiry automatically denies and removes the request, hides the active prompt and advances the queue. Timer handles are cancelled on resolve/cancel/unbind/UI failure. A deterministic injected-timer regression covers the behavior.
- P208.86 CI now also runs the real PyQt6 Persona Library and Avatar Studio dialog/accessibility/archive integration suites; this reruns older Avatar Creator UI cases previously skipped because PyQt6 was missing. WebEngine remains an optional runtime dependency and is not claimed as owner-device validated.\n
- P208.86 also incorporates P208.85's persistence-integrity correction: malformed/stale profile rows and non-canonical stored identities now block all persistent grant access without silently rewriting the store. Both cases have regression coverage.

- Architecture gate for resource adapters: action/plugin dispatch currently lacks a trusted profile ID. P208.87 must propagate the cached runtime identity before any file/folder/browser/phone adapter is connected; see NEXT_PATCH.md.
