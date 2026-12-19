# BATMAN 1.0 — Avatar Creator Pack licensing

The optional full-body avatar editor is sourced from the pinned upstream project
[ffunch/vrm-avatar-maker](https://github.com/ffunch/vrm-avatar-maker), commit
`1435345c66da752e0e7a3b6cbae2c09bb1766c98`.

- Editor/source code: MIT License, copyright Flemming Funch. The pack preserves the upstream `LICENSE`.
- Avatar body, skin, clothing, hair and accessory assets: CC0 public-domain MakeHuman community assets via MPFB 2. The pack preserves the upstream `ASSETS.md` credits and asset-license audit.
- Three.js, three-vrm, meshoptimizer, MediaPipe Tasks Vision and other vendored components retain their own license files inside `web/vendor/`; do not remove or replace those notices.
- The editor is static and browser-local. The upstream project states that avatar photos are processed locally and not uploaded; BATMAN does not send avatar content to a third-party server.
- BATMAN downloads the pack only when the user chooses to install the optional avatar creator. The exact upstream commit is pinned; no moving `main` branch is used.

This pack is optional and is not part of the base BATMAN installer. It adds approximately 158 MB of uncompressed web assets and vendor libraries; the final compressed release size is measured by CI.
