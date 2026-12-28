# BATMAN 1.0 — Avatar Creator Pack licensing

The optional full-body avatar editor is sourced from the pinned upstream project
[ffunch/vrm-avatar-maker](https://github.com/ffunch/vrm-avatar-maker), commit
`1435345c66da752e0e7a3b6cbae2c09bb1766c98`.

- Editor/source code: MIT License, copyright Flemming Funch. The pack preserves the upstream `LICENSE`.
- Avatar body, skin, clothing, hair and accessory assets: CC0 public-domain MakeHuman community assets via MPFB 2. The pack preserves the upstream `ASSETS.md` credits and asset-license audit.
- Three.js, three-vrm, meshoptimizer, MediaPipe Tasks Vision and other vendored components retain their own license files inside `web/vendor/`; do not remove or replace those notices.
- The editor is static and browser-local. The upstream project states that avatar photos are processed locally and not uploaded; BATMAN does not send avatar content to a third-party server.
- The avatar creator is an optional extra and is not part of the base BATMAN installer; the base system works without it.
- BATMAN downloads the pack only when the user chooses to install the optional avatar creator. The exact upstream commit is pinned; no moving `main` branch is used.

This pack is no longer an optional download. Since `feat/bundled-avatar-studio` the
pinned pack ships inside the package at `vendor/avatar_creator`, so it is part of the
base BATMAN build and adds approximately 158 MB of uncompressed web assets and vendor
libraries. A source checkout with no `vendor/avatar_creator` keeps the older explicit
download path, and an explicitly installed copy still wins over the bundled one. See
`handoff/BUNDLED-AVATAR.md`.

## Assets committed to this repository

The Avatar Studio page draws a body that is committed to the repository rather than
read from the pack, under `app/dashboard/static/avatar/`. These files are not covered
by the pack's own `ASSETS.md`, which travels with the downloaded pack and therefore
cannot describe what is in Git. Each entry records where the file came from.

| File | Size | Origin and licence |
| --- | --- | --- |
| `avatar_real.glb` | 24.9 MB | One CC0 MakeHuman/MPFB2 character baked into a single GLB. Added by `b5033ba8` (MPFB2 body), rebuilt by `4a69ae9e` (Draco-compressed, body sha `7a9d5a85`) and `9d4b231f` (skinned). CC0 public domain, the same asset family as the pack. |
| `skins/*.jpg` (4 files) | 91-119 KB each | Photographed MakeHuman skin maps at 1024 px, recorded in `4a69ae9e` as CC0 MakeHuman maps. |
| `draco/draco_decoder.js`, `draco/draco_decoder.wasm`, `draco/draco_wasm_wrapper.js` | 512 KB, 192 KB, 58 KB | The Draco decoder distributed with three.js. Draco is Google's open-source compression library, licensed Apache-2.0; the files carry no licence header of their own. |
| `draco/DRACOLoader.js` | 18 KB | three.js `DRACOLoader`, MIT, copyright three.js authors. |

Two consequences follow, and neither is a licence problem:

- The decoder files have no header, so the licence lives in this file. Do not delete
  this section while those files remain in the repository.
- The 24.9 MB body is committed *and* the pack is fetched at build time. The body is
  derived from the pack, so the repository carries a second copy of one asset. Moving
  it to the build step, like the pack, would shrink the repository by 24.9 MB; it is
  left as it is until the studio stops changing, because rebuilding the GLB on every
  studio round is slower than committing it.
