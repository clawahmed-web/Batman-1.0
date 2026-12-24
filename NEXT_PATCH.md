# Current patch — P208.93

Branch: `qa/p208-93-store-path-trust-coordination`, stacked on P208.92 / PR #335. Rejects symlink/non-regular grant-store entries, reads from a validated file descriptor, and shares a process-local lock between independent manager instances using the same normalized store path. Adds directory/symlink rejection tests, independent-manager concurrency tests, and a Ubuntu/Windows workflow. Exact-head CI pending; do not claim P208.93 validated until both jobs pass.

P208.92 validation is green on corrected exact head `ac8924c8b3415b79dc014128671b4844719962ed`: push run 51519000339 and PR run 51519007290 both passed Ubuntu and Windows. PR #335 remains Draft and stacked on PR #334.

## Explicit limits
- P208.93 coordinates threads and manager instances in one process only; cross-process races remain unresolved.
- Windows checks reparse-point attributes but does not yet use native handle-level reparse-point pinning. Do not claim race-proof Windows parity.
- Keep Windows filesystem read/list adapter fail-closed.
- Do not merge PRs independently of their parent chain.

## Next patch — P208.94
Review store parent-directory trust/permissions, native Windows handle-based store opening, and portable cross-process coordination options. Implement only after POSIX and Windows semantics are specified and tested.
