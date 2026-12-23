# BATMAN 1.0 — Import verification

Date: 2026-12-16. Repository: clawahmed-web/Batman-1.0, main. Verified source snapshot: b8bb72b5347be3c4566038d7c092e19029f863a9.

- Remote recursive Git tree not truncated: all 35 expected paths match original Git blob SHA-1; no missing or mismatched entries. handoff/020.md additionally matches original blob 23fa00611c8d035014aab3e75081457aa3289add.
- Original release SHA-256 manifest checked locally (4/4 pass); all 4 ZIPs passed unzip -t. Remote blobs match the original byte-identical archives. No live API keys imported.
- Local regression rerun on the original byte-identical source: 12/12 bridge tests, 5/5 avatar tests, 29/29 P001–020 tests. Avatar initially failed test discovery due to missing Windows LOCALAPPDATA on Linux, then passed with temporary LOCALAPPDATA. No source modifications. Tests are synthetic/mocked, not actual Windows GUI or live provider acceptance.
- Existing code and ZIPs are restored. This is not a complete vendored upstream MARK LVIII checkout. Upstream install still required; retain attribution/license. Windows installation, rollback, model tool routing, live services and natural-language integration are not yet verified. No P021 or subsequent development undertaken.

## Original local Git history
The original six commits are listed for provenance. Git bundle verified locally with git bundle verify; bundle SHA-256: 47353b25f9848c517f6d4472779c8b2d1b8f3820fc9ae726e8bd1751bd4da41f. The remote history reconstructs the imported contents and does not preserve these exact commit IDs. The bundle is not on GitHub; original package remains separately available. No force push or history replacement performed.

| Commit | Description |
|---|---|
| a98bad09b275f60c39eb67c73a9b5b9bee03a88d | Initialize independent BATMAN 1.0 project |
| f908c2c98ee6fe30460932224ac12f344ca40acb | Archive original installer |
| 4d7195e32f29b3e72ba3650e638f8f5cfebbab2a | Archive API bridge |
| 0d704833c7bd2366710cb71b44b87a0581ff4efb | Archive Avatar Manager |
| 0fde378df4803d37915bf2a95c343de695de1c9e | Archive P001–020 |
| e680dbb715332a18cfb97df103a97b91220014da | Document handoff and naming requirements |

## Reviewer
Use CONTENTS_CHECKLIST.md as the canonical file-level manifest. Compare remote git tree to listed paths and hashes, verify Windows acceptance separately. Next planned batch remains 021–040.


## P208 continuation verification — 2026-12-23

P208 branch `qa/p208-explicit-local-session-store`, PR #228. Corrected inherited test commit `88b66626457e338b66f9a7653fe2e92a66ef7951` passed run 51370461392 on Ubuntu and Windows: compileall and 54 session/persistence regression tests, repeated three times per platform. P202's profile-scoped delete source assertion now tolerates multiline formatting; P206's AST comprehension now references the bound class variable. No runtime source changed in this repair. Exact blob hashes are in the P208 section of `CONTENTS_CHECKLIST.md`.

## P208.1 continuation verification — 2026-12-23

- Active branch `qa/p208-1-session-store-validation`, Draft PR #230 stacked on P208 / PR #228.
- Corrected test/code commit `37fa50b6541abe1ed9a50d3c4373c448c5b48a9c` passed P208.1 workflow run 51370642818 on Ubuntu and Windows: compileall and 59 tests repeated three times per platform.
- The inherited P208 workflow run 51370644095 also passed on both platforms.
- P202 whitespace assertion and P206 AST comprehension repairs were carried forward from P208; the initial failures remain in history and are documented in `handoff/P208-inherited-test-repair.md`.
- Exact source/workflow/handoff blob hashes are recorded in the P208.1 section of `CONTENTS_CHECKLIST.md`.
