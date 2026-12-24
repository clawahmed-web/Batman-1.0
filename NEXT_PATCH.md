# Current patch — P208.92

Branch: `qa/p208-92-atomic-grant-store`, stacked on P208.91 / PR #334. Hardens persistent OS-resource grant writes with a unique same-directory temp file, POSIX 0600 permissions, file flush + fsync before atomic replacement, best-effort directory fsync, and cleanup on failure. Adds tests for atomic-replace failure preserving the previous store, flush failure, no temp residue, POSIX file mode, and concurrent same-manager grants/revokes. Cross-platform workflow includes P208.84, P208.86 and P208.91 regressions. Exact-head CI pending; no local test run claimed. Cross-process locking is explicitly not claimed. See handoff/P208.92-atomic-resource-grant-store.md.

# Next patch after P208.92

P208.93: review cross-process coordination and store-path trust boundaries, including symlink/non-regular store files and multiple independent manager instances. Only implement platform locking after POSIX and Windows semantics are reviewed and tested. Keep all default-deny behavior and Windows filesystem fail-closed boundary intact.

# Current patch — P208.91

Branch: `qa/p208-91-broker-lifecycle-revocation`, stacked on P208.90 / PR #333. Adds real Qt/broker lifecycle integration for queued-request visibility, timeout cancellation, unbind/teardown cancellation of active and queued requests, and revocation taking effect on the next request. Uses real banner/broker/capability manager with temporary stores and deterministic timers. Dedicated Ubuntu/Windows workflow includes P208.85, P208.89, P208.90, P208.86 and P208.87 regressions. Exact-head CI pending; no local tests claimed. See handoff/P208.91-broker-lifecycle-revocation.md.

# Next patch after P208.91

P208.92: inspect and harden permission-store persistence/revocation atomicity. Add concurrent grant/revoke tests, interrupted temporary-write recovery, and fail-closed behavior when store or audit persistence fails. Do not weaken denial defaults or enable Windows filesystem access before a native Win32 handle-pinned backend is reviewed.

# Current patch — P208.90

Branch: `qa/p208-90-resource-permission-ui-integration`, stacked on P208.89 / PR #332. Adds end-to-end Qt resource-permission integration tests using the actual banner, broker, and capability manager: one-time approval executes exactly once, exact assistant/resource identity is visible, persistent approval is displayed and revoked through the real ResourcePermissionManagerOverlay, prompt close denies, and corrupt grant storage fails closed. Dedicated Ubuntu/Windows workflow also runs inherited P208.85, P208.89, P208.86 and P208.87 regressions. Exact-head CI pending; no local tests claimed. See handoff/P208.90-resource-permission-ui-integration.md.

# Next patch after P208.90

P208.91: queued request visibility, timeout expiry, broker unbind/UI teardown, and revocation during pending authorization. Verify stale/queued request IDs cannot be approved, teardown cancels every pending operation, and a revoked persistent grant is not honored on the next access attempt. Keep Windows filesystem access fail-closed until a separately reviewed native Win32 handle-pinned backend is implemented. Do not add resource mutation, browser, or phone-app operations.

# Current patch — P208.89

Branch: `qa/p208-89-file-access-broker-integration`, stacked on P208.88 / PR #331. Adds real integration tests for the read-only file adapter through the actual OS-resource permission broker and capability manager: exact-file one-time approval and consumption, denial/cancellation without execution, and persistent JARVIS-versus-EDITH grant isolation. Windows keeps the deliberate fail-closed file-I/O boundary; its broker denial/cancellation tests still run. Exact-head CI pending; no local test run claimed. Parent P208.88 head `87b3d7b10f215cfc860e8ea58d04dfbeacee4be5` passed Ubuntu and Windows in PR run 51467182525 and push run 51467178339, including compileall and inherited P208.86/P208.87 regressions. See handoff/P208.89-file-access-broker-integration.md.

# Next patch after P208.89

P208.90: close the trusted UI loop for read-only resource access. Inspect the production permission banner wiring and add end-to-end Qt tests for exact target disclosure, assistant identity display, once/always availability, denial, cancellation, timeout, and revoke-before-request behavior. Keep tests isolated from real home directories and use real broker/store instances. Do not claim Windows read/list support until a separately reviewed Win32 handle-pinned backend exists. Do not expose mutation, browser, or phone-app operations.

# Current patch — P208.87

Branch: `qa/p208-87-trusted-action-profile-context`, stacked on P208.86 / PR #328. Propagates the process-frozen stable assistant profile ID through action and plugin handlers. Model arguments and display names are not identity sources. Legacy handler signatures remain compatible. No OS adapters are connected. Ten focused regressions and Ubuntu/Windows CI are present. First exact-head PR run `51396861141`: Windows passed compileall + 10 P208.87 + 15 P208.84 tests; Ubuntu passed compileall + 10 P208.87 tests but exposed a POSIX test-fixture bug in inherited P208.84 test `test_noncanonical_persistent_identity_is_not_silently_normalized` (the `Path` constructor erased `/./`). The fixture now builds the noncanonical identity as raw text, and the workflow path filter now includes the P208.84 test. Correction commits: `c6d2a6690444d35632e47beaf731348c037030e9` and `fdc0161e39d05cd794312eb83d608119f1fcf5a7`. Await exact-head rerun before validation. See `handoff/P208.87-trusted-action-profile-context.md`.

# P208.88 preflight — source audit findings (not implementation)

- Existing `app/actions/file_controller.py` combines list/read with create/write/delete/move/copy/rename. Its `_SAFE_ROOTS` currently contains only `Path.home()`; `_is_safe_path()` resolves paths for containment but does not perform descriptor-level race revalidation. Do not route P208.88 privileged reads through the legacy dispatcher or treat its path check as sufficient.
- Existing `app/core/path_safety.py` provides non-symlink directory-chain snapshots and `read_regular_file_no_follow()` with file/parent identity checks. It is currently a profile-lifecycle helper, so P208.88 must add dedicated tests before reusing or extending it for user-resource access.
- Existing `ResourcePermissionBroker.request()` binds a queued approval to exact profile/resource/operation data, has timeout/cancel/no-UI fail-closed paths, and runs the approved closure asynchronously. The adapter closure must capture the trusted profile ID and canonical target, then revalidate the target immediately before I/O.
- Existing `ResourceCapabilityManager` canonicalizes file/folder resource identities and supports exact-resource persistent read/list grants plus one-time approvals for other operations. Folder grants are exact, not recursive.
- The legacy home-only root list is not a complete product-level root policy. Before implementing P208.88, define a single testable allowed-root resolver that uses approved home/known-folder roots, rejects ambiguous or unavailable roots, and does not broaden to arbitrary absolute paths.
- Required P208.88 tests: temporary allowed roots; traversal and symlink escape; final-component symlink; parent-directory replacement; file replacement; directory replacement; bounded regular-file read; hidden/unsupported entries; exact folder grant isolation; two-profile separation; queued approval/cancel/timeout/revoke; and Windows reparse-point behavior. No writes, deletes, browser navigation or phone-app launch.

# Next patch after P208.87

P208.88 is gated on successful exact-head P208.87 CI. Add file read and folder listing only, through the P208.84 capability policy and P208.85 request broker. Resolve targets only beneath existing allowed roots; show the exact canonical target; bind approval to the trusted runtime profile ID; and re-check canonical path identity immediately before opening/listing. Reject traversal, symlink escapes and TOCTOU substitution. Add Ubuntu/Windows temporary-root tests for concurrent assistant isolation, persistent/one-time grants, revoke, cancellation, timeout, stale requests, missing UI and corrupt stores. Do not add writes/deletes, browser links, phone-app launch or unrestricted computer control. Independent assistant conversation windows remain text-only. Autonomous Self-Development Engine remains deferred until the complete interface is explicitly accepted.

# Current patch — P208.83

Branch: `qa/p208-83-parallel-assistant-conversations`, stacked on P208.82 / PR #318. Exercises the production conversation-window opening method and real Qt dialogs with a real profile-scoped session registry/store. A deterministic fake provider tests concurrent JARVIS/EDITH requests, one lazy shared service, independent transcripts, window reuse and safe behavior after session deletion. Conversation-window test commit `21126373f4e92bc04ff883b8e365182e1c2a3eca` and expanded workflow commit `e00bd62aaf8b76ce7e6094add3752017ece18f59` passed run 51370784002 on Ubuntu and Windows: 95 tests per platform across P208.83 (1), P208.82 (3), P202 (13), P206 (3), P208.1 (11), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16); compileall passed. The initial attempt exposed a test assertion bug; corrected commit passed. See handoff/P208.83-parallel-assistant-conversations.md.

# Next patch after P208.83

**Preflight blocker:** Upstream integration risk: P208.1 / PR #230 still reports `mergeable=false` against P208 / PR #228 despite its P202/P206 test fixes and passing CI. It is five commits behind the parent branch; no force-push or merge was performed. Reconcile this history before integrating the full stack.

P208.84: audit and implement a distinct OS-resource capability permission layer for file, folder, link and phone-app access. Do not extend or reinterpret P030 `core.permissions`: it is assistant-to-assistant data-sharing consent, and P031 AgentHub explicitly does not grant filesystem, device or network access. Start by inventorying existing file/link/app adapters and defining exact resource identifiers, per-assistant scope, one-time/persistent grant rules, revocation, audit, timeout, cancellation and default-deny behavior. Only connect real platform handlers that exist; unsupported phone-app actions must remain unavailable rather than simulated. Use temporary roots and stubbed external handlers in CI. Then audit Persona Library and Avatar Creator end-to-end, including independent selection and persistence. Do not start Autonomous Self-Development Engine until the interface is complete and explicitly accepted.

# Current patch — P208.82

Branch: `qa/p208-82-conversations-temp-root-integration`, stacked on P208.81 / PR #317. Exercises the real `MainWindow._open_assistant_conversations` production entry path with the actual Qt hub, storage settings/quota managers, session store and registry under temporary roots. Covers session creation/persistence/reload, JARVIS/EDITH profile isolation, lazy provider construction, corrupt-settings fail-closed behavior and first-run cancellation without default-root creation. Corrected implementation/workflow head `5a26d5a0fb476bf781fdcae8f6c57bfac3e38094` passed Ubuntu/Windows in run 51365381640: P208.82 (3), P208.81 (5), P208.80 (6), P208.79 (8), P208.3 (29), and P208.10 (16) tests per platform; compileall passed. The first attempt exposed missing CI-only psutil; it was added and the corrected run passed. Full MainWindow constructor and owner-device acceptance remain separate. See handoff/P208.82-conversations-temp-root-integration.md.

# Next patch after P208.82

Continue only from verified P208.82 results. If the integration tests expose a real defect, fix it in the same patch before proceeding. Otherwise audit remaining user-facing interface gaps against source and acceptance requirements, especially full MainWindow startup, provider-backed simultaneous sessions, permission and app-link approval paths, Persona/Avatar workflows, and accessible interaction. Do not assign a fixed remaining interface-patch count: P001–P200 are product-wide, and P200 is not an automatic completion certificate. Keep the Autonomous Self-Development Engine deferred until interface completion and explicit user acceptance.

# Current patch — P208.81

Branch: `qa/p208-81-recovery-review-qt-harness`, based on P208.80 / PR #316. Adds real PyQt6 offscreen interaction coverage for the production profile-removal review method: selection and availability, missing-store guidance, No-default cancellation, confirmed retry/fresh scan, stale fingerprint rejection, and empty state. Tests redirect config/avatar paths to temporary roots and control lifecycle mutation. Ubuntu/Windows Python 3.12 workflow includes inherited recovery/profile regressions. Exact-head commit `50327503e85eb4d707bbc61b1e5b477bb16cbd29` passed Ubuntu/Windows push run 51363885792 and PR run 51363896326; inherited P208.58–P208.69 workflow passed both platforms in run 51363896957. Five P208.81 Qt tests passed per OS. Windows correctly skipped the capability-dependent P208.77 recursive-cleanup test because descriptor-safe `shutil.rmtree` is unavailable; fail-closed retention coverage passed. Full application startup and owner-device acceptance remain separate. See handoff/P208.81-recovery-review-qt-harness.md.

# Next patch after P208.81

P208.82: exercise the full BATMAN application boot and Conversations/recovery-store initialization against isolated temporary config/data roots. Prefer real profile/session/archive/avatar stores and the real lifecycle service, with deterministic fixtures and no access to the developer's actual profile. Verify the review inventory reflects the initialized stores and that recovery remains fail-closed for unsupported cleanup runtimes, incomplete archive evidence, and changed journals. Keep the test independent of owner-device acceptance and do not merge the stacked PR chain automatically.

# Current patch — P208.79

Branch: `qa/p208-79-confirmed-recovery-retry`, stacked on P208.78 / PR #314. Added explicit confirmation, fresh inventory validation, journal fingerprint binding in the lifecycle service, and evidence-preserving failure reporting. Regression tests and Ubuntu/Windows CI added; exact-head results pending. See handoff/P208.79-confirmed-recovery-retry.md.

# Next patch after P208.79

P208.80: review the complete pending-removal experience end-to-end. Add runtime Qt interaction tests or a focused headless harness for selection, disabled/enabled retry state, No/cancel behavior, stale journal rejection, success refresh, and failure retention. Verify the actual application boot path and recovery-store initialization before making the action generally discoverable. Keep destructive recovery disabled on platforms without descriptor-safe recursive cleanup.

# Current patch — P208.78

Branch: `qa/p208-78-recovery-review-guidance`, stacked on P208.77 / PR #313. The pending-removal review now explains cleanup capability and gives advisory next steps while remaining strictly read-only. Seven classifier tests, UI source regressions, and Ubuntu/Windows CI added; exact-head results pending. See handoff/P208.78-recovery-review-guidance.md.

# Next patch after P208.78

P208.79: design and test an explicitly confirmed recovery-retry action. It must re-read the journal and current registry/quarantine state at click time, reject stale review rows, call only the guarded lifecycle recovery service, retain evidence on every failure, and refresh the read-only inventory after success. Do not add destructive controls until the lifecycle contract and GUI tests prove these conditions.

# Current patch — P208.76

Branch: `qa/p208-76-platform-safe-cleanup`, stacked on P208.75 / PR #311. Recursive profile cleanup now uses `shutil.rmtree` only when the runtime advertises descriptor-safe symlink-attack resistance; otherwise cleanup fails closed and preserves the journal/quarantine. Four focused tests and Ubuntu/Windows CI added. Exact-head CI pending. See handoff/P208.76-platform-safe-cleanup.md.

