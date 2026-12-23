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


## P208.80 branch continuation verification — 2026-12-23

- Current branch: `qa/p208-80-recovery-review-readiness`; Draft PR #316 stacked on P208.79 / #315.
- Validated implementation/workflow commit: `bc94fe33a78b4f447b7461e2fce4a67e8a37e2a3`. Subsequent commit `d79e9372c670bcb758edf7762ec445a275afed86` updates only the exact file-hash manifest.
- Run 51368369281 passed on Ubuntu and Windows. The workflow runs P208.80, P208.79, P208.71, P208.77, P208.10, P208.68, P208.69, P208.76, P208.75 and P208.74; all ten suites passed on both platforms (65 tests per platform). Windows skips one capability-dependent test in P208.77 and one in P208.76; safe evidence retention remains tested.
- The prior branch overlap with P208.79 was resolved by restoring the exact parent version of `test_p208_69_removal_transition_failures.py`; the P208.80 workflow now explicitly runs that suite. PR #316 is mergeable. No force-push or merge was performed.
- This verification does not imply native Windows desktop acceptance or installer validation.
