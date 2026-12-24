# Current patch — P208.95

Branch: `qa/p208-95-lock-lifecycle-parent-trust`, stacked on P208.94 / PR #337. Adds parent-directory validation, POSIX owner/mode checks, private single-link lock-file validation, and tests for lock failure, parent symlink rejection, and OS lock release after process termination.

## P208.94 validated
Exact-head commit `17666e8f8a329eac39293b67ae092bfe6511dcbc` passed both Push run 51536909493 and PR run 51536916268 on Ubuntu and Windows. Each workflow ran 2 P208.94 tests (spawned-process concurrent grant preservation and symlink lock rejection), 4 P208.93 tests, 4 P208.92 tests, 15 P208.84 policy tests, 6 P208.86 UI tests, and 4 P208.91 broker tests. No tests were skipped in the P208.94 test module. PR #337 remains Draft and unmerged.

## P208.95 validation status
An initial CI snapshot passed the four P208.95 lifecycle tests on both platforms, but Windows P208.94 concurrent-process regression failed with PermissionError in one worker. The combined workflow step masked it; the workflow was corrected to separate the suites and preserve worker tracebacks. Latest-head rerun remains pending.

## P208.95 scope and limits
- POSIX parent must be owned by the current effective user and not group/world writable.
- POSIX lock file must be user-owned, mode-private, regular, and have one hard link.
- Windows parent reparse points are rejected; Windows ACL ownership/permissions are not verified by this patch.
- Path-based checks do not pin a parent directory against hostile concurrent replacement.
- Network filesystem locking semantics remain unsupported/unverified.
- Lock errors fail closed. No resource mutations and no Windows file access are added.