# Next patch after P208.76

P208.77: validate the full lifecycle recovery contract when cleanup is deferred on an unsupported platform. Ensure UI/status surfaces the retained quarantine and journal, retries are idempotent on a capable platform, and manual-review/export guidance is actionable. Add tests for repeated recovery attempts, missing quarantine, and cleanup errors without losing the journal.

# Current patch — P208.74

Branch: qa/p208-75-recovery-path-safety, stacked after P208.73 / PR #309 → P208.72 / PR #308 → P208.71 / PR #307. Added deterministic race injection for journal/avatar chain validation and a parent-directory swap between journal lstat and os.open; confirms no outside JSON decoding and no persistent journal/quarantine changes. Ubuntu/Windows CI added; exact-head results pending. See handoff/P208.74-path-race-tests.md.

# Next patch after P208.74

P208.75: audit destructive profile-removal recovery/cleanup helpers separately from the read-only inventory. Inspect path handling and existing failure injection first; add descriptor-relative/no-follow protection only where portable and tested, preserve rollback semantics, and do not alter cleanup behavior until platform-specific tests pass. P208.71–P208.74 dependency CI must be green first.

# Current patch — P208.73

Branch: qa/p208-72-archive-evidence-review, intended to stack on P208.72 / PR #308 (which stacks on P208.71 / PR #307). The read-only journal inventory now validates every existing ancestor of journal and avatar roots, rejects symlinks/non-directories, pins missing suffixes, and rechecks directory identities during inspection. Six regression tests and Ubuntu/Windows CI added; exact-head validation pending. See handoff/P208.73-path-chain-validation.md.

# Next patch after P208.73

P208.74: add deterministic race-injection tests around journal and quarantine path inspection. Verify that directory identity changes between each validation point fail closed, without reading an outside target or changing journal/archive/quarantine data. Keep review read-only. First complete exact-head P208.71–P208.73 CI.

# Current patch — P208.72

Branch: `qa/p208-72-archive-evidence-review`, stacked on P208.71 / PR #307. Cross-check journal conversation IDs against the profile-scoped archive store. The read-only UI reports schema/identity matches, missing, ambiguous, unreadable and not-initialized states; unavailable/incomplete evidence fails closed. Six focused tests and Ubuntu/Windows CI are committed; exact-head validation pending. See `handoff/P208.72-archive-evidence.md`.

# Next patch after P208.72

P208.73: harden the complete ancestor path chain for profile-removal journal and avatar roots, not only the final directory component. Reject symlinked parent components and identity changes; add safe-path regression tests on Ubuntu and Windows. Preserve read-only review and fail-closed behavior. First complete exact-head P208.72 CI and review the full stacked PR sequence.

# Next patch after P208.70

Continue with P208.71: add an explicit, read-only operator review surface for retained profile-removal journals. It must show profile ID, registry presence, validated journal state, quarantine path and archived-conversation evidence. No automatic recovery or cleanup; any future resolution action must be separately confirmed and transaction-scoped. First inspect P208.70 exact-head CI and the full unmerged PR stack.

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

# P208.48 active continuation — memory retention without silent deletion
- Branch: `qa/p208-48-memory-retention-no-silent-trim`, stacked on P208.47 / PR #283.
- Replaces automatic oldest-entry trimming at the 200,000-character guard with a non-destructive capacity refusal; malformed existing stores and categories are also protected from overwrite.
- Removes silent 380-character truncation of individual saved facts and removes the three-entry session-summary cap. Session summaries now use the same non-destructive capacity guard.
- The save-memory tool returns `not_saved` with a reason on capacity refusal. Failed shutdown summaries restore their captured session log for retry and surface the failure.
- Adds thirteen focused regression tests and an exact-branch workflow covering P208.48, P208.47, P208.46 and P179 memory regressions.
- Exact-head CI is pending. No local test, Windows owner-device or full GUI acceptance is claimed.
- Scope remains limited: memory export, configurable memory quota and full manual storage review/delete are not implemented by this patch.
- Next: P208.49 verified assistant-memory export; then P208.50 explicit memory review/delete and quota admission after auditing every memory writer.

# P208.47 active continuation — assistant long-term memory inventory
- Branch: `qa/p208-47-profile-memory-inventory`, stacked on P208.46 / PR #282.
- Registers only `memory/profiles` and the legacy `memory/long_term.json` file. The full memory parent is deliberately excluded because task workspace and task-history SQLite are separately registered roots.
- Inventory avoids migration-capable memory path helpers, does not create missing roots, and does not mutate stored memory.
- Adds six focused tests and the inherited P208.47 workflow covering P208.47 plus P208.46/P208.34/P208.33/P208.30 regressions.
- Source audit found `_trim_to_limit()` still removed oldest entries when the 200,000-character guard was exceeded; P208.48 addresses this separate retention gap.
- Next: verified memory export, explicit review/delete, and quota admission after writer coverage is complete.

# P208.46 active continuation — profile, Persona and avatar storage inventory
- Branch: `qa/p208-46-profile-persona-avatar-inventory`, stacked on P208.45 / PR #281.
- Registers the verified application `config` directory once as a usage-only root. Source-verified contents include assistant profile registry, saved Persona library, per-assistant avatar appearance settings, VRM models and accessory catalogs.
- Adds a measured/not-created/unavailable summary to Manage Storage; one parent root prevents nested avatar/model files from being counted twice.
- Adds five focused tests and a dedicated workflow covering P208.46 plus P208.34/P208.33/P208.30 regressions.
- No quota is assigned to this root and no writers are quota-gated yet. Storage totals remain partial until all other persistent categories and writers are audited.
- Next: audit remaining persistent roots (memory, voice data, task artifacts, backups and any independent model/cache stores), then design per-writer quota admission with explicit fail-closed behavior.

# P208.45 active continuation — complete streamed result-share audit export
- Branch: `qa/p208-45-streamed-share-audit-export`, stacked on P208.44 / PR #280.
- Result-share audit now supports complete JSON/CSV export using bounded SQLite batches. CSV formula-like values are sanitized; output is atomically published only after success, preserving an existing destination on failure.
- Desktop task panel has an explicit EXPORT SHARE AUDIT action with accessible metadata and exported-record count. Seven focused tests added, including a guard against overwriting the live SQLite database; exact-head CI passed.
- Next: finish a unified inventory of assistant profiles, Personas, avatars, task workdirs, reports and backup roots, then implement quota admission that refuses writes without deleting or overwriting. Permanent purge stays separately confirmed.

# P208.44 active continuation — complete streamed task-history export
- Branch: `qa/p208-44-streamed-task-history-export`, stacked on P208.43 / PR #279.
- Task-history metadata export now streams all matching records in bounded batches from one SQLite read snapshot. JSON/CSV output is staged and atomically published only after success; failed exports preserve an existing destination.
- CSV formula-like values are sanitized. Desktop export reports the exact record count. Five focused tests added; exact-head CI pending.
- Next: stream result-share audit export, then separately confirmed permanent purge and quota admission that rejects writes without deleting or overwriting existing user data.

# P208.43 active continuation — paginated result-share audit
- Branch: `qa/p208-43-result-share-pagination`, stacked on P208.42 / PR #278.
- Result-share audit now has bounded 100-row pages, stable ordering, total count and NEWER SHARES / OLDER SHARES navigation. Revoke remains scoped to selected pending shares and still requires confirmation.
- Five focused tests added; existing P208.41 workflow extended to run P208.43 and P208.39–P208.42 plus P034/P170/P190/P191 regressions. Exact-head CI pending.
- Next: complete, safely streamed metadata export; separately confirmed permanent purge; quota admission that rejects writes without deleting/overwriting; then broaden storage-root enforcement.

# P208.42 active continuation — fail-closed Deleted Items review
- Branch: `qa/p208-42-deleted-items-fail-closed-ui`, stacked on P208.41 / PR #277.
- Unsafe, unreadable or malformed Deleted Items inventory is shown as UNAVAILABLE — REVIEW REQUIRED instead of crashing the storage dialog or appearing empty. Restore is disabled until a successful scan.
- Four focused UI safety tests and a workflow covering P208.39–P208.42 were added. Exact-head CI and owner-device GUI acceptance pending.
- Next: paginate result-share audit and complete metadata export; add a separately confirmed permanent purge; then implement quota admission that rejects writes without deleting or overwriting.

# P208.41 active continuation — paginated task history
- Branch: `qa/p208-41-task-history-pagination`, stacked on P208.40 / PR #276.
- Task-history metadata now has bounded 100-row offset pages, consistent search/status filtering, total counts and desktop NEWER/OLDER navigation. Older persisted records are visible even after the transient in-memory ticket cache rolls over.
- Focused tests and Ubuntu workflow added; exact-head CI and owner-device GUI acceptance pending.
- Known remaining gaps: result-share audit is still newest-100 only; metadata export remains bounded to its existing 500-row limit; Deleted Items error handling needs a visible fail-closed state; permanent purge and task quota admission are not implemented.
- Next: paginate result-share audit and make metadata export complete and streamed/bounded; harden Deleted Items unavailable-state handling; then implement a separately confirmed permanent purge and quota admission that refuses new writes without deleting or overwriting existing data.

# P208.40 active continuation — disable silent task retention
- Branch: qa/p208-40-disable-silent-task-retention, stacked on P208.39 / PR #275.
- TaskStore no longer deletes old finished task files or truncates event arrays automatically; TaskHistoryStore no longer prunes task/share metadata on writes.
- Also disables AgentTaskBoard cleanup_stale from the periodic panel refresh; persistent metadata is no longer deleted as a side effect of opening the panel.
- Bulk age-based metadata retention now requires explicit confirmation. Explicit selected-record delete and clear controls remain available.
- Exact-head CI pending. Next: add full Deleted Items review/purge controls and complete storage-writer ownership/quota admission without automatic cleanup.

# P208.39 active continuation — explicit reversible task deletion
- Branch: qa/p208-39-explicit-task-delete-v3, stacked on P208.38 / PR #272.
- Adds confirmed per-task move to Deleted Items quarantine and restore; no permanent erase or overwrite.
- Protects active/live workers, incomplete or unsafe bundles, symlink paths and reports shared with another task.
- Exact-head CI pending. Next: implement review/restore/purge policy for Deleted Items and remove silent count-based retention only after the replacement lifecycle is complete.

# P208.38 active continuation — selectable task storage review and export UI
- Branch: `qa/p208-38-task-review-export-ui`, stacked on P208.37 / PR #271.
- Adds a dedicated Background Task Storage dialog from Manage Storage, with per-task metadata, safe eligibility checks and verified export to a chosen folder.
- Active tasks and bundles with unresolved inventory issues are protected from export selection.
- Exact-head CI pending. Next: implement explicit per-task delete with quarantine/rollback safeguards, then remove silent count-based retention only after replacement controls are ready.

# P208.37 active continuation — verified task-bundle export
- Branch: `qa/p208-37-verified-task-bundle-export`, stacked on P208.36 / PR #270.
- Adds verified export of terminal task bundles (task JSON, checkpoints, workdir and contained report) to an existing destination folder.
- Active tasks and bundles with inventory issues are refused; destination collisions are refused; manifest records per-file SHA-256 and sizes.
- Exact-head CI pending. Next: add selectable Task Storage Review UI with explicit export and per-task delete confirmation. No silent retention change until review/export is complete.

# P208.36 active continuation — read-only task bundle inventory
- Branch: `qa/p208-36-task-bundle-inventory`, stacked on P208.35 / PR #269.
- Adds a service grouping task JSON, checkpoints, workdir files and contained report into one bundle; active tasks are marked and symlinks/external paths are not followed.
- Focused Ubuntu CI pending exact-head result.
- Next: connect bundle inventory to a selectable Task Storage Review UI, then implement verified export and explicit per-task deletion. Remove silent retention only after the replacement review/export controls are ready.

# P208.35 active continuation — task persistence retention and review audit
- Branch: `qa/p208-35-task-retention-gap-audit`, stacked on P208.34 / PR #268.
- Audits count-based TaskStore pruning, event truncation, TaskHistoryStore max-record pruning and the metadata-only AgentTaskPanel export.
- Confirms task payloads/checkpoints/workdirs/reports are not yet individually selectable from Manage Storage.
- Next: implement a unified task-bundle review/export/delete flow, then remove silent pruning/truncation and add per-writer quota admission. Do not claim the no-auto-delete requirement is met yet.

# P208.34 active continuation — task storage visibility in Manage Storage
- Branch: `qa/p208-34-task-storage-review-integration`, stacked on P208.33 / PR #267.
- Storage Review now includes separate usage-only rows for desktop task workspace, reports and task-history SQLite metadata.
- Missing and unavailable roots remain distinguishable; no task quota or automatic cleanup is introduced.
- Exact-head CI pending. Next: add explicit task-artifact review/export controls and reconcile current retention pruning with the user's no-auto-delete requirement before writer enforcement.

# P208.33 active continuation — verified desktop task-storage root registry
- Branch: `qa/p208-33-task-storage-root-registry`, stacked on P208.32 / PR #266.
- Adds a read-only adapter for three verified desktop roots: task workspace, generated reports and task-history SQLite file.
- All are usage-only; no quota enforcement or retention behavior changes. The broad `memory` parent is deliberately excluded to prevent overlap.
- Focused Ubuntu CI covers root registration and P208.30 inventory regressions; exact-head result pending.
- Next: wire these roots into Storage Review refresh, then trace cloud/server task roots and design user-visible task-history review/export before changing automatic pruning.

## P208.29 expanded findings
- Additional writers identified: task-history SQLite, task JSON/turn files and workdirs, VRM/avatar appearance/accessory stores, saved Persona JSON, and profile long-term memory JSON.
- These inspected stores do not accept quota managers. TaskStore and several avatar/catalog roots are caller-selected; trace construction sites before deciding which quota owns them.
- See `handoff/P208.29-storage-writer-audit.md` for source paths and safe sequencing.

# P208.29 active continuation — persistent storage writer and quota coverage audit
- Branch: `qa/p208-29-storage-writer-audit`, stacked on P208.28 / PR #261 at `821e4354c8bed7160695569486b83f797e6747a9`.
- Record source-verified quota boundaries and uncovered metadata/avatar categories in `handoff/P208.29-storage-writer-audit.md`.
- This is an audit-only patch; no runtime behavior or tests changed. Do not claim universal quota enforcement.
- Next: P208.30 read-only unified storage inventory; first enumerate all persistent writer construction sites before central enforcement changes.

