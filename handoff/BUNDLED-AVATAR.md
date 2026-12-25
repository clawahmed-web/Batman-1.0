# Bundled Avatar Studio (no P-number; not a numbered patch)

Owner decision, 26 December 2026 01:08: "it should be inside the program, so nothing
extra gets installed - make it standard in the program." The Avatar Studio must open
from inside BATMAN with no `INSTALL CREATOR` step and no separate 136 MB download.

This takes no P-number on purpose. P174 (PR #189) is the queued next patch and P175+
are already claimed by open PRs, so numbering this would collide.

## What changed

- `app/core/avatar_creator_installer.py`
  - `bundled_root()` resolves `vendor/avatar_creator` beside the app (`core.paths.app_dir()`).
  - `_verified(root)` is the single marker check: `install.json` with the pinned
    `pack_version`, `upstream_sha` and `archive_sha256`, plus `web/editor/index.html`
    and `web/assets/index.json`.
  - `installed_copy()`, `bundled_available()`, `active_root()`; `is_installed()` is
    true for either, and an explicitly installed copy still wins over the bundled one.
  - `editor_entrypoint()` follows `active_root()`, so the loopback server serves
    whichever copy is active without further change.
- `app/gui/avatar_creator.py`
  - `_refresh()` reports "Avatar Studio is included in this build. Nothing to download
    or install." when the bundled copy is the active one. The install button was
    already hidden whenever `is_installed()` is true, so it disappears on its own.
  - The intro line no longer says "Install the optional local creator".
- `windows_alpha/build.py`
  - `bundle_avatar_pack()` copies `dist/avatar_creator` into `vendor/avatar_creator`
    in the package, and `REQUIRED` now lists the bundled marker, LICENSE and editor
    entrypoint, so a package built without the pack fails instead of shipping broken.
- `.github/workflows/standalone-windows.yml`
  - New step reads the three pinned constants from the installer source, downloads
    that exact release asset, verifies SHA-256 against the pinned value, expands it to
    `dist/avatar_creator` and writes the `install.json` marker.

## Cost

- Package grows by the pack: 136 MB compressed (158 MB unpacked). The portable ZIP goes
  from about 473 MB to about 610 MB.
- Windows build time grows by the download plus expansion, roughly 1-2 minutes.
- Runtime gains: no network access at all for the creator, and no second install step.
- Signing, self-update and the launcher are unchanged; the pack is ordinary data
  inside the same folder, and updates replace the folder as they already do.

## Deliberately unchanged

- A source checkout with no `vendor/avatar_creator` keeps the existing explicit
  download path, so development and CI source runs still work.
- No pack content is committed to Git: it is fetched at build time from the pinned
  release asset and verified by checksum, so the repository does not grow by 136 MB.

## Evidence

- `python3 -m unittest tests.test_bundled_avatar_studio` -> 8 tests OK.
- `PYTHONPATH=app python3 -m unittest tests.test_avatar_creator_installer
  tests.test_avatar_creator_dialog tests.test_avatar_creator_server
  tests.test_avatar_model_store tests.test_avatar_creator_pack
  tests.test_bundled_avatar_studio` -> 51 tests OK.
- Offscreen capture of the dialog with a stand-in bundled pack: the install button is
  not visible, the five remaining buttons reflow, and the status reads "Avatar Studio
  is included in this build. Nothing to download or install."
- Windows packaging and the real 136 MB fetch are verified by the A03 workflow on this
  branch; a package built here cannot be produced on Linux.

## Limitations

- The packaged build is proven by CI packaging plus the existing A03 launch checks.
  A real Windows launch of a bundled build has not been observed yet.
- The editor itself is still the vendored upstream web editor; this change removes the
  install step, not the editor's own limitations.

## Rollback

Revert the commit. Nothing on `main` changes until the PR is merged; no data or
previous build is touched, and an installed pack copy is still honoured.

## Everything open (owner decision 26 December 01:12)

The studio must open with every tool available: no install gate, no "pick an assistant
first", no "import a VRM first".

- The assistant selector is already in the dialog, so switching assistants happens in
  place without leaving it.
- `PREVIEW VRM` is enabled with no VRM and opens the local creator instead of refusing.
- `USE AS MAIN AVATAR` is enabled wherever the bundled WebEngine exists; with no VRM it
  says which assistant has none and opens the creator.
- `window._show_full_body_avatar` no longer raises "Install Avatar Studio and import a
  VRM first": it opens the studio for that assistant.
- The only greyed control left is `REMOVE VRM`, and only when there is no VRM to remove.
  That is a state, not an install or setup gate.

Evidence: `tests.test_bundled_avatar_studio` 9/9 OK including a real offscreen dialog
that checks every tool's enabled state with no VRM; the five existing avatar test
modules plus this one -> 52/52 OK. Screenshot: every button visible, install gone.
