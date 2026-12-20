null

---

# Verified mainline update — P103 merged / P104 in progress (20 December 2026)
- P103 PR #93 merged as `8365c92885989549680230aa154bf32388089bfd`.
- Exact-head workflow `50642498139` passed on Ubuntu and Windows. The real runtime race suite and P030 permission tests each ran three times per platform.
- P103 enforces a single winner between approval and revocation, cleans completed request mappings, and does not forcibly interrupt approved/running work.
- P104 branch `qa/p104-queued-consent-requests` replaces global pending-request rejection with a bounded FIFO consent queue.
- Each request keeps its own recipient, scope, in-memory payload callback, request ID and consent decision. Only the visible request can be approved; queued requests can be cancelled independently.
- The queue expires stale requests fail-closed and caps pending requests at 32. No task content is persisted and queueing never grants permission.
- P104 additionally closes the shutdown race: requests are not shown until runtime tracking is registered; closing a runtime revokes its visible and queued approvals, while an approval that already won is not forcibly interrupted.
- P104 exact-head Ubuntu/Windows CI is pending. No merge or owner-device acceptance is claimed.