# P208.28 active continuation — P208.28 continuation documentation reconciliation
- Branch: `qa/p208-28-continuation-doc-reconciliation`, stacked on P208.27 / PR #260.
- Reconcile README.md, PATCHES.md, PROJECT_STATUS.md, HANDOFF.md and NEXT_PATCH.md around the verified main baseline and active development head.
- Add a focused regression test and Ubuntu workflow so future documentation edits cannot silently reintroduce contradictory top-level status.
- No runtime feature changes. Exact-head CI pending; no success claimed.

# P208.27 — CI documentation-trigger isolation
- Branch: `qa/p208-27-ci-doc-trigger-scope`; PR #260 (Draft), exact head `7bbd976ace114b069df7f8b5a09bb33e743341c6`, stacked on P208.26 / PR #259.
- Removes global shared-document triggers from 24 P133–P156/P106 workflows while preserving their runtime/test/workflow-specific triggers.
- Adds a focused audit workflow. Exact-head snapshot: 24 runs queued; no successful validation claimed.

## Integration baseline and continuation rules
- Main HEAD: `910535052c75b7af72d23701547011d40955d0d4`; latest verified integrated feature P172 / PR #184 at `dc82c57c98f9f36f3f830419c8ced603ed197e20` (54/54 exact-head workflows passed).
- Continue the existing ordered branch/PR stack; do not merge around prerequisites or force-push.
- After P208.28, the next product audit candidate is P208.29: inspect every persistent writer against the configured Library quota and identify any uncovered data category before implementing quota changes.
- Keep owner-device acceptance separate from CI. Do not start Autonomous Self-Development Engine before interface completion and explicit user acceptance.

# P208.27 active continuation
- Branch: `qa/p208-27-ci-doc-trigger-scope`, stacked on P208.26 / PR #259.
- Remove global PATCHES.md/NEXT_PATCH.md triggers from the 24 P133–P156 audio/shutdown workflows that caused unrelated CI fan-out.
- Keep each workflow triggered by its own runtime/test/workflow files; add a focused audit workflow.
- Existing queued runs remain queued; verify new PR event fan-out and exact-head CI.

# P208.26 active continuation
- Branch: `qa/p208-26-nested-recovery-directory-identity`, stacked on P208.25 / PR #258.
- Snapshot and revalidate every nested directory identity across source and copied recovery trees.
- Detect nested directory addition/removal/replacement while file inventory remains unchanged; fail closed and preserve both trees plus journal.
- Exact-head CI and manual Windows/external-drive acceptance pending; no test success claimed.

# P208.25 active continuation
- Branch: `qa/p208-25-recovery-root-directory-identity`, stacked on P208.24 / PR #257.
- Capture and revalidate source/destination root directory identities around recovery scans and hashing.
- Reject root rename/replacement during verification; preserve the journal and both directory trees.
- Exact-head CI and manual Windows/external-drive acceptance pending; no test success claimed.

# P208.24 active continuation
- Branch: `qa/p208-24-no-follow-recovery-source-hashing`, stacked on P208.23 / PR #256.
- Hash recovery source files through a no-follow descriptor where available and verify file identity/type/size/mtime before and after reading.
- Reject symlink swaps and file replacement during hashing; preserve source, destination and journal on failure.
- Exact-head Ubuntu/Windows CI pending. No local test run or manual acceptance is claimed.

# BATMAN 1.0 — verified continuation (22 December 2026)

## Active storage sequence
- P208.18 / PR #251 is the current storage-manifest reconciliation dependency, head `f2d77a6bb669c0f4416187360653c21a95251cd3`; exact-head workflows were queued at the audit snapshot.
- P208.19 is active on `qa/p208-19-managed-storage-item-move`, stacked on PR #251.
- P208.19 exposes the existing verified single-file move engine in Manage Storage for explicitly selected archive/backup files only; destination must be on a different filesystem and outside active roots. Active conversation roots remain on the transactional migration path.
- The competing P208.17 branches PR #249 and PR #250 are divergent alternatives; resolve that dependency before merging this stack. Do not merge both as independent P208.17 patches.
- No local test run is claimed. Exact-head Ubuntu/Windows CI and manual external-drive acceptance are pending.

## Next
1. Resolve the P208.17 branch divergence and validate the P208.18 dependency chain in order.
2. Complete exact-head P208.19 Ubuntu/Windows CI and storage regression suites.
3. Continue completed-migration manifest retention/reconciliation; do not delete retained source folders automatically.
4. Keep manual Windows/external-drive acceptance distinct from automated CI.

---

## P208.5 next verification
- Verify exact-head Ubuntu/Windows CI for quota, external and legacy recovery backups, manual cleanup, archive workflows and migration.
- Complete assistant-profile removal archival when that UX/service exists.
- Finish the audit of other persistent writers and owner-device Windows acceptance before claiming full Library quota coverage.

## P208.5 next verification
- Run and inspect exact-head Ubuntu/Windows workflows for external backup roots, legacy migration, conflict handling and symlink rejection.
- Complete assistant-profile removal archival when that UX/service exists.
- Finish the audit of other persistent writers and owner-device Windows acceptance before claiming full Library quota coverage.

## P208.5 verification and remaining work
- Verify the 142-method-per-pass legacy backup migration and external recovery suite on exact-head Ubuntu/Windows CI.
- Complete assistant-profile removal archival when a profile-removal UX/service is introduced.
- Continue auditing additional persistent writers before claiming every BATMAN Library category is covered by the quota.
- Perform owner-device Windows acceptance for storage setup, quota exhaustion, backup recovery, manual cleanup, archive restore and migration.

## P208.5 remaining work
- Verify the external recovery-backup implementation on exact-head Ubuntu and Windows CI and inspect all logs.
- Complete assistant-profile removal archival once the profile-removal UX/service exists; preserve built-in assistants and separate assistant memory.
- Continue auditing persistent writers beyond the conversation/session/archive stores before claiming a whole-application Library quota.
- Complete owner-device Windows acceptance for first-run folder selection, separate quotas, backup recovery, manual cleanup, archive restore and migration.

- First-run storage path inspection now rejects symlinked parent components as well as a symlinked target directory; regression coverage added.
## P208.5 next verification steps
- Wait for exact-head P208.4 and P208.5 Ubuntu/Windows runs after the P206 AST test correction; inspect any remaining failures from job logs.
- Keep P208.5 stacked on P208.4 and merge only in dependency order after exact-head checks pass.
- Complete assistant-profile removal archival and enforce quota on any additional persistent writers discovered during whole-app audit.
- Perform owner-device Windows acceptance for storage selection, quota warnings, manual cleanup, archive restore and migration.

## P208.5 manual cleanup update
- Added Manage Storage with size-ranked active conversations, checkboxes, pinned markers, and per-root usage summary.
- User explicitly selects which conversations to remove. Archive-first cleanup skips items whose archive copy fails; no-backup deletion is a separate explicitly confirmed action.
- Clear History now offers archive-before-clear and explicit no-backup fallback.
- Remaining: assistant-profile removal archive handling and quota enforcement for other file writers.

## P208.5 archive and migration update
- Archive-before-delete is integrated for one conversation with explicit no-backup fallback only after an archive failure.
- Archive browser supports profile-scoped search, restore preserving the original session ID/timestamps, Markdown export and confirmed permanent deletion.
- Verified migration is wired to Settings for one location at a time; it checks free space and destination quota, copies to staging, verifies SHA-256, switches settings only after success, and retains the source.
- Remaining: archive-before-clear-history and assistant deletion, item-level storage review with size-aware selection, and broader quota enforcement for all writers.

## P208.5 first-run UI wiring
- First-run Conversations setup now presents a Library Storage dialog for conversation, deleted-archive and recovery-backup folders, each with a configurable quota.
- The dialog shows measured usage and physical free space for each selected volume; warning threshold is configurable.
- Conversation hub displays current conversation-library usage and remaining quota. New conversations pause when the quota is full or usage cannot be measured safely.
- Existing roots are read-only in Settings until verified migration is implemented. This prevents silently abandoning existing conversation data.
- Archive-before-delete and archive-before-clear are implemented, as are archive search/restore/export and confirmed permanent archive deletion. Remaining: manual item-by-item Library cleanup UI, assistant-profile removal archival, and all-writer quota enforcement.

## P208.5 latest scope
- Added quota accounting and per-category inventory, including symlink-safe scanning and explicit protected-item flags.
- Added persistent conversation/archive/backup paths and independent quota settings with strict schema validation and atomic saves.
- Integrated optional net-growth quota reservations into local session snapshot writes; rejected writes roll back in-memory state.
- Added tests for quota rollback, path separation, settings corruption/symlink protection, category usage and symlink inventory.
- Settings UI, archive-before-delete/restore, all-writer enforcement, safe migration and manual cleanup selection remain outstanding.

# P208.5 continuation — persistent storage preferences (22 December 2026)

- Added atomic, versioned `LibraryStorageSettingsStore` for user-selected live conversation, archive, and backup roots with independent quotas.
- Paths must be absolute and non-overlapping; archive and backup remain optional until explicitly selected.
- Settings corruption/unknown schema fails closed.
- Next: finish exact-head CI, integrate Settings UI/folder picker, wire settings into application startup, and implement safe migration/verification before switching active storage roots.

# BATMAN 1.0 — current continuation (22 December 2026)

## P208.5 — storage quota foundation
- Branch: `qa/p208-5-library-storage-quota`, stacked on P208.4 / PR #236.
- Implemented quota accounting, usage snapshots, low-space warning state, safe file inventory, protected-item markers, and write reservations.
- No automatic deletion exists. The manager intentionally exposes inventory only; deletion/move/export require a separate explicit UI flow and confirmation.
- Dedicated cross-platform CI has been added; exact-head result is pending.
- Still required: persistent settings, UI integration, enforcement in every storage writer, archive/library separation, capacity preflight for archive/migration, and manual review/cleanup UI.

# BATMAN 1.0 — verified continuation (P208.4)

## Current sequence
- Mainline integrated baseline: P173.
- P174–P199: interface/accessibility stack.
- P200–P207: independent interactive sessions and conversation lifecycle.
- P208 / PR #228: explicit local JSON store.
- P208.1 / PR #230: strict snapshot validation.
- P208.2 / PR #233: automatic registry persistence and restart restoration.
- P208.3 / PR #234: last-known-good snapshot backup, corruption recovery, and desktop warning.
- P208.4 / PR #236: deletion tombstones, privacy-safe clear markers, and active-turn deletion guard; branch `qa/p208-4-transactional-profile-delete-v2`, stacked on P208.3.

## P208.4 behavior
- Profile deletion writes a durable tombstone before removing primary and backup snapshots; restart never restores stale copies behind a tombstone.
- Transcript clearing uses a durable clearing marker until both the empty backup and primary are committed; the next explicit save repairs an interrupted clear.
- Unreadable or dangling privacy-marker entries fail closed.
- The conversation hub blocks deletion while that session has an active provider request.
- These markers prevent application-level resurrection; they are not encryption or guaranteed physical disk erasure.

## P208.3 behavior
- A validated existing snapshot is atomically copied to a per-assistant backup before replacing the primary.
- A valid primary always wins. If primary is missing/corrupt, the store attempts the validated backup and records which assistant profiles were recovered.
- BATMAN warns the user that the most recent changes may be missing.
- A later successful save repairs the primary without replacing the good backup with corrupt bytes.
- If both copies are unreadable, startup fails closed and preserves files for manual recovery.
- Local plaintext storage only; no cloud sync or encryption claim.

## Next
1. Verify exact-head Ubuntu/Windows CI for P208.2 and P208.3.
2. Run manual Windows close/relaunch/continue and corrupt-primary recovery acceptance.
3. Add user-controlled export/import and retention controls only after recovery behavior is accepted.
4. Preserve merge order P174–P199 → P200–P207 → P208 → P208.1 → P208.2 → P208.3.
5. Keep Self-Development Engine deferred until interface completion and user acceptance.

---
# BATMAN 1.0 — verified continuation (P208.2)

## Current sequence
- Mainline integrated baseline: P173.
- P174–P199: interface/accessibility stack.
- P200–P207: independent interactive sessions and conversation lifecycle.
- P208 / PR #228: explicit local JSON store.
- P208.1 / PR #230: strict snapshot validation.
- P208.2: automatic registry persistence and restart restoration; branch `qa/p208-2-automatic-session-persistence`, stacked on P208.1. Exact-head CI pending.

## P208.2 behavior
- Conversation hub initialization restores saved sessions for all currently known assistant profiles.
- Every registry mutation writes the owning profile's complete snapshot.
- Failed writes roll back the in-memory mutation.
- No task history, profile memory or cloud synchronization is involved.
- Storage is local plaintext; manual Windows restart acceptance remains mandatory.

## Next
1. Verify exact-head P208.2 Ubuntu/Windows CI and repair failures.
2. Run owner-device restart acceptance: create a conversation, complete several turns, close BATMAN, relaunch, reopen Conversations, and continue the same session.
3. Only after P208.2 passes, proceed to explicit storage settings, retention controls and restore/backup UX.
4. Preserve merge order P174–P199 → P200–P207 → P208 → P208.1 → P208.2.
5. Keep Self-Development Engine deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — verified continuation (22 December 2026)

## Current state
- Mainline latest merged patch: P173 / PR #188, merge `3897e717cb3512d610367d952af8e246619622f3`.
- P174–P199 remain an ordered interface/accessibility stack. P200–P207 add interactive conversation sessions and lifecycle controls.
- P208 / PR #228 is open on `qa/p208-explicit-local-session-store`, head `8278656832d644ba4d6c6c3430e6a787c16a0456`, based on P207 / PR #227.
- P208 exact-head Ubuntu/Windows workflow was queued at the last inspection; no green claim is made.
- P208.1 is active on `qa/p208-1-session-store-validation`, stacked on P208. It adds malformed-snapshot validation and regression tests. Exact-head checks are pending.
- The store remains opt-in and plaintext; no startup restore or automatic persistence is enabled.

