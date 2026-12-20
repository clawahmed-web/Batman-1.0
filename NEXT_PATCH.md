# BATMAN 1.0 — current mainline status (20 December 2026)

Runtime main is at `21be5de96e9572dc8f4d8c5916c8ec08064738ec`. This status was reconciled after P086 merged.

## Latest merged work
- P082 — selected-accessory bounds overlay: PR #60, merge `7640b393`.
- P083 — transient accessory transform/anchor preview: PR #63, merge `33566af9`.
- Documentation reconciliation through P083: PR #64, merge `57d75fef`.
- P084 — restore persisted accessory transforms on selection change: PR #65, merge `2809f686`.
- P085 — explicit discard of unsaved accessory preview: PR #66, merge `8f1136c5`.
- P086 — saved/unsaved mapping-state indicator: PR #67, merge `21be5de9`.

## P086 verification
The dedicated GitHub Actions workflow ran against PR head `2b59d6c34fe939ea077ba38bfc877b3fa9c61e9a`. Both Ubuntu and Windows jobs passed; the focused accessory preview, attachment and mapping test files were run three times on each platform. This verifies the CI test suite, not visual acceptance on the owner's PC.

## Accessory editor behavior now in main
- Accessory attachment remains restricted to catalog-approved assets matching the exact VRM model hash.
- Transform and anchor edits can be previewed transiently; explicit APPLY / SAVE POSITION persists them.
- Selection changes and DISCARD restore the persisted mapping.
- The UI reports MAPPING SAVED or UNSAVED PREVIEW.
- Bounds overlay is opt-in and limited to the selected accessory. Fit diagnostics are heuristic bounds comparisons, not collision detection or guaranteed fit.

## Acceptance boundaries
- P086 is implemented, CI-verified on Ubuntu and Windows, and merged.
- No owner-device visual acceptance is claimed.
- CI phone-audio/WebSocket checks do not establish physical Android-to-Windows pairing, microphone, speaker, or real-device acceptance.
- Profile/persona changes remain restart-to-apply; do not claim live desktop profile switching or multiple interactive desktop sessions.
- A CI packaging launch is not a substitute for the owner testing the build on the actual Windows PC.

## Next
- Select P087 only after reviewing current mainline behavior and tests.
- Keep implementation, CI verification, merge, and owner-device acceptance as separate statuses.
- Before owner-device readiness, run the packaged build on the owner's Windows PC and test Android pairing/audio with explicit permissions.

