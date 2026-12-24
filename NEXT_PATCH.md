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