## Next steps
1. Complete exact-head CI for P208 and its dependency chain; fix failures without weakening assertions.
2. Complete P208.1 exact-head Ubuntu/Windows checks, including three-repeat session/conversation regressions.
3. Preserve merge order: P174–P199 prerequisites, P200–P207, P208, then P208.1. Retarget each child only after its parent merges.
4. After P208.1 acceptance, implement explicit persistence settings, retention controls, restore confirmation and registry integration as separately reviewed work.
5. Continue the full product roadmap. Do not start Autonomous Self-Development Engine before interface completion and explicit user acceptance.
6. Keep owner-device GUI, screen-reader, audio, Android and browser/WebGL/VRM acceptance separate from automated CI.

---

# BATMAN 1.0 — continuation pointer (22 December 2026)

## Current state
- Mainline remains P173; P174–P199 and P200–P207 remain ordered, unmerged dependency stacks.
- P202–P207 exact-head CI was still queued at the last check; no green claim or merge.
- P208 adds an explicit local session-store adapter on top of P207. It is not wired into startup; session persistence is not yet enabled in the running app.

## Next steps
1. Verify exact-head Windows/Ubuntu CI for P202–P208 and repair failures before merging in dependency order.
2. Review P208 storage validation and privacy limits; plaintext snapshots are not encrypted.
3. Implement explicit persistence settings, retention controls, restore confirmation and registry integration only after the adapter is accepted.
4. Keep owner-device Windows GUI acceptance separate from automated CI.
5. Continue the full product roadmap, not UI-only work. Keep the autonomous self-development engine deferred until the user-facing interface is complete and user-accepted.

# BATMAN 1.0 — next verified continuation (22 December 2026)

## Current state
- Mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220 through P207 are an ordered dependency stack.
- P202 integrates independent conversation windows; P203 adds search and rename; P204 adds pinning; P205 adds local export; P206 adds capacity feedback; P207 adds confirmed history clearing.
- P200 and P201 exact-head Ubuntu/Windows workflows passed; P202–P207 workflows remain queued.

## Next work
1. Verify exact-head CI for P190–P207 and repair failures before merging in dependency order.
2. Continue session lifecycle with explicit close/delete behavior, retention policy and recovery.
3. Run desktop acceptance for simultaneous sessions, provider failures, search/rename/pin, UTF-8 export, capacity and clear-history flows.
4. Audit remaining product-wide capabilities; the 200-patch roadmap covers the whole product, not just the UI.
5. Keep audio, Android pairing, browser/WebGL/VRM and device acceptance separate from automated CI.

## Gate
The Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and user-accepted.

---

# BATMAN 1.0 — next verified continuation (22 December 2026)

## Current state
- Mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220 through P206 are an ordered dependency stack.
- P202 integrates independent conversation windows; P203 adds search and rename; P204 adds pinning; P205 adds local export; P206 adds capacity feedback.
- Exact-head CI for P200–P206 is pending verification.

## Next work
1. Verify exact-head CI for P190–P206 and repair failures before merging in dependency order.
2. Continue session lifecycle controls with safe clear-history and retention behavior.
3. Run desktop acceptance for simultaneous sessions, provider failures, search/rename/pin, UTF-8 export and capacity handling.
4. Audit remaining product-wide capabilities; the 200-patch roadmap covers the whole product, not just the UI.
5. Keep audio, Android pairing, browser/WebGL/VRM and device acceptance separate from automated CI.

## Gate
The Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and user-accepted.

---

# BATMAN 1.0 — next verified continuation (22 December 2026)

## Current state
- Mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220 through P205 are an ordered dependency stack.
- P202 integrates independent conversation windows; P203 adds search and rename; P204 adds pinning; P205 adds explicit local export.
- Exact-head CI for P200–P205 is pending verification.

## Next work
1. Verify exact-head CI for P190–P205 and repair failures before merging in dependency order.
2. Continue conversation lifecycle controls: safe deletion, clear-history confirmation, and bounded session retention.
3. Run desktop acceptance for simultaneous sessions, provider failures, search/rename/pin and UTF-8 export.
4. Audit remaining product-wide capabilities; the 200-patch roadmap covers the whole product, not just the UI.
5. Keep audio, Android pairing, browser/WebGL/VRM and device acceptance separate from automated CI.

## Gate
The Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and user-accepted.

---

# BATMAN 1.0 — next verified continuation (22 December 2026)

## Current state
- Mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220 through P204 are an ordered dependency stack.
- P202 integrates independent conversation windows; P203 adds search and rename; P204 adds pinning and pinned-first ordering.
- Exact-head CI for P200–P204 is pending verification.

## Next work
1. Verify exact-head CI for P190–P204 and repair failures before merging in dependency order.
2. Continue conversation lifecycle features with explicit retention/export controls and profile isolation.
3. Run real desktop acceptance for simultaneous sessions, provider failure recovery, rename/search/pin and cross-profile boundaries.
4. Audit remaining product-wide capabilities; the 200-patch roadmap covers the whole product, not just the UI.
5. Keep audio, Android pairing, browser/WebGL/VRM and device acceptance separate from automated CI.

## Gate
The Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and user-accepted.

---

# BATMAN 1.0 — next verified continuation (22 December 2026)

## Current state
- Mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220, P201 / PR #221, P202 / PR #222 and P203 are stacked in order.
- P202 integrates independent conversation windows; P203 adds profile-scoped search and rename, plus provider-lazy history browsing.
- Exact-head CI for P200–P203 is not yet confirmed green.

## Next work
1. Verify exact-head CI for P190–P203 and repair failures before merging in dependency order.
2. Continue the conversation lifecycle: sorting, pinning, export policy and recovery UX without breaking profile isolation.
3. Run real desktop acceptance for multiple simultaneous sessions, same-profile parallel conversations and cross-profile isolation.
4. Audit remaining product-wide capabilities; the 200-patch roadmap covers the whole product, not just the UI.
5. Keep audio, Android pairing, browser/WebGL/VRM and device acceptance separate from automated CI.

## Gate
The Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and user-accepted.

---

# BATMAN 1.0 — next verified continuation (22 December 2026)

## Current state
- Mainline remains P173 / PR #188.
- P174–P199 remain an ordered unmerged stack. P200 / PR #220, P201 / PR #221 and P202 are stacked in order.
- P202 adds a session hub and separate modeless conversation windows. Provider calls are worker-threaded and session/profile scoped.
- Exact-head CI for P200–P202 is pending; no green claim is made.

## Next work
1. Verify exact-head CI for P190–P202 and repair failures before merging in dependency order.
2. Run real desktop acceptance for multiple simultaneous sessions, including same-profile parallel conversations and cross-profile isolation.
3. Validate session deletion/end behavior, provider failures, screen-reader labels and compact layout.
4. Audit remaining product-wide capabilities; do not limit the 200-patch roadmap to UI.
5. Keep audio, Android pairing, browser/WebGL/VRM and device acceptance separate from automated CI.

## Gate
The Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and user-accepted.

---

# BATMAN 1.0 — next verified continuation (22 December 2026)

## Current state
- Mainline remains P173 / PR #188.
- P174–P199 are an ordered unmerged PR stack. P200 is PR #220; P201 is stacked on P200.
- P200 session registry and P201 session-scoped provider routing are backend foundations. Multiple independent interactive desktop windows are not yet wired.
- Exact-head CI for P190–P201 is pending; no green claim is made.

## Next work
1. Verify exact-head CI for P190–P201 and repair regressions before merging in dependency order.
2. Connect AssistantConversationService to the Qt UI through a worker-thread boundary.
3. Add session creation, switching, transcript display, send/receive, close and delete controls without sharing histories.
4. Test multiple simultaneous sessions for one assistant and multiple assistants.
5. Continue whole-product development and keep device acceptance distinct from automated CI.

## Gate
The Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and user-accepted. Do not start it early.

---

# BATMAN 1.0 — next verified continuation (22 December 2026)

## Current continuation — 22 December 2026
- Mainline: P173 / PR #188. P174–P199 remain an ordered unmerged stack; P200 is PR #220 stacked on P199 v3.
- P200 implements the session registry foundation only. Interactive chat UI/provider integration and simultaneous desktop acceptance remain future work.
- Exact-head CI for P190–P200 is pending. Preserve dependency order and do not merge children before parents.
- The Autonomous Self-Development Engine remains deferred until the interface is complete and user-accepted.


## Current state
- Mainline latest merged patch: P173 / PR #188.
- Active dependency chain: P174–P199, ending at PR #219. See `PATCHES.md` for branch names and superseded PRs.
- Current working head: P199, `qa/p199-first-run-setup-feedback-v3`; PR #219.
- Current P190–P199 changes remain unmerged. Keep each child stacked on its immediate predecessor.

## Next work
1. Complete exact-head CI on the corrected P190–P199 branches and resolve any remaining failures before merging the chain.
2. Continue the whole-product audit; P001–P200 are for the entire product, not only UI/accessibility.
3. Reassess the missing simultaneous independent interactive desktop sessions. Delegated tasks and per-profile memory are not equivalent to multiple live chat sessions.
4. Keep physical Windows GUI, screen-reader, audio, Android and browser/WebGL/VRM acceptance separate from automated CI.

## Gate
P200 is not an automatic completion certificate. Do not start the Autonomous Self-Development Engine until the user-facing interface is complete and user-accepted. Do not infer acceptance from source changes or CI.

> Historical status snapshots follow.

# BATMAN 1.0 — verified continuation (22 December 2026)

## Integrated mainline
- P170–P173 merged on main; P173 / PR #188 merge 3897e717cb3512d610367d952af8e246619622f3; 34/34 exact-head workflows passed.

## Active ordered interface sequence
- P174–P181 / PRs #189–#196: audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182–P186 / PRs #197–#201: remote pairing, lock screen, HUD status, painted HUD metrics, file drop and camera preview.
- P187 / PR #202: keyboard accessibility for IconButton, routine/task rows and app tiles; branch qa/p187-keyboard-action-task-rows.
- P188: first-run setup accessibility; branch qa/p188-first-boot-accessibility, stacked on P187. See handoff/P188.md.
- Preserve dependency order; merge/retarget only after each parent merges and exact-head checks pass.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Finish the interface audit, then continue the whole-product roadmap through P200. P200 is not an automatic completion certificate.
- Continue source and automated tests without waiting for owner-device sessions. Physical Windows GUI, microphone/speaker, Android pairing and browser/WebGL/VRM acceptance remain deferred.
- Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

> Historical status snapshots follow.

# BATMAN 1.0 — verified continuation (22 December 2026)

## Integrated mainline
- P170–P173 merged on main. P173 / PR #188 merge `3897e717cb3512d610367d952af8e246619622f3`; 34/34 exact-head workflows passed.

## Active ordered interface sequence
- P174–P181 / PRs #189–#196: audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: assistant HUD status accessibility.
- P185 / PR #200: custom-painted HUD metrics and status accessibility.
- P186 / PR #201: file/folder drop and camera preview accessibility with keyboard activation.
- P187: keyboard accessibility for IconButton, routine/task rows and application tiles on `qa/p187-keyboard-action-task-rows`. See `handoff/P187.md`.
- Preserve dependency order and retarget each child only after its prerequisite merges; rerun exact-head validation.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Complete the interface audit, then continue the whole-product roadmap through P200. P200 is not an automatic completion certificate.
- Continue code and automated tests without waiting for owner-device sessions. Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate deferred gates.
- Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

> Historical status snapshots below are retained for traceability.



## Integrated mainline
- P170–P173 merged on main. P173 / PR #188 merge `3897e717cb3512d610367d952af8e246619622f3`; 34/34 exact-head workflows passed.

## Active ordered interface sequence
- P174–P181 / PRs #189–#196: audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: assistant HUD status accessibility.
- P185 / PR #200: custom-painted HUD metrics and status accessibility.
- P186: file/folder drop and camera preview accessibility, including keyboard activation, on `qa/p186-file-drop-camera-accessibility`. See `handoff/P186.md`.
- Preserve dependency order and retarget each child only after its prerequisite merges; rerun exact-head validation.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Complete the interface audit, then continue the whole-product roadmap through P200. P200 is not an automatic completion certificate.
- Continue code and automated tests without waiting for owner-device sessions. Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate deferred gates.
- Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

> Historical status snapshots below are retained for traceability.



## Integrated mainline
- P170–P173 merged on main. P173 / PR #188 merge `3897e717cb3512d610367d952af8e246619622f3`; 34/34 exact-head workflows passed.

## Active ordered interface sequence
- P174–P181 / PRs #189–#196: audio devices, Persona/profile dialogs, Customize, Plugin Manager, permissions, memory, clipboard and Plugin Settings.
- P182 / PR #197: remote phone pairing accessibility; malformed test assertion corrected; CI queued.
- P183 / PR #198: lock-screen accessibility.
- P184 / PR #199: assistant HUD status accessibility.
- P185: painted HUD widgets accessibility on `qa/p185-painted-widget-accessibility`; MetricBar, RingGauge, DataRow, StateChip, StatusStrip, LogWidget and Sparkline. See `handoff/P185.md`.
- Preserve dependency order and retarget each child only after its prerequisite merges; rerun exact-head validation.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Complete the interface audit, then continue the whole-product roadmap through P200. P200 is not an automatic completion certificate.
- Continue code and automated tests without waiting for owner-device sessions. Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate deferred gates.
- Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

> Historical status snapshots below are retained for traceability.



## Integrated mainline
- P170–P173 merged on main. P173 / PR #188 merge `3897e717cb3512d610367d952af8e246619622f3`; 34/34 exact-head workflows passed.

## Active ordered interface sequence
- P174 / PR #189: audio device panel accessibility; based on main.
- P175 / PR #190: Persona Library and profile creation; stacked on P174.
- P176 / PR #191: Customize Assistant and keyboard hue wheel; stacked on P175.
- P177 / PR #192: Plugin Manager accessibility; stacked on P176.
- P178 / PR #193: sensitive-action confirmations and permission grants; stacked on P177.
- P179 / PR #194: profile-scoped memory viewer; stacked on P178.
- P180 / PR #195: clipboard quick actions; stacked on P179.
- P181 / PR #196: schema-driven Plugin Settings; stacked on P180.
- P182 / PR #197: remote phone pairing accessibility; stacked on P181. Malformed test assertion corrected in `88242299fc1d8654fc02f2e2877d19c823429268`.
- P183 / PR #198: lock-screen accessibility; stacked on P182.
- P184: assistant HUD status accessibility; branch `qa/p184-hud-status-accessibility`, stacked on P183. See `handoff/P184.md`.
- Preserve dependency order; retarget each child only after its prerequisite merges and validate exact head.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Complete the interface audit, then continue the remaining whole-product roadmap through P200. P200 is not an automatic completion certificate.
- Continue code and automated tests without waiting for owner-device sessions. Windows GUI, physical audio, Android pairing and browser/WebGL/VRM acceptance remain separate deferred gates.
- Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

