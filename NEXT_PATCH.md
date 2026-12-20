# BATMAN 1.0 — current mainline status (20 December 2026)

Runtime main is at `034371b23c9bbff97ee25b1e583e2dc82957f165`.

## Latest merged work
- P082 — selected-accessory bounds overlay: PR #60, merge `7640b393`.
- P083 — transient accessory transform/anchor preview: PR #63, merge `33566af9`.
- P084 — restore persisted transforms on selection change: PR #65, merge `2809f686`.
- P085 — explicit discard of unsaved preview: PR #66, merge `8f1136c5`.
- P086 — saved/unsaved mapping-state indicator: PR #67, merge `21be5de9`.
- P087 — reset save-state after attach/removal: PR #69, merge `ed750564`.
- P088 — reset transform controls after removal: PR #70, merge `034371b2`.

## P088 verification
The dedicated workflow run `50622034869` passed on exact PR head `bd7a95ae545c2a7c623771f7154351b5934f0f62`. Both Ubuntu and Windows jobs passed three repetitions of `tests-js/avatar_accessory_preview_ui.test.mjs`.

## Accessory editor behavior in main
- Accessory attachment is restricted to catalog-approved assets matching the exact VRM model hash.
- Transform and anchor edits are transient until explicit APPLY / SAVE POSITION.
- Selection changes and DISCARD restore persisted mappings.
- The UI distinguishes MAPPING SAVED from UNSAVED PREVIEW.
- Removing an attached accessory clears the transform controls and leaves the mapping state indicator saved.
- Bounds overlay is opt-in and limited to the selected accessory. Fit diagnostics are heuristic bounds comparisons, not collision detection or guaranteed fit.

## Acceptance boundaries
- P088 is implemented, CI-verified on Ubuntu and Windows, and merged.
- No owner-device visual acceptance is claimed.
- CI phone-audio/WebSocket checks do not establish physical Android-to-Windows pairing, microphone, speaker, or real-device acceptance.
- Profile/persona changes remain restart-to-apply; do not claim live desktop profile switching or multiple interactive desktop sessions.
- A CI packaging launch is not a substitute for owner testing on the actual Windows PC.

## Next
- P089 scope must be selected after reviewing current mainline behavior and tests; do not infer completion from patch numbering.
- Keep implementation, CI verification, merge, and owner-device acceptance as separate statuses.
- Before owner-device readiness, run the packaged build on the owner's Windows PC and test Android pairing/audio with explicit permissions.
- Four-hour focused delivery model remains a planning target, not a claim of continuous unattended execution.
