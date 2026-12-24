# Current patch — P208.94

Branch: `qa/p208-94-cross-process-store-lock`, stacked on P208.93 / PR #336. Adds a stable `<store>.lock` sidecar. POSIX uses `fcntl.flock`; Windows uses `msvcrt.locking`. Persistent store transactions acquire both the process-local RLock and OS lock. One-time approvals remain process-local. Tests cover concurrent spawned processes and fail-closed symlink lock-file handling. Exact-head Ubuntu/Windows CI pending.

P208.93 is validated: exact-head Push run 51535947481 and PR run 51535964221 passed Ubuntu and Windows. Logs confirm 4 P208.93 tests, 4 P208.92 tests, 15 P208.84 tests, 6 P208.86 UI tests, and 4 P208.91 broker tests on each platform. PR #336 remains Draft and stacked on PR #335.

## P208.94 limitations
- Lock sidecar and parent directory must be application-owned/trusted.
- Windows reparse-point checks are not claimed to be race-proof native handle pinning.
- Network filesystem lock semantics are not guaranteed.
- Persistent access must fail closed if lock acquisition fails.

## Next patch — P208.95
Audit parent-directory trust, lock-file lifecycle/permissions, local versus network filesystem semantics, lock acquisition failure, and interrupted-process release. Do not add resource mutations or enable Windows file access.
