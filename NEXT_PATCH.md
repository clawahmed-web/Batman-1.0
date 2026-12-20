# BATMAN 1.0 — current status (20 December 2026)

Runtime main: `3ce34d0053896b088806a3d57457f179affe2717`.

## Latest Persona milestones
- P089 — persistent user-owned Persona library/API: PR #72, merged. Atomic persistence, bounded records, collision-safe IDs and fail-closed corruption handling.
- P090 — Qt Persona Library manager: PR #74, merged. Browse, create, edit, delete with confirmation, and use a saved Persona from assistant creation/customization.
- P091 — built-in preset copy/import and live search: PR #75, merged. Built-in presets remain immutable; importing creates an editable draft.
- P092 — unsaved Persona edit protection: PR #77, merge `cffdf86b59740741300d7b5b726c4ee3da41bd3a`. SAVE / DISCARD / CANCEL protects switching, new drafts, preset import, delete, use and close.
- P093 — Persona assignment source clarity: PR #78, merge `47c52cb9b61f3dba472b49263d55b73a4549c3d8`. Source labels distinguish saved library, built-in preset copy and custom text.
- P094 — persistent Persona references in assistant profiles: PR #80, merge `fa4c6059f613dc9e32c40bb093441e65db58eabf`. Workflow `50626624610`: Ubuntu and Windows passed; focused P094 and custom-profile tests ran three times per platform. Legacy text-only profiles remain loadable; missing/deleted Persona records fall back to copied instructions.
- P095 — persistent Persona assignment from Customize Assistant: PR #81, merge `3ce34d0053896b088806a3d57457f179affe2717`. Workflow `50628753353`: Ubuntu and Windows passed; P095/P094/P093/P071 suites ran three times per platform. Existing linked references load into Customize Assistant; choosing a library Persona saves its stable ID; manually editing the text detaches the reference.

## Current Persona behavior
- Persona is independent from assistant ID, avatar/VRM, voice and memory.
- Runtime resolves the current saved-library instructions by stable reference. If the library record is unavailable, copied profile instructions remain the fallback.
- Changes to assistant profile/persona continue to apply after restarting the app; do not claim live multi-session switching.
- Built-in presets are not editable in place. Users create their own saved copies.
- Editing Persona instructions manually in Customize Assistant intentionally clears the library reference; choosing a saved library Persona attaches/replaces it.

## Acceptance boundaries
- P089–P095 are implemented, CI-verified on Ubuntu and Windows, and merged.
- CI Qt tests do not establish visual acceptance on the owner's Windows PC.
- No owner-device visual acceptance, physical Android pairing/audio acceptance, or packaged-build acceptance is claimed.
- Keep implementation, CI verification, merge, and owner-device acceptance as separate statuses.

## Next
- P096: improve linked Persona lifecycle visibility in Customize Assistant, including the saved Persona's human-readable name and a clear unlink action with safe fallback behavior.
- Preserve Persona/avatar/voice/profile identity/memory separation.
- The four-hour focused delivery model is a planning target for active workdays, not a claim of continuous unattended execution.

---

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
