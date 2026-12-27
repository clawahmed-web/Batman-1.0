# Avatar Studio: live studio rounds (no P-number; not a numbered patch)

The Avatar Studio was bundled into the build by `feat/bundled-avatar-studio`
(PR #342). These rounds turn the studio from an embedded page into a working
avatar editor. They carry no P-number for the same reason the bundle does not:
P174 and the claimed P175+ sequence own those numbers, and colliding with a
queued patch would break the merge order in `NEXT_PATCH.md`.

Branches: `feat/avatar-studio-live` (PR #343, rounds 1-3) and
`feat/studio-camera-views` (PR #344, round 4). Each branch contains the one
before it, so PR #344 contains all four rounds and the bundle underneath them.

## Round 1 - the studio shows the avatar instead of a form

- `app/dashboard/static/avatar_studio.html` renders the avatar with three.js
  inside the dialog: orbit, zoom, and a live preview that updates as a control
  moves.
- The hologram view is one click away; photoreal is the default because the
  owner asked for a realistic avatar, not a hologram, on first open.
- `app/gui/avatar_creator.py` loads the page through the existing loopback
  server, so nothing is fetched from a third-party origin.
- `windows_alpha/build.py` ships the page in the Alpha package.

## Round 2 - a real body and real controls

- The body is one CC0 MakeHuman/MPFB2 character baked into a single GLB
  (`app/dashboard/static/avatar/avatar_real.glb`).
- 28 morph targets, four outfits, per-part sliders, and the pack's own
  photographed MakeHuman skin maps (1024 px) instead of one tinted flat colour.
- Three-point lighting (key, fill, rim), ACES tone mapping, PCF shadows and a
  `ShadowMaterial` floor, so the figure is lit rather than pasted on a
  background.

## Round 3 - size and framing

- The body is Draco-compressed to 24.8 MB with the decoder shipped beside it,
  and the camera frames the measured figure instead of a guessed box.

## Round 4 - camera views and profile controls

- Face, upper-body and full-body camera buttons, framing each view on the
  measured box rather than a fixed distance.
- Hologram fog fix; softer hair cutout; wet eye highlight; a working eye-colour
  control.
- Profile save / reset / copy with an unsaved-changes marker, and a height
  control that scales the whole figure rather than stretching it.
- Skinned CC0 body (body sha `7a9d5a85`) with a relaxed idle pose.

## Evidence

- PR #342, #343 and #344 each ran their full Ubuntu and Windows matrix on the
  exact head; every required check passed, with no failures or pending checks.
  The Windows job builds the portable package, so the studio page and its assets
  are inside the package that CI produced, not only in the source tree.
- `tests/test_bundled_avatar_studio.py`, `test_avatar_studio_body.py`,
  `test_avatar_detail_persistence.py` and `test_avatar_detail_sliders_ui.py`
  cover the bundle marker, the body and skin wiring, slider persistence and the
  profile controls.

## Limitations

- The studio renders through QtWebEngine and needs a working GL context. CI runs
  it headless; owner-device visual acceptance of the rendered figure, the
  hologram and the camera views is **not** claimed from CI.
- Browser/WebGL/VRM acceptance remains a separate deferred gate, as the project
  rules require.
- The 24.9 MB body is committed to the repository as well as being derivable
  from the pack; see `AVATAR_CREATOR_LICENSES.md` for why it stays committed
  while the studio is still changing.
- No P-number, so this work is not part of the P174-P180 merge order and must
  not be counted as one of those patches.

## Rollback

Revert the merge of PR #344 to drop round 4, then #343 for rounds 1-3, then
#342 for the bundle. Each branch is independent of `main` history before it, so
a plain revert of the merge commit restores the previous state without touching
P174 or any other patch.
