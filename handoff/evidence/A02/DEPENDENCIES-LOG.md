# Dependency pin changes

## 2026-12-27 — pycparser pin correction and Argon2id

- `pycparser==3.12` → `pycparser==3.11`. Version 3.12 does not exist on PyPI (highest
  published is 3.11), so every resolution that pulls pycparser failed with
  `ResolutionImpossible`. The pin was impossible, not a choice.
- Added `argon2-cffi==25.1.0` and `argon2-cffi-bindings==26.2.0` for Argon2id password
  hashing, per the owner's decision at 13:36 on 27 December 2026 (memory 64 MB,
  iterations 3, parallelism 4 as starting parameters, stored alongside the hash).
- The previous file is kept at `old/handoff/evidence/A02/dependencies.txt`.
- Verified: `pip install --dry-run -c handoff/evidence/A02/dependencies.txt argon2-cffi==25.1.0`
  resolves to argon2-cffi 25.1.0, argon2-cffi-bindings 26.2.0, cffi 2.1.1, pycparser 3.11.
- No other line in the file changed.
