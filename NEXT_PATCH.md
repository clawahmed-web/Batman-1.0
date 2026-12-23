# Current patch — P208.85

Branch: `qa/p208-85-resource-permission-ui`, stacked on P208.84 / PR #326. Adds a dedicated OS-resource permission broker and accessible UI prompt, separate from P030 data-sharing consent. Ubuntu/Windows CI pending. See handoff/P208.85-resource-permission-ui.md.

# Next patch after P208.85

P208.86: add a separate Resource Permission Manager overlay for persistent OS-resource grants. Show assistant, resource type, operation and exact resource identity; provide accessible per-grant revoke controls and visible success/failure feedback. Do not mix these entries with P030 sender/recipient data-sharing grants. The overlay must remain safe when the resource store is missing, corrupt, or contains stale/invalid profile IDs; never overwrite a corrupt store or infer grants. Add real Qt offscreen tests, keyboard/screen-reader labels, and Ubuntu/Windows CI. Then P208.87 should integrate file read and folder listing only, using the new broker immediately before access and revalidating canonical paths at execution time. Defer writes/deletes, links and phone-app launch until separate patches with per-action tests. No unrestricted computer control. Keep the Autonomous Self-Development Engine blocked until the full interface is complete and explicitly accepted.