> Historical status snapshots below are retained for traceability.



## Integrated mainline
- P170 / PR #181 merged; 43/43 exact-head workflows passed.
- P171 / PR #182 merged as `3fb47aa12937e7dc2643058e70b20694e6b08149`; 52/52 exact-head workflows passed.
- P172 / PR #184 merged as `dc82c57c98f9f36f3f830419c8ced603ed197e20`; 54/54 exact-head workflows passed.
- P173 / PR #188 merged as `3897e717cb3512d610367d952af8e246619622f3`; 34/34 exact-head workflows passed.

## Active ordered interface sequence
- P174 / PR #189: audio device panel accessibility; based on main.
- P175 / PR #190: Persona Library and profile creation; stacked on P174.
- P176 / PR #191: Customize Assistant and keyboard hue wheel; stacked on P175.
- P177 / PR #192: Plugin Manager accessibility; stacked on P176.
- P178 / PR #193: sensitive-action confirmations and permission grants; stacked on P177.
- P179 / PR #194: profile-scoped memory viewer; stacked on P178.
- P180 / PR #195: clipboard quick actions; stacked on P179.
- P181 / PR #196: schema-driven Plugin Settings; stacked on P180.
- P182 / PR #197: remote phone pairing accessibility; stacked on P181. Its invalid test assertion was corrected in commit `88242299fc1d8654fc02f2e2877d19c823429268`; dedicated workflow is queued.
- P183: lock-screen accessibility; branch `qa/p183-lock-screen-accessibility`, stacked on P182. See `handoff/P183.md`.
- Preserve dependency order. Retarget each stacked branch only after its prerequisite merges, then validate the exact head.

## Product-wide scope
- P001–P200 cover the complete BATMAN 1.0 product, not only the interface.
- Finish the interface audit, then continue the remaining whole-product roadmap through P200. P200 is not an automatic completion certificate; add patches for verified gaps.
- Continue code and automated tests without waiting for owner-device sessions. Windows GUI, physical audio, Android pairing and browser/WebGL/VRM visual acceptance remain separate deferred gates.
- Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.

> Historical status snapshots below are retained for traceability.

 (22 December 2026)

## Mainline
- P170 / PR #181 merged; 43/43 exact-head workflows passed.
- P171 / PR #182 merged as `3fb47aa12937e7dc2643058e70b20694e6b08149`; 52/52 exact-head workflows passed.
- P172 / PR #184 merged as `dc82c57c98f9f36f3f830419c8ced603ed197e20`; 54/54 exact-head workflows passed.
- P173 / PR #188 merged as `3897e717cb3512d610367d952af8e246619622f3`; 34/34 exact-head workflows passed.

## Active sequence
- P174 / PR #189: audio device panel accessibility, including correct AudioDeviceOverlay metadata ownership.
- P175 / PR #190: Persona Library and Create Assistant Profile dialog accessibility.
- P176 / PR #191: Customize Assistant accessibility and keyboard hue-wheel controls.
- P177 / PR #192: Plugin Manager accessibility and state-aware toggle descriptions.
- P178 / PR #193: sensitive-action confirmation, assistant data-sharing approval and persistent grant manager.
- P179 / PR #194: profile-scoped memory viewer and fact-specific removal descriptions.
- P180 / PR #195: clipboard quick-action accessibility and transformation descriptions.
- P181 / PR #196: schema-driven Plugin Settings accessibility, including dynamic fields and live status descriptions.
- P182: remote phone pairing QR, manual URL/key, expiry and firewall error accessibility.
- Preserve merge order P174 → P175 → P176 → P177 → P178 → P179 → P180 → P181 → P182. Retarget each stacked branch to main after its prerequisite merges and rerun exact-head validation.
- P001–P200 cover the entire BATMAN product, not only the interface. Continue through the complete project-wide roadmap after these UI patches.

## Acceptance boundaries
- Continue code and automated tests without waiting for physical-device sessions.
- Windows GUI, physical audio, Android pairing and browser/WebGL/VRM visual acceptance remain separate deferred gates.
- Do not declare the interface complete until its code-level requirements are audited and implemented. Do not start the Autonomous Self-Development Engine before interface completion and user acceptance.
- P200 is not an automatic completion certificate; add patches if verified product gaps remain.

> Historical status snapshots below are retained for traceability and superseded by this verified continuation block.

# BATMAN 1.0 — current continuation pointer (22 December 2026)

## Verified state
- P168 PR #179 merged into `main` as `d6a8a910008dbd960d0b5a35fe94bd788936b65d`.
- Exact-head PR checks: 53/53 completed successfully, no failures or pending checks.
- P169 is active on `qa/p169-audio-reconnect-feedback`: guarded reconnect callback handling for audio-device/provider apply actions, truthful success/failure/unavailable logging, focused tests and Ubuntu/Windows CI ×3.

## Current sequence
1. Complete P169 exact-head Ubuntu/Windows workflow and broad compatibility checks.
2. Merge only after all required checks pass on the exact head.
3. Keep physical microphone/speaker acceptance distinct from CI; continue from source/test-backed interface gaps.
4. Keep Autonomous Self-Development Engine deferred until interface completion and user acceptance.

---

# BATMAN 1.0 — next patch pointer (22 December 2026)

## Verified state
- Mainline P167: `e0e8c1e260623b41373f64a69795435c21144d09`; 49 successful exact-head workflows, including Windows portable build and three clean GUI launches; one unrelated workflow cancelled, no failures.
- P168 PR #179 is based directly on main and contains only ten P168 files. It combines partial-save errors into one warning, suppresses success logs for partial outcomes, catches unexpected profile- and voice-store exceptions, and defers accent persistence if voice saving fails. Exact-head checks pending.

## Current sequence
1. Complete P168 exact-head Ubuntu/Windows and compatibility checks; merge only after all required checks succeed.
2. Keep owner-device GUI acceptance distinct from CI.
3. Continue the next source/test-backed interface gap.

---

# BATMAN 1.0 — next patch pointer (22 December 2026)

## Verified state
- Mainline P166: `0a3d46f4620792e64cdca1183226e79181e3eb0`; 58/58 exact-head workflows passed, including the Windows portable build and three clean launches.
- P167 PR #178 exact head `cc285e9c76dba93194439d743ed24555350e06ff`: 15 workflow successes, 11 in progress, 23 queued, one unrelated cancelled, no failures at last check. Focused Ubuntu passed; focused Windows pending. P106 Windows retry passed; Ubuntu retry queued.
- P168 PR #179 is stacked on P167. It aggregates all partial-save failures into one clear warning and suppresses success logs when any setting failed. It also defers accent persistence after voice failure so Cancel does not create a runtime/config mismatch. Tests and dedicated Ubuntu/Windows workflow committed; exact-head checks pending.

## Current sequence
1. Finish P167 exact-head CI, then merge only after every required check succeeds.
2. Retarget P168 to main and rerun all exact-head checks.
3. Keep owner-device GUI acceptance distinct from CI; continue from source/test-backed interface gaps.

---

# BATMAN 1.0 — next patch pointer (22 December 2026)

## Verified state
- Mainline P166: `0a3d46f4620792e64cdca1183226e79181e3eb0`; 58/58 exact-head workflows passed, including Windows portable build and three clean desktop launches.
- P167 PR #178 is now based directly on main. It preserves Customize after voice or user-name/UI-accent persistence failures and reports partial saves. Focused Ubuntu/Windows tests passed on the prior identical tree; new exact-head PR checks are pending.
- A P106 broad compatibility run exposed an existing intermittent temporary-directory cleanup race in `tests/test_p030_permissions.py`; the failed Ubuntu job needs a rerun after its Windows job finishes.

## Current sequence
1. Complete P167 exact-head CI and resolve/rerun the P106 test-cleanup flake.
2. Merge P167 only after exact-head checks pass.
3. Continue the next source/test-backed interface gap; keep manual Windows GUI acceptance distinct from CI.

---

# BATMAN 1.0 — next patch pointer (22 December 2026)

## Verified state
- Mainline P165: `386a376498ec685f891530a70607a02c93f8bd88`.
- P166 PR #177 head: `bc464188295e8325bbc9ac816b50a58c7e6cb407`; focused Ubuntu/Windows workflow passed. 57/58 exact-head workflows passed; A03 Windows x64 portable Alpha remains in progress. No current failures.
- P167 branch `qa/p167-customize-partial-save-recovery` is stacked on P166. It handles voice and user-name/UI-accent persistence failures so the Customize form does not silently close after partial save. Dedicated tests, workflow and handoff are committed.

## Current sequence
1. Finish the final P166 A03 Windows packaging workflow and merge PR #177 only after all exact-head workflows succeed.
2. Retarget P167 to main and rerun its exact-head Ubuntu/Windows regression workflow.
3. Keep owner-device GUI acceptance separate from CI; continue only from source/test-backed interface gaps.

---

# BATMAN 1.0 — next patch pointer (22 December 2026)

## Verified state
- P164 and P165 are merged into main; latest main commit is `386a376498ec685f891530a70607a02c93f8bd88`.
- P164 passed 49/49 exact-head workflows.
- P165 passed 25/25 exact-head workflows.
- P166 PR #177 is active on `qa/p166-customize-validation-recovery`, head `88458bcb5f238727d9f6fa9ffe3e3c7fb001f9c1`, based directly on main.
- P166 fixes the Customize form closing after a rejected profile save. Focused Ubuntu/Windows workflow passed; broader exact-head checks are still running.

## Current patch
**P166 — recover from Customize validation errors without losing edits.**

## Required gates
- Complete relevant P166 exact-head Ubuntu/Windows and compatibility checks.
- Manual Windows test: duplicate name warning, form retention, correction/save, and Cancel accent rollback.
- Merge only after required CI passes.
- Keep owner-device acceptance separate from CI.

---

# BATMAN 1.0 — next patch pointer (22 December 2026)

## Verified state
- P164 merged into main as `2df79340707655737df84f2a38d618a735f716ad` after 49/49 exact-head workflows passed.
- P165 PR #176 is retargeted to main; branch head `1a3ba390ddb7f424626c935194fce7416535510c`. Its focused workflow passed on the previous stacked base; retargeted exact-head validation is pending.
- P166 is active on `qa/p166-customize-validation-recovery`, stacked on P165. It prevents the Customize form from closing after a rejected profile save and preserves unsaved user inputs.

## Current patch
**P166 — recover from Customize validation errors without losing edits.**

## Required gates
- P165 exact-head Ubuntu/Windows CI and profile/Persona/restart compatibility.
- P166 exact-head Ubuntu/Windows CI; repeat relevant regressions three times and compile sources.
- Manual Windows test: duplicate name warning, form retention, correction/save, and Cancel accent rollback.
- Preserve P165 → P166 order. No force-push.

---

# BATMAN 1.0 — next patch and continuation

## Verified baseline — 22 December 2026
- Main: P163 at `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`.
- P164 is open as PR #175 at `2a6367a42ae6933a59383825216792b7d88577b5`; its dedicated workflow passed, while several broad compatibility workflows were pending at the audit snapshot.
- P165 is active on `qa/p165-profile-registry-name-invariant`, based on P164. It adds a registry-level guard against duplicate assistant display names and regression tests.
- P165 exact-head CI is pending. Preserve the P164 → P165 dependency order.
- The approved roadmap is 200 patches; no fixed interface-only patch count is documented. User-facing interface acceptance is incomplete; Autonomous Self-Development Engine remains deferred.

## Current patch
**P165 — enforce unique assistant display names at registry persistence.** Prevent direct callers from writing duplicate names even when they bypass the profile editor; reject before touching the registry file.

## Required delivery gates
- Run P165 and P164/P071/P067/P163 compatibility suites on Ubuntu and Windows three times.
- Compile all Python sources; inspect exact-head workflow results.
- Merge only after P164 is integrated and P165 is rebased/retargeted without force-pushing.
- Keep CI, packaged-build validation and owner-device acceptance separate.

---

# BATMAN 1.0 — next patch and continuation

## Verified baseline — 22 December 2026
- Main head: `30c11fd60b3cbe2b7afa8229cafd160b15adc6f2`; latest merged patch: P163.
- P163 PR #174 merged after all 48 exact-head pull-request workflows passed with zero failures, including P163 Ubuntu/Windows focused tests, A02, A03 and P027–P030 actual UI capture.
- P163 ensures active assistant profile edits (display name, Persona instructions and saved Persona reference) correctly expose APPLY & RESTART by comparing the full persisted Profile with the process-frozen snapshot.
- P164 is active on `qa/p164-profile-edit-name-uniqueness`: align edit-time assistant display-name validation with creation-time validation. Duplicate names are compared case-insensitively, the profile being edited is excluded, and failed edits must not persist any field.
- No fixed interface-only patch count is documented. Use the approved 200-patch roadmap and verify every feature in source and tests.
- User-facing interface acceptance is not complete. Autonomous Self-Development Engine remains deferred.

## Current patch
**P164 — enforce unique assistant display names during edits.** Reject a rename that collides with any other built-in or custom profile, preserve the current profile's own name when editing its other fields, and leave storage unchanged on rejection.

## Required delivery gates
- Separate source implementation, executable tests, compile/lint, build, exact-head CI, merge and owner-device acceptance.
- Maintain a numbered patch handoff with objective, changed files, test evidence, limitations and rollback.
- Update PATCHES.md, NEXT_PATCH.md, HANDOFF.md and PROJECT_STATUS.md.
- Preserve Persona/Avatar/assistant identity separation, independent task contexts and explicit approval for sensitive actions.

> Historical ledger below: retain for traceability; the dated status snapshots below are superseded by the verified continuation block above.

> Historical ledger below: retain for traceability; the dated status snapshots below are superseded by the verified continuation block above.\n\n# BATMAN 1.0 — current continuation pointer (21 December 2026)

> This current-state block supersedes the older P120–P155 planning notes below where they conflict. Historical verification instructions are retained for traceability.

