# BATMAN 1.0 — current mainline status (20 December 2026)

Runtime main is at `fc50c987377a758521fa850cee1d757f6a4d3db1`.

## Latest merged work
- P082 — selected-accessory bounds overlay: PR #60, merge `7640b393`.
- P083 — transient accessory transform/anchor preview: PR #63, merge `33566af9`.
- P084 — restore persisted transforms on selection change: PR #65, merge `2809f686`.
- P085 — explicit discard of unsaved preview: PR #66, merge `8f1136c5`.
- P086 — saved/unsaved mapping-state indicator: PR #67, merge `21be5de9`.
- P087 — reset save-state after attach/removal: PR #69, merge `ed750564`.
- P088 — reset transform controls after removal: PR #70, merge `034371b2`.
- P089 — persistent reusable Persona storage/API: PR #72, merge `66ecf579`.
- P090 — Qt Persona Library manager and assistant editor entry points: PR #74, merge `39c1b3a3`.
- P091 — built-in preset copy/import and live library search: PR #75, merge `fc50c987`.

## Persona system status
- Eight immutable built-in preset definitions remain separate from the user-owned library.
- P089 adds persistent CRUD with bounded data, collision-safe IDs, atomic writes and fail-closed corruption handling.
- P090 adds the Qt library manager: browse, create, edit, delete with confirmation, and use a saved Persona from Create Assistant or Customize Assistant.
- P091 adds editable copies of built-in presets with source-preset provenance, plus live case-insensitive search.
- Applying a saved Persona copies instruction text only. It does not change avatar assets, voice, assistant ID or memory. Existing assistant changes follow restart-to-apply behavior.
- P090 verification: workflow `50625060578`, exact head `01e89db038e6cfefbae30df3cfab1213a745dbaf`; four tests passed three times on Ubuntu and Windows.
- P091 verification: workflow `50625203295`, exact head `e824462370b4346296ef1f1c5c104f28507736ea`; two tests passed three times on Ubuntu and Windows.

## Accessory editor status
- Catalog-approved assets are bound to the exact VRM model hash.
- Transform and anchor edits are transient until explicit APPLY / SAVE POSITION.
- Selection changes and DISCARD restore persisted mappings.
- The UI distinguishes MAPPING SAVED from UNSAVED PREVIEW.
- Removing an attached accessory clears transform controls and returns mapping state to saved.
- Bounds overlay is opt-in; fit diagnostics are heuristic, not collision detection or guaranteed fit.

## Acceptance boundaries
- P088–P091 are implemented, CI-verified on Ubuntu and Windows, and merged.
- Qt offscreen tests do not establish visual acceptance on the owner's Windows PC.
- CI phone-audio/WebSocket checks do not establish physical Android-to-Windows pairing, microphone, speaker, or real-device acceptance.
- Profile/persona changes remain restart-to-apply; do not claim live desktop profile switching or multiple interactive desktop sessions.
- CI packaging is not a substitute for owner testing on the actual Windows PC.

## Next
- P092: improve Persona assignment clarity and safety: show the currently selected assistant Persona in the library flow, make unsaved edits explicit, and ensure canceling library selection cannot mutate the assistant editor. Add Qt tests for cancel/apply boundaries and persisted update behavior.
- Preserve Persona/Avatar/voice/profile identity/memory separation.
- Keep implementation, CI verification, merge, and owner-device acceptance as separate statuses.
- Four-hour focused delivery model remains a planning target, not a claim of continuous unattended execution.
