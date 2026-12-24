# Current patch — P208.96

Branch: `qa/p208-96-bounded-store-lock-wait`, stacked on P208.95 / PR #338. Adds bounded cross-process lock acquisition for the persistent resource grant store.

## P208.95 validated
Exact-head Push run 51538192089 passed on Ubuntu and Windows for commit `d4ff6826b8e2f0067211e34bc2ffdfd668a8070d`.
- Ubuntu: 6 P208.95 lifecycle tests; 2 P208.94 tests; 4 P208.93 tests; 4 P208.92 tests; 15 P208.84 policy tests; 6 P208.86 UI tests; 4 P208.91 broker tests. All passed.
- Windows: 6 P208.95 tests (3 POSIX-specific tests correctly skipped); 2 P208.94 tests; 4 P208.93 tests; 4 P208.92 tests; 15 P208.84 policy tests; 6 P208.86 UI tests; 4 P208.91 broker tests. All applicable tests passed.
- PR #338 remains Draft and unmerged. Its older PR-triggered run 51538103472 had a Windows P208.94 failure on an earlier commit; the exact-head Push run above is the authoritative final validation for P208.95.

## P208.96 implementation
- OS-level sidecar locking now uses non-blocking acquisition and a bounded wait.
- Default timeout: 5 seconds; configurable per manager, constrained to 0–300 seconds.
- POSIX uses `flock(LOCK_EX | LOCK_NB)`; Windows uses `msvcrt.LK_NBLCK`.
- Contention is retried in short intervals; unrelated I/O errors fail immediately.
- One-time approvals are consumed locally without waiting for the persistent store lock.
- Timeout fails closed with a clear error; no persistent grant is written.
- Added spawned-process contention, bounded-time, recovery-after-release, zero-timeout, invalid-configuration and one-time-approval isolation tests.
- Every regression suite has its own CI step so a later successful suite cannot mask an earlier failure.

## P208.96 limits
- This patch bounds waiting for the local OS lock; it does not certify network filesystem semantics.
- Timeout does not cancel or terminate another process.
- Windows ACL validation and native handle-level reparse pinning remain out of scope.
- No new resource capabilities, mutation rights, or Windows file access are introduced.

Exact-head P208.96 CI passed on Ubuntu and Windows for commit `fd2ea2213003c3b22d120b0b1631fd7a6494bced` (run 51539042922). Each P208.96–P208.91 test group passed; Windows correctly skipped three POSIX-only metadata tests in P208.95.
