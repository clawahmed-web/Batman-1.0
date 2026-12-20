# BATMAN 1.0 — current mainline status (20 December 2026)

Runtime main is at `66ecf579fc150ea313f512c3ec9498ee0dc99d28`.

## Latest merged work
- P082 — selected-accessory bounds overlay: PR #60, merge `7640b393`.
- P083 — transient accessory transform/anchor preview: PR #63, merge `33566af9`.
- P084 — restore persisted transforms on selection change: PR #65, merge `2809f686`.
- P085 — explicit discard of unsaved preview: PR #66, merge `8f1136c5`.
- P086 — saved/unsaved mapping-state indicator: PR #67, merge `21be5de9`.
- P087 — reset save-state after attach/removal: PR #69, merge `ed750564`.
- P088 — reset transform controls after removal: PR #70, merge `034371b2`.
- P089 — persistent reusable persona storage/API: PR #72, merge `66ecf579`.

## P089 verification
Dedicated workflow run `50624588631` passed on exact PR head `a7780da256262d43bb0424492349262168f6fad7`. Ubuntu and Windows both passed the nine focused persona-library tests three times each, plus Python compileall.

## Persona system status
- Eight built-in editable persona presets remain a separate immutable catalog.
- Assistant profiles retain their own stable identity and persona text.
- P089 adds a separate persistent library of user-saved personas, including optional source-preset provenance.
- Saved persona records do not contain avatar or assistant-profile fields.
- The Qt library manager and applying a saved persona to a selected assistant are not yet wired; P089 is storage/API only.

## Accessory editor status
- Catalog-approved assets are bound to the exact VRM model hash.
- Transform and anchor edits are transient until explicit APPLY / SAVE POSITION.
- Selection changes and DISCARD restore persisted mappings.
- The UI distinguishes MAPPING SAVED from UNSAVED PREVIEW.
- Removing an attached accessory clears transform controls and returns mapping state to saved.
- Bounds overlay is opt-in; fit diagnostics are heuristic, not collision detection or guaranteed fit.

## Acceptance boundaries
- P088 and P089 are implemented, CI-verified on Ubuntu and Windows, and merged.
- No owner-device visual acceptance is claimed.
- CI phone-audio/WebSocket checks do not establish physical Android-to-Windows pairing, microphone, speaker, or real-device acceptance.
- Profile/persona changes remain restart-to-apply; do not claim live desktop profile switching or multiple interactive desktop sessions.
- CI packaging is not a substitute for owner testing on the actual Windows PC.

## Next
- P090 should wire the saved persona library into the Qt UI: browse/search, create/edit/delete, copy a built-in preset into the library, and apply a saved persona to the selected assistant with explicit confirmation and restart-to-apply messaging.
- Preserve separation between Persona and Avatar. Applying a persona must not mutate avatar model, voice, profile ID, or profile memory.
- Add Qt behavior tests and Windows/Linux CI before merge.
- Keep implementation, CI verification, merge, and owner-device acceptance as separate statuses.
- Four-hour focused delivery model remains a planning target, not a claim of continuous unattended execution.
