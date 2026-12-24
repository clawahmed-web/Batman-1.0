# Current patch — P208.92

Branch: `qa/p208-92-atomic-grant-store`, stacked on P208.91 / PR #334. Hardens persistent OS-resource grant writes with a unique same-directory temp file, POSIX 0600 permissions, file flush + fsync before atomic replacement, best-effort directory fsync, and cleanup on failure. Tests cover atomic-replace failure preserving the prior store, flush failure, temp cleanup, POSIX file mode, and concurrent same-manager grants/revokes. Push run 51518097218 and PR run 51518111208 both passed Ubuntu; Windows exposed a test-only mismatch between short and long canonical temp-path spellings in the concurrency assertion. The test now canonicalizes expected identities using Path.resolve(strict=False), matching the manager contract. Await exact-head Ubuntu/Windows rerun; do not claim P208.92 validated until both pass. Cross-process locking is explicitly not claimed. See handoff/P208.92-atomic-resource-grant-store.md.

# Next patch after P208.92

P208.93: review cross-process coordination and store-path trust boundaries. Add focused tests for symlink/non-regular store files and multiple independent manager instances. First determine and document the lost-update risk across independent managers; do not implement platform locking until POSIX and Windows semantics are reviewed. Preserve default-deny behavior and Windows filesystem fail-closed boundary.