- Current repository: `clawahmed-web/Batman-1.0`, branch `main`.
- P154 + P155 are merged through PR #162 at `4b3991a08797c1da80f06846e2ab23c08f6b1e28`.
- A03 Windows portable clean-launch passed three fresh extraction/launch cycles.
- A04 run `50854080607`: integration and Ollama/Qwen3 jobs both completed successfully. Arabic required retry after an initial read timeout; physical RTX 3050 performance is not yet measured.
- Do not select P156 from stale notes. Inspect current integrated UI/VRM implementation and executable tests first; the current avatar path already includes dynamic VRM update, audio-driven visemes, generation guards, avatar replacement cleanup and pagehide teardown.
- Next acceptance work is real Android/Windows device testing: microphone/speaker, interruption, dashboard cleanup, representative VRM rendering and latency. Do not claim CI as physical-device acceptance.
- Keep Persona, Avatar and assistant identity distinct. Keep the VRM animation runtime authoritative; do not add static pose controls or manual bone overrides.
- Autonomous Self-Development Engine remains deferred until the user-facing interface is complete and accepted.

---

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

## P117 continuation — 20 December 2026
- Branch: qa/p117-avatar-pose-editor.
- Static pose selection and manual bone rotations were removed after clarifying that assistant avatars are continuously animated.
- The VRM runtime remains responsible for idle, speech-reactive and expression-driven movement; legacy saved pose values are preserved but ignored.
- P074 and preview-page regression tests now guard against static pose overrides. Exact-head Ubuntu/Windows and P057/P058 motion workflows remain required.
- Next: audit animation lifecycle, model reload/disposal and per-profile avatar isolation; then continue compatible hair/outfit mesh assets and accessory fitting. Physical Android acceptance remains separate from CI.


## P118 — smart additive full-body avatar motion (merged)
- PR #117 merged into `main` as `5dc503666b7c64b0f005aa4e1a14bc3cf8f74cf8`.
- Exact pre-merge head `2305ff76847e9e2a36563c719d85ccf5a0d2ef1a`: all 39 matching GitHub Actions workflow runs succeeded, including P057/P058 on Windows and Ubuntu and P074/P075 regressions.
- Delivers continuous additive full-body movement across supported humanoid VRM bones, state-driven gestures, distinct built-in assistant motion styles, reduced-motion support and source-pose preservation.
- Physical-device visual review with representative user VRM models remains a separate acceptance step.

## P119 — avatar state lifecycle (merged)
- PR #118 merged into `main` as `de43d5b320ccb5b142fed1d12cff97df87b5bb66` after all 32 exact-head GitHub Actions workflows passed.
- Branch: `qa/p119-avatar-state-lifecycle`.
- Centralizes JS state normalization: `PROCESSING → THINKING`, `MUTED → STANDBY`; invalid values are rejected by the controller and safely fall back to IDLE in pose calculation.
- Speaking is now a temporary overlay: the controller and Python HUD remember the active non-speaking state and restore it when speech stops. Example: LISTENING → SPEAKING → LISTENING, not LISTENING → SPEAKING → IDLE.
- The preview's public state API uses the same normalizer and preserves the resume state through direct speaking toggles and expression updates.
- Added JS controller/alias tests, Python HUD lifecycle tests and preview integration assertions. P058 path filters now include the Python HUD module.
- Exact-head CI passed 32/32, including P057/P058, P074/P075, Windows source/portable Alpha, and existing avatar/accessory acceptance workflows.

## P120 — VRM load and disposal lifecycle (in progress)
- Branch: `qa/p120-vrm-load-lifecycle`.
- Fetch the VRM binary once; calculate SHA-256 and parse the same bytes, avoiding a hash/model mismatch if the stored file changes between requests.
- Use generation tokens and AbortController so superseded or closed preview loads cannot install stale models. Keep the current Avatar visible if a replacement load fails.
- Add an explicit reload hook, centralize old-model/accessory/motion cleanup, and release geometry/material/texture resources and the animation frame on pagehide.
- Reject accessory attachment if its asynchronous load finishes after the active Avatar has changed.
- Add preview regression tests for single-payload loading, stale completion rejection, accessory races and resource cleanup. A dedicated P120 workflow repeats focused Python/Node tests three times on Ubuntu and Windows. Browser/WebGL visual validation remains separate.

## Next after P120
- P121: add restrained eye/head attention tracking tied to listening, speaking and thinking without overriding imported animation.
- P121: add restrained eye/head attention tracking tied to listening, speaking and thinking without overriding imported animation.
- P122: broaden humanoid-rig compatibility diagnostics and model-specific graceful fallbacks.
- Preserve continuous motion, assistant identity isolation, Persona/Avatar separation and user-imported VRM animation as the source pose.


## Verified continuation — 21 December 2026
- P120 PR #119 merged to main as `c06acae1bc357cc428f059174733b7fcb42f755e`.
- Exact P120 PR head `8c6bb3ff3c094e508dcd9deda67bc206a0679346`: all 32 matching GitHub Actions runs passed, including Windows/Ubuntu lifecycle tests repeated three times.
- P121 is now active on `qa/p121-smart-eye-head-attention`.
- P121 adds subtle state-aware eye/head attention, frame-rate-aware smoothing, reduced-motion support, graceful missing-eye-bone handling, and reversible additive offsets layered after source VRM animation.
- Preview update order is attention-offset removal → body-motion-offset removal → `vrm.update(delta)` → body-motion layer → attention layer. Teardown disposes attention with the active VRM.
- P121 adds Node tests, preview integration assertions, and a dedicated Ubuntu/Windows workflow with three repetitions.
- P121 exact-head attention tests passed on Ubuntu and Windows. The remaining A04 Ollama integration job was still running at the latest check; do not merge until all exact-head workflows complete.
- P122 is now active on `qa/p122-humanoid-rig-diagnostics` (based on the P121 candidate branch). It adds read-only rig diagnostics and feature-safe fallbacks; it does not mutate the imported VRM or replace source animation.
- See `handoff/P120.md` and `handoff/P121.md`. CI is not owner-device acceptance.

## Deferred milestone — Autonomous Self-Development Engine (after the BATMAN interface)
- Do not start implementation until the user-facing BATMAN interface redesign and its acceptance are complete.
- Allow the user to request code changes in natural language: inspect, add, modify, refactor or remove project features.
- Give the agent scoped repository access and an explicit permission model; separate read, edit, test, commit and publish permissions.
- Perform changes in an isolated worktree/branch or sandbox, never directly against the protected working baseline.
- Run focused tests plus relevant regression suites; report exact files, diffs, test results and limitations.
- Create recoverable checkpoints/backups and support rollback when a change fails validation.
- Require explicit confirmation for destructive actions, data deletion, permission/security changes, dependency upgrades with material risk, and external publishing.
- Support safe self-update/restart orchestration for BATMAN components, with health checks and recovery if restart/update fails.
- Keep a human approval gate before merging or publishing changes; never claim a successful runtime update from code-generation or CI evidence alone.
- Track as a post-interface milestone; no implementation is authorized before the interface is complete.


## P122 — humanoid rig diagnostics (in progress)
- New `avatar_rig_diagnostics.js` inspects normalized VRM bones without mutating the model.
- Reports full/partial/limited/unsupported rig status, present and missing core/optional bones, and explicit support flags for full-body motion, upper-body motion, head/eye attention, hand gestures and leg motion.
- Produces conservative fallbacks: preserve imported animation, skip unsupported limb/eye layers, and avoid inventing missing bones.
- Tests cover full, partial, limited and non-VRM assets. Dedicated Ubuntu/Windows CI repeats the focused Node suite three times.
- Browser/WebGL visual acceptance across representative user VRMs remains separate from source tests.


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


## P125 — audio-driven VRM viseme input (candidate, 21 December 2026)
- Branch: `qa/p125-audio-viseme-expression-bridge`, stacked on P124.
- Replaces the preview's elapsed-time sine-wave mouth flap with a real playback-frame input contract: `window.setBatmanVisemeFrame([level, openness, width])`.
- Maps the existing playback pipeline's audio-derived level/openness/width tuple to the standard VRM `aa/ih/ou/ee/oh` mouth presets, with bounded values, silence gating and smooth blending. Blink and emotion channels remain independent.
- Accepts either tuple or named object frames; malformed frames fail closed to a closed mouth. Speech stop resets the viseme target.
- Adds Node tests for vowel-shape differentiation, clamping, malformed/silent frames, smooth decay, plus preview integration assertions. Dedicated three-repeat Ubuntu/Windows workflow added.
- Important boundary: the browser preview now exposes the tested viseme receiver, but the desktop playback producer is not yet connected to this browser preview. The Python playback path already calculates viseme frames for its own HUD. P126 must bridge those frames to the preview through a bounded, lifecycle-safe local channel before claiming end-to-end lip sync.
- No browser/WebGL or owner-device visual acceptance claimed.


## P126 — browser VRM audio-viseme playback bridge (candidate, 21 December 2026)
- Branch: `qa/p126-browser-viseme-playback-bridge`, based on the P125 candidate head.
- Routes each audio-derived viseme batch from `app/main.py` through the main window to both the classic HUD and the active full-body VRM widget.
- The embedded preview accepts finite frame triples and schedules them using the playback cursor's audible-start timestamp. Contiguous chunks append/overlap on one bounded schedule; the render loop selects the frame matching current playback time and clears it when the schedule ends.
- No new network listener, audio upload or transcript forwarding is added. The bridge uses the already-open local QWebEngine page.
- Adds focused Python integration-contract tests and a dedicated three-repeat Ubuntu/Windows workflow, plus `handoff/P126.md`.
- This is not physical-device or browser/WebGL acceptance. Check real lip-sync timing on representative VRM models and actual output hardware separately. P125 Arabic text-to-viseme coverage is unchanged.

## Next after P126
- Run exact-head P126 Ubuntu/Windows workflows and focused P121–P125 regressions against the current stacked head.
- Review the browser schedule under late, overlapping, interrupted and restarted audio; ensure the mouth returns smoothly to rest.
- Only after the P121–P126 chain is integrated, select the next feature from the existing roadmap and test evidence. Do not start P201+ before the Self-Development Engine gate.


## P127 — interruption-safe VRM viseme reset (candidate)
- Branch: `qa/p127-viseme-interruption-reset`, stacked on P126.
- Clear the browser's pending viseme schedule and active expression target whenever the desktop avatar leaves SPEAKING. This closes a lifecycle hole where clearing only the active frame could allow a still-queued future frame to reopen the mouth on the next render tick.
- Add source-contract tests and repeated cross-platform CI; physical speaker interruption and WebGL recovery still require owner-device acceptance.

 
## P128 — late-frame playback guard (candidate)
- Branch: `qa/p128-viseme-late-frame-guard`, stacked on P127.
- The browser scheduler now rejects batches that arrive after their audible window and trims elapsed prefixes from partially late batches.
- Playback sampling is monotonic across wall-clock adjustments; only explicit schedule clear resets the guard.
- Node tests cover fully late batches, partial late trimming and backward clock movement.
- Exact-head Ubuntu/Windows validation and owner-device speaker/WebGL acceptance remain separate.


## P131 — expression controller hardening (candidate, 21 December 2026)
- Branch: qa/p131-expression-controller-hardening, based on the P130 candidate head.
- The shared VRM expression controller now ignores malformed mapping containers/descriptors instead of crashing while reading imported/configured expression presets.
- Controller channel registration and target computation use the same validated mapping; empty names and non-finite weights are rejected, and accepted weights remain clamped.
- Disposal closes the controller before calling the external expression manager, attempts to reset every channel even if one setter throws, and returns the failed channel names. Repeated disposal is safe.
- setTarget, setVisemeFrame and update no longer allow post-disposal state changes or writes.
- Added malformed mapping, cleanup-failure and post-disposal regressions. Exact-head Ubuntu/Windows three-repeat CI is pending.
- Real browser/WebGL facial behavior and model-specific expression support still require visual acceptance with representative VRM files.


## P132 — viseme scheduler overlap merge guard (candidate, 21 December 2026)
- Branch: qa/p132-viseme-overlap-merge-guard, stacked on P131.
- Fixed a queue replacement edge case when delayed playback callbacks arrive out of order. Earlier overlapping batches now contribute only the unique prefix and any suffix beyond the existing queued window; the queued overlap remains authoritative.
- Completely disjoint older batches are rejected rather than replacing newer scheduled speech.
- Short in-order overlaps preserve the old queue suffix, and a one-frame packet gap is represented as a closed-mouth frame so timing is not compressed.
- Added four targeted Node regressions; dedicated Ubuntu/Windows three-repeat CI is pending.
- Physical audio timing and real-browser/WebGL facial acceptance remain separate gates.


## Current next step — after P132
- P131 hardens expression mapping validation, failure-tolerant disposal and post-disposal no-op behavior.
- P132 protects the viseme scheduler from out-of-order overlapping audio batches while preserving timeline alignment.
- Before starting P133, synchronize P131/P132 with the current P130/P131 ancestry and rerun exact-head Ubuntu/Windows workflows.
- Then review the integrated speaking lifecycle end to end: continuous speech chunks, overlap, late arrival, interruption, normal completion, avatar replacement and pagehide. Do not claim physical lip-sync acceptance without testing actual playback output and representative VRM models.
- Do not start the Autonomous Self-Development Engine until the user-facing BATMAN interface is complete.


## P132 timing-safety correction
- Keep malformed frame positions as timed silence; never filter invalid middle frames out of a playback batch because that compresses the audio-to-mouth timeline.
- Reject batches with no valid frame. Keep the new mixed-validity regression in all downstream scheduler workflows.


## P133 — interrupted speech generation guard (CI-verified; device acceptance pending)
- Branch: `qa/p133-viseme-interrupt-epoch-guard`; exact current head: `1bb2a831a837b851b9da8a3fffe9b2da84770291`.
- Tags received PCM chunks with a monotonic generation, rejects stale chunks before viseme dispatch, keeps batches generation-homogeneous, and carries the generation through both desktop HUDs and the browser preview.
- Restored the original CRLF line endings in `app/main.py`; the meaningful diff is now 124 lines of additions/deletions rather than a whole-file line-ending rewrite.
- Exact-head dedicated push run [50782137700](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50782137700), dedicated PR run [50782144114](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50782144114), and integrated lifecycle run [50782144191](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50782144191) all passed on Ubuntu and Windows. Each focused lifecycle suite repeated three times per platform.
- PR #133 remains open and Draft. Physical speaker interruption/restart, Arabic speech-to-viseme quality, representative VRM browser/WebGL appearance, and owner-device acceptance remain unverified.
- P134 remains blocked until the P121–P133 stack has been reviewed and the physical/browser acceptance gates have been assessed.


