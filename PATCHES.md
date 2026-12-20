null

## P104 — queued independent consent requests (candidate)
- Replaces the single-pending-request rejection with a FIFO queue, capped at 32.
- Only the visible request can be approved. A queued request may be cancelled independently by its owning runtime.
- Resolving the active request promotes the next unexpired request. Expired queued requests are denied and their task callbacks are cancelled.
- Adds tests for independent approvals, queued cancellation, promotion, expiry and overflow.
- Dedicated Ubuntu/Windows workflow repeats P030, P031, P032, P034 board and P103 runtime regressions three times.
- Runtime shutdown now denies every still-pending request owned by that runtime, including queued requests; approved/running work is not forcibly interrupted. Consent UI waits until the runtime has registered its request ID before displaying a prompt.
- Branch: `qa/p104-queued-consent-requests`; do not merge until exact-head CI passes.