## Current next step — after P133
- P133 now carries the speech-generation token from received PCM chunks through playback, the classic HUD, the full-body VRM widget and the browser scheduler.
- Exact-head P133 dedicated and integrated CI passed on Ubuntu and Windows with three repetitions per platform. The remaining gate is manual/device acceptance, not another source-level CI run.
- Audit generation boundaries across reconnect, local-engine interruption, rapid stop/restart, model replacement and pagehide. Keep the known audio-device output buffer limitation explicit.
- P134 should target a distinct defect found by that audit, not duplicate scheduler or generation work.
- Do not start the Autonomous Self-Development Engine until the user-facing BATMAN interface is complete.



## P134 — interruptible speaker output (candidate, 21 December 2026)
- Branch: `qa/p134-interruptible-output-flush-v2`, stacked on the latest P133 branch head.
- Adds `core.playback_output.InterruptibleOutput` around the persistent PortAudio output stream. An explicit interrupt advances the speech generation and calls `abort()` to discard device-buffered audio where the host API supports it.
- Rejects stale in-flight writes; the next current-generation write restarts the aborted stream lazily. Normal end-of-turn playback is unchanged so completed speech drains naturally.
- Adds fake-stream tests for abort, stale requests, in-flight cancellation, restart, detach and runtime wiring. P127/P133 regressions run three times on Ubuntu and Windows.
- Physical host-API behavior remains a separate acceptance gate; do not claim zero-latency interruption until tested on the owner's speaker and driver.
- Do not start the Autonomous Self-Development Engine until the user-facing BATMAN interface is complete.


## P135 — output stream identity guard (candidate, 21 December 2026)
- Branch: `qa/p135-output-stream-identity-guard`, stacked on P134 PR #136 branch `qa/p134-interruptible-output-flush-v2`.
- Adds a monotonic stream epoch in addition to the speech generation. A write reports success only if the same stream object and epoch are still active when it completes.
- A write or write exception from a detached/replaced stream is treated as stale cancellation; genuine errors from the still-active stream continue to propagate.
- Adds regressions for in-flight old-stream completion after same-generation replacement and for current writes to the replacement stream.
- P135, P134, P133 and P127 suites repeat three times on Ubuntu and Windows.
- This guards controller state, not sound already accepted by detached hardware. Device replacement must still abort/close the old endpoint; physical speaker and Bluetooth/USB acceptance remain manual.
- P134 #136 remains an unmerged dependency. Merge P133, then P134, then P135 in order; do not merge this candidate directly to main.


## P136 — audio device handover (candidate, 21 December 2026)
- Branch: `qa/p136-audio-device-handover`, stacked on P135 PR #138 branch `qa/p135-output-stream-identity-guard`.
- Reconnect handover now retires the old endpoint (abort/stop/close) before opening a replacement, protecting exclusive host APIs.
- Each playback coroutine is bound to its own expected stream object; an old coroutine cannot write into a new session's endpoint even when playback generations match.
- Opening is generation-aware both before and after the host API call. Interrupts during open retire the late endpoint; already-stale requests skip opening.
- Teardown is ownership-aware so an old coroutine cannot detach or close a newer session's stream.
- CI covers P136/P135/P134/P133/P127 on Ubuntu and Windows, three repetitions each.
- This is reconnect-driven handover, not an automatic OS hot-plug watcher. Physical speaker/Bluetooth/USB acceptance remains manual.
- Merge dependencies in order: P133 → P134 → P135 → P136. Do not merge this candidate directly to main.

- Final owner teardown now also holds the lifecycle lock through abort/stop/close; a reconnect cannot start its open until the old endpoint has actually released the host API. Stale old-session finalizers no longer clear the new session's speaking HUD state.


## P137 — audio hot-plug recovery (candidate, 21 December 2026)
- Branch: `qa/p137-audio-hotplug-recovery`, stacked on P136 PR #139 branch `qa/p136-audio-device-handover`.
- Adds a cheap audio topology snapshot for input/output endpoint presence and OS default-device indices; it does not open devices or run expensive probes.
- A session-scoped watcher polls every 3 seconds on a worker thread and requires two consecutive matching changes before requesting a context-preserving reconnect.
- P136 then retires old endpoints and opens the current configured/default devices. A device reappearing can therefore restore the saved selection without restarting BATMAN.
- CI covers P137/P136/P135/P134/P133/P127 three times on Ubuntu and Windows.
- This is polling-based recovery (roughly 6-second confirmation), not native event subscription or zero-gap handover. Physical Bluetooth/USB/headset acceptance remains manual.
- Merge dependencies in order: P133 → P134 → P135 → P136 → P137.


## P138 — audio health and routing dashboard (candidate, 21 December 2026)
- Branch: `qa/p138-audio-routing-dashboard`, stacked on P137 PR #140.
- Adds non-invasive routing status for saved microphone/speaker selections, current target, host API and fallback to OS default. It does not open or probe audio streams.
- Extends AUDIO DEVICES with a live route panel, four-second refresh while visible, manual refresh and explicit fallback/unavailable states. Worker-thread snapshots are returned to Qt by signal.
- Existing microphone meter and speaker tone remain the real signal checks; topology status is not proof of audible/recorded sound.
- CI repeats P138/P137/P136/P135/P134/P133/P127 on Ubuntu and Windows three times.
- Physical Windows/Linux/Bluetooth/USB acceptance remains manual.
- Merge order: P133 → P134 → P135 → P136 → P137 → P138.


## P139 — audio runtime health telemetry (candidate, 21 December 2026)
- Branch: `qa/p139-audio-runtime-health`, stacked on P138 PR #141.
- Adds thread-safe counters for microphone callbacks/frames, PortAudio input overflow/underflow flags, successful speaker writes/bytes, output errors, fallback events and reconnects.
- Records last input/output activity ages using monotonic time; no audio content or transcript is stored.
- Exposes runtime metrics in AUDIO DEVICES alongside P138 route status; snapshots are lock-protected and fetched off the GUI thread.
- CI repeats P139/P138/P137/P136/P135/P134/P133/P127 on Ubuntu and Windows three times.
- Counters are diagnostic only; actual speech/audibility still requires the microphone and speaker TEST controls and physical acceptance.
- Merge order: P133 → P134 → P135 → P136 → P137 → P138 → P139.


## P140 — current continuation (21 December 2026)
- P140 is open as a draft candidate on `qa/p140-audio-stream-liveness-watchdog`, stacked on P139 PR #142.
- It monitors callback delivery rather than signal level. The eight-second stale threshold plus two consecutive two-second observations avoids reconnecting for ordinary short gaps; a recovered callback resets the detector.
- Exact-head push workflow [50794380222](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50794380222) passed on Ubuntu and Windows. Each platform completed three repetitions of the nine focused suites (234 test executions per platform). Physical microphone recovery remains an owner-device check.
- Keep the dependency order P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140. Do not merge P140 directly to main.
- Next after P140: inspect actual session cancellation and stream teardown under repeated stall/recovery races; only then choose the next distinct audio/runtime defect.


## P141 — current continuation (21 December 2026)
- P141 is an open draft candidate on `qa/p141-audio-watchdog-session-lifecycle`, stacked on P140 PR #143.
- Lifecycle correction: the microphone watchdog is polled by `_listen_audio` itself, not a detached background task. Its `finally` deactivates heartbeat state before the stream closes; inactive streams trigger a context-preserving reconnect.
- Exact-head workflow 50797452455 passed on Ubuntu and Windows. Each platform ran ten focused suites three times (249 test executions per platform), plus compileall. Physical audio acceptance remains manual.
- Preserve merge dependency order P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140 → P141.
- Next review target: reconnect-event coalescing and duplicate reconnect requests from simultaneous audio-topology, callback-stall and stream-inactive signals.


## P142 — current continuation (21 December 2026)
- P142 is an open draft candidate on `qa/p142-reconnect-request-coalescing`, stacked on P141 PR #144.
- It fixes last-writer-wins reconnect metadata: a deliberate fresh-session request now takes precedence over concurrent resumable reconnect causes. Pending requests survive the previous TaskGroup unwinding.
- Exact-head workflow [50798095140](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50798095140) passed on Ubuntu and Windows after correcting the concurrent-test barrier. Each platform completed eleven suites three times (276 test executions per platform), plus compileall.
- Preserve dependency order P133 → P134 → P135 → P136 → P137 → P138 → P139 → P140 → P141 → P142.
- Next review: inspect the full reconnect loop for event/request handoff races and ensure one logical batch causes one rebuild even when multiple trigger sources fire together.


## P143 — next verification
- P143 adds deterministic coverage for reconnect event scheduling, empty duplicate wakes, worker-thread signals and requests carried across TaskGroup unwind/session startup.
- Keep P143 stacked on P142. Do not merge until the entire P133–P143 dependency chain is reviewed in order.
- Exact-head workflow [50798797230](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50798797230) passed on Ubuntu and Windows: thirteen focused suites three times (300 test executions per platform), plus compileall. Physical audio-device reconnect and full GUI acceptance remain separate owner-device checks.
- Next audit after P143: verify the reconnect supervisor's retry/backoff and failure containment so a repeated provider-connect failure cannot create a tight reconnect loop or silently abandon pending requests.


## P144 — next verification
- P144 isolates retry delay state and resets it only after a session has remained connected for at least 30 seconds; network failures retain bounded exponential backoff.
- Keep P144 stacked on P143; do not merge until the complete P133–P144 dependency chain is reviewed in order.
- Exact-head workflow [50800394344](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50800394344) passed on Ubuntu and Windows: compileall plus thirteen focused suites three times per platform. Real provider outage and network restoration checks remain manual.
- Next audit: inspect exception classification and cancellation behavior around the outer supervisor so intentional shutdown, task cancellation and recoverable provider errors cannot be mistaken for one another.


## P145 — next verification
- P145 adds an explicit cancellation boundary to the reconnect supervisor: direct and nested `asyncio.CancelledError` must propagate rather than become retryable network failures.
- Keep P145 stacked on P144 PR #147; do not merge until the complete P133–P145 dependency chain is reviewed in order.
- Run the exact-head Ubuntu/Windows workflow three times for P145 and all dependent reconnect/audio lifecycle suites.
- Owner-device acceptance still required: close BATMAN during an active provider session and confirm shutdown completes without a new reconnect attempt; repeat with an active microphone stream.
- Next audit after P145: classify ordinary provider exceptions versus local programming/configuration failures so only transient failures enter retry/backoff, without hiding actionable faults.


## P146 — next verification
- Review PR #149 as a child of P145 PR #148; preserve the stacked dependency chain and do not merge out of order.
- Confirm exact-head Ubuntu/Windows classifier workflow passes all three repetitions, including P145 cancellation and P144–P133/P127 regressions.
- Acceptance: induce a genuine temporary network failure and confirm bounded retry; separately test invalid credentials/configuration and an unknown local exception to confirm they are visible and do not enter a retry loop.
- Next audit: ensure the top-level runtime/GUI reports a stopped supervisor clearly and offers a safe user-initiated restart path, without silently restarting non-transient failures.


## P147 — next verification
- Review PR #150 as a child of P146 PR #149; keep the P145 → P146 → P147 dependency chain intact and do not merge out of order.
- Verify exact-head Ubuntu/Windows workflow passes three repetitions and all earlier reconnect/audio lifecycle regressions.
- Owner-device test: trigger a controlled non-transient exception and confirm the HUD shows SLEEPING plus clear close/reopen guidance, while no raw exception text or credentials appear in the panel.
- Next UI/runtime task: design a safe user-initiated in-app restart control only after inspecting the actual MainWindow controls and shutdown lifecycle; do not fake a restart by spawning a second runtime beside the first.


## P148 — next verification
- Review PR #151 as a child of P147 PR #150; preserve the P144 → P145 → P146 → P147 → P148 dependency chain and do not merge out of order.
- Confirm exact-head Ubuntu/Windows workflows pass, including the P147 reporting tests updated for the restart button.
- Owner-device test: force a controlled non-transient runtime failure, use RESTART BATMAN, confirm one fresh process starts after the old runtime cleanup, and verify the same profile/configuration loads.
- Verify no duplicate microphone/output streams, dashboard listener, task engine or plugin workers remain. Also test a process-launch failure and retry from the retained UI.
- Next patch candidate: add restart progress/state feedback and bounded handoff timeout only if the owner-device test reveals a real need; do not add speculative process orchestration.


## P149 — next verification
- Review P149 PR as a child of P148 PR #151; preserve the P144 → P145 → P146 → P147 → P148 → P149 dependency chain and do not merge out of order.
- Confirm exact-head Ubuntu/Windows runs pass and both task and routine scheduler shutdown tests are stable across all repetitions.
- Owner-device test: trigger a non-transient failure during speech and while a background task is active. Confirm output stream retirement, microphone context closure, TaskEngine scheduler/worker exit, then one replacement process only.
- Confirm the dashboard listener is released by asyncio task cancellation and no duplicate listener appears after restart; verify with an OS-level socket/process check on Windows.
- Verify a deliberately slow worker keeps the restart UI in a waiting state and does not spawn a second process until the worker exits.
- Do not add plugin-specific shutdown hooks until the plugin API defines an explicit lifecycle contract; current plugins are synchronous registry calls and may own their own external workers.


## P150 — verification
- Review PR #153 as a child of P149 PR #152; do not merge out of order.
- Confirm exact-head Ubuntu and Windows P150 workflows pass all three repetitions.
- Verify the shutdown signal is raised only after the goodbye and session summary complete, and is recognized through nested TaskGroup exception groups.
- Verify `asyncio.run` unwinds the microphone context and session TaskGroup before the runner quits Qt; main-thread `JarvisLive.finish()` must run before process exit.
- Owner-device test: issue the voice shutdown command during speech and while a background task is active; confirm no abrupt process exit, no duplicate summary, no orphan microphone/output stream, and no second BATMAN process.
- Do not start P151 until P150 CI is green and the next real user-facing gap is reviewed. Do not claim hardware acceptance from CI.


## P151 — verification
- Review PR #154 as a child of P150 PR #153; preserve the P147 → P148 → P149 → P150 → P151 merge order.
- Require exact-head Ubuntu and Windows P151 workflows to pass all three repetitions.
- Confirm the seven executable coordinator tests pass; do not treat source-text assertions alone as runtime proof.
- Recheck that the P150 voice shutdown still awaits goodbye and summary, then unwinds the TaskGroup before Qt exits and `JarvisLive.finish()` runs.
- Owner-device acceptance remains required for active speech, active background work, physical input/output device release, dashboard/phone cleanup and no orphan process.
- Do not start P152 until P151 CI is green and the next real lifecycle gap is reviewed.


## P152 — verification
- Review PR #155 as a child of P151 PR #154; preserve P147 → P148 → P149 → P150 → P151 → P152 order.
- Require exact-head Ubuntu and Windows P152 workflows to pass all three repetitions.
- Confirm the integration test order: child worker finalizer → async session resource exit → UI quit callback.
- Confirm ordinary failures and mixed shutdown/failure exception groups still propagate to runtime failure reporting.
- Recheck that `JarvisLive.finish()` remains on the UI/main thread after the mainloop exits.
- Owner-device acceptance remains required for microphone/speaker release, dashboard/phone cleanup and no-orphan-process behavior.
- Do not start P153 until P152 CI is green and the next real lifecycle gap is reviewed.

## P153 — verification
- Review PR for `qa/p153-graceful-window-close` as a child of P152 PR #155; preserve P147 → P148 → P149 → P150 → P151 → P152 → P153 order.
- Require exact-head Ubuntu and Windows workflows to pass all three repetitions, including P153 idle-close and active-TaskGroup finalizer ordering tests.
- Confirm a close request during initial setup exits without creating JarvisLive; during reconnect backoff/no-engine wait it wakes promptly; during active session it completes goodbye/summary and unwinds all session tasks before Qt quits.
- Confirm voice shutdown and window close share the same one-shot coordinator and cannot trigger duplicate goodbye/summary sequences.
- Confirm `run_shutdown_gate` retries a false/raising `finish()` and never reaches `_exit_process` until all owned resources report quiescence; test the RETRY SHUTDOWN button and reject window-close bypass while cleanup is pending.
- Confirm root `asyncio.CancelledError` produces a stopped-runtime recovery state only after the runtime loop has unwound.
- Owner-device acceptance: close the actual Windows window during active speech, active task, provider connection/reconnect and phone audio; verify device release, dashboard stop and no orphan process.
- Do not start the autonomous self-development engine before the user-facing interface is complete.
- After P153 CI is green, inspect the next real lifecycle gap before planning P154.


## P154 — thread-safe Qt application quit (candidate, 21 December 2026)
- Branch: `qa/p154-threadsafe-ui-quit`, based on P153 head `4a44b6440e66813f441a3d17584922d0b2165bd2`.
- A03 portable smoke successfully opened the actual Windows GUI and verified the bundled Python/Qt DLLs, but failed when the process did not exit after WM_CLOSE. Do not weaken the smoke assertion.
- Adds a QObject-owned application-quit bridge connected to QApplication.quit with Qt.QueuedConnection. Routes all runtime/application quit requests through JarvisUI.request_app_quit(), rather than calling the Qt application quit method from a worker thread.
- Adds source-contract tests and a dedicated Ubuntu/Windows workflow; P153 shutdown regressions repeat three times.
- Exact-head A03 clean-launch must still pass three fresh extractions and normal process exit before the portable package is accepted.
- Autonomous Self-Development Engine remains deferred until the user-facing interface is complete.


## P155 — shutdown regression contract alignment (candidate, 21 December 2026)
- Branch: `qa/p155-shutdown-contract-alignment`, based on P154 `f76d681c80405b4a5d043187f9bc3d494cdce6f6`.
- Updated older P148/P150/P152 source-contract tests to assert the new queued `ui.request_app_quit()` API introduced in P154, instead of requiring direct `ui.root.quit()` calls.
- Preserved the runtime-unwind and cleanup ordering checks; no production shutdown safety checks were weakened.
- Added a three-repeat Ubuntu/Windows regression workflow covering P148, P150, P152, P153 and P154.
- Portable A03 clean-launch remains a separate required acceptance gate.
- Autonomous Self-Development Engine remains deferred until the user-facing interface is complete.


---

## Current continuation pointer — 21 December 2026
- P154/P155 are merged in main; A03 clean portable launch passed three cycles; A04 Qwen3/Windows CI passed both jobs (Arabic needed retry after one timeout).
- P156 is in progress on `qa/p156-arabic-viseme-support`: Arabic transcript hints now map to conservative mouth articulation classes while PCM remains authoritative for timing and intensity.
- Run exact-head tests before merge. Do not call this real-device acceptance.
- Next inspect dashboard-to-preview viseme transport and end-to-end speech interruption/session replacement; then validate Persona/Avatar/profile separation and actual UI flow.
- Keep the autonomous self-development engine deferred until the user-facing interface is complete and accepted.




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


## Active next patch — P208.23
- Branch: `qa/p208-23-recovery-activation-rollback-guard`, stacked on P208.22 / PR #255.
- Recovery re-verifies the original source immediately after switching settings to the destination. A source mutation in that interval restores the original configured root and retains the destination plus recovery journal.
- If settings rollback fails, both folders and the journal are preserved and an explicit manual-review error is raised.
- Ubuntu/Windows exact-head CI pending; manual Windows acceptance remains outstanding.

## Next after P208.23
- Validate the full P208.17–P208.23 stack in dependency order; do not merge until exact-head required checks pass.
- Complete owner-device Windows GUI/external-drive acceptance for refresh, recovery, migration, export and manual cleanup.
- Resume the wider BATMAN roadmap: assistant/session orchestration, concurrent assistants, permission/approval controls, Personas and Avatar Creator.

- P208.24–P208.27 focused workflows now use pull-request validation only, avoiding duplicate push and PR runs for the same patch head.


# P208.30 active continuation — read-only unified storage inventory
- Branch: `qa/p208-30-unified-storage-inventory`, stacked on P208.29 / PR #262 at `f645562f8bc537540a790171756574336c4f7c86`.
- Source, focused tests, Ubuntu workflow and handoff are committed. Exact-head CI pending; no success claimed.
- Inventory is read-only and keeps Conversations, Archive, Backups and any additional registered roots independent. It refuses overlapping roots and reports unmeasurable roots as unavailable, never as zero.
- Next: validate P208.27's corrected audit and the full P208.27 → P208.28 → P208.29 → P208.30 stack. Then trace all persistent writer construction sites and add root registrations only where ownership is verified. Do not centralize enforcement yet.

- P208.27 follow-up: corrected exact-head audit passed (run `51183381798`); all 24 associated workflows passed on `45438d5be8629ad1657d63a3a7d1525120c82a`. Proceed to downstream validation in dependency order; do not use old failed/cancelled runs as current status.


# P208.31 — task persistence ownership audit (23 December 2026)
- Branch: `qa/p208-31-task-persistence-ownership-audit`, stacked on P208.30 / PR #263.
- Source audit confirms two separate persistence systems: metadata-only SQLite task history under `core.paths.data("memory", "task_history.sqlite3")`, and caller-rooted JSON task/checkpoint/workdir storage via `TaskStore(root)`.
- Both have automatic record-retention behavior (500 metadata records by default; 100 finished TaskStore records plus their turns/workdirs). This is lifecycle pruning, not quota-full cleanup, but it is a product-policy gap against the requested user-controlled archive model.
- No constructor path has been guessed and no storage root registered yet. Next: trace TaskStore construction sites, then add only verified roots to the read-only inventory. Do not inject quota managers or change retention until review/export controls and retention semantics are resolved.
- Source audit only; no tests run. See `handoff/P208.31-task-persistence-ownership-audit.md`.

- Follow-up path trace found the production desktop roots: `app/memory/tasks` for TaskStore, `app/reports` for generated reports, and sibling SQLite file `data("memory", "task_history.sqlite3")` for task-history metadata. Next patch should add safe single-file inventory support (including SQLite sidecars) before registering that DB; do not register the entire memory parent.

# P208.32 — safe single-file inventory (23 December 2026)
- Branch: `qa/p208-32-safe-single-file-inventory`, stacked on P208.31 / PR #265.
- Adds `kind="file"` storage roots to the read-only inventory, including SQLite database plus existing WAL/SHM/journal sidecars. Directory roots remain backward-compatible.
- Symlinks, non-regular files, unsafe parent components and orphaned sidecars fail closed as unavailable; absent file roots are distinct as not_created.
- Adds focused regressions and Ubuntu compile/test workflow. Exact-head CI pending; no local or Windows acceptance claimed.
- Next: validate P208.32, then register only verified task DB/task/report roots in the inventory and ensure no parent-child double counting. See `handoff/P208.32.md`.

- Initial exact-head Ubuntu run `51190200843` passed (compile + focused inventory regressions). The handoff evidence update changed the branch head; rerun and verify the final head before merge.

# P208.50 — assistant memory review and manual deletion
- Continue on top of qa/p208-49-assistant-memory-export only after P208.48 and P208.49 CI evidence is checked.
- Review the memory viewer's current per-fact deletion behavior against the complete on-disk schema, including session summaries and legacy entries. Make every destructive operation explicit, scoped to the selected assistant profile, and recoverable where practical.
- Add a review summary before bulk/manual deletion, preserve unrelated categories and sessions, and test malformed files, concurrent updates, and profile isolation.
- Do not add automatic retention, silent trimming, or silent cleanup. Keep the user's storage policy: no auto-delete or overwrite when full.

# P208.51 — memory quota and storage usage controls
- Build on the validated P208.50 review/export stack only after ordered dependency integration.
- Add a user-configurable memory storage quota distinct from the runaway safety guard. Show current usage, configured quota, and remaining space per assistant profile and in aggregate where measurable.
- Warn before the quota is reached; never auto-delete, silently trim, or overwrite when full.
- At capacity, present a review workflow that lets the user inspect and manually select specific facts/session summaries for deletion or export. Preserve explicit confirmation and conflict checks.
- Cover quota persistence, boundary conditions, profile isolation, corrupted registry/storage, and no-data-loss behavior with tests.


# P208.51 — per-assistant memory quota (implemented; validation pending)
- Branch: `qa/p208-51-assistant-memory-quota`, stacked on P208.50 / PR #286.
- Independent configurable quota per assistant profile; default 10 MiB, warning at 85%.
- Memory viewer displays measured usage, total quota, remaining capacity and warning/full state; quota can be edited in MB.
- Fact updates and session-summary writes are gated by a reservation for net file growth. Over-quota growth is refused without deleting, trimming or overwriting existing memory.
- Lowering a quota does not alter stored data; explicit manual reductions remain allowed to recover capacity.
- Seventeen focused tests and inherited workflow integration added. Exact-head CI pending.

# P208.52 — unified storage quota review
- After P208.51 exact-head CI and ordered stack validation, connect per-assistant memory usage to the broader storage review inventory without double-counting nested roots.
- Review whether quota controls should extend to task history, reports, Personas/avatar assets and conversation/archive roots; each root must have a verified owner and write-admission integration before it is presented as quota-enforced.
- Add aggregate-by-category reporting only where measurements are complete. Clearly mark usage-only roots and unavailable roots; never imply that an inventory-only root is quota protected.
- Preserve manual export/delete/move controls and no-silent-retention behavior.


# P208.52 — unified storage audit summary (implemented; validation pending)
- Branch: `qa/p208-52-unified-storage-audit-summary`, stacked on P208.51 / PR #287.
- Manage Storage uses one overlap-checked inventory across conversations, archives, backups, background tasks/reports/history, assistant profiles/Personas/avatars, and assistant memory.
- Shows a complete aggregate only if all roots are measurable; otherwise reports a partial measurement and names unavailable roots.
- Labels configured quota values separately from usage-only measurement. This does not create a shared quota or claim enforcement for usage-only roots.
- Six regression tests and inherited Ubuntu workflow integration added; exact-head CI pending.

# P208.53 — unified item-level storage review
- Extend manual review/export/delete/move affordances to the remaining supported roots only after each item type has a verified owner, safe identity, and reversible/exportable operation.
- Keep task bundles, memory facts/sessions, Personas/avatar assets, and config data on their existing domain-specific review screens where appropriate; do not add a generic delete button for unknown files.
- Ensure per-item sizes reconcile with the same inventory snapshot, and show protected/unavailable items without enabling destructive actions.


# P208.81 — end-to-end recovery review interaction validation
- Build on P208.80 only after its exact-head Ubuntu and Windows CI passes.
- Add an offscreen Qt interaction harness around the real pending-removal review dialog, covering mouse and keyboard row selection, initial disabled state, No/cancel confirmation, affirmative confirmation, stale journal rejection, successful refresh, and failure retention.
- Verify the application boot path and Conversations initialization using temporary config/data roots; never touch a developer's real profile or archive data in tests.
- Keep cleanup unavailable when archive identity evidence is incomplete or descriptor-safe recursive deletion is unsupported.
- Do not merge stacked PRs into main without explicit approval.


# P208.88 — approval-gated read-only file and folder access
- Branch: `qa/p208-88-safe-file-read-folder-list`, stacked on P208.87 / PR #330.
- Added a dedicated read-only adapter for bounded regular-file reads (1 MiB) and folder listings (500 entries). It uses the process-frozen runtime assistant ID, exact-resource broker approvals, home-directory confinement, traversal/symlink/reparse rejection, and pre/post I/O identity checks.
- No writes, deletes, moves, copies, execution, browser navigation or phone-app launches are exposed.
- Important platform boundary: the portable Python layer cannot guarantee handle-pinned no-follow file and directory access on Windows. Actual Windows reads/listings therefore fail closed until a native Win32 handle backend is implemented. Do not remove this guard to make tests pass.
- Ubuntu/Windows CI workflow and focused regression tests added. First CI run failed: inherited P208.86 test dependency PyQt6 was absent on Ubuntu, and Windows 8.3 temporary-path aliases failed the root comparison. Corrected workflow to install PyQt6/offscreen Qt and adapter to expand Windows long paths with GetLongPathNameW without resolving reparse points. A further hardening pass now opens every POSIX directory component relative to a pinned parent descriptor with O_NOFOLLOW, reads files relative to pinned parent descriptors, and enumerates folders from pinned directory descriptors; added a child-symlink-not-followed regression. Exact latest-head CI pending; no local test run claimed.
- Next: implement and test the native Windows handle backend; then wire trusted UI/action entry points with end-to-end approve/deny/cancel/timeout/revoke and concurrent-assistant isolation tests. Keep all mutation operations out of scope.
- See `handoff/P208.88-safe-file-read-folder-list.md`.
