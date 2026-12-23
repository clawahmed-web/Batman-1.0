## P208.87 trusted assistant identity context — 23 December 2026

- Active branch: `qa/p208-87-trusted-action-profile-context`; Draft PR #330 stacked on P208.86 / PR #328.
- Parent head: `6e7ae558e19b8109f70f253e3343e7e02ee59326`. P208.87 branch is 12 commits ahead and zero commits behind its selected parent at the time of PR creation.
- Current code head: `03e3cc18d7d448d55de47c7013f9d6e5edb266a6`.
- Source changes: `runtime_profile_id()` validates the stable ID from the process-cached runtime profile; action and plugin dispatch now carry that ID through signature-aware context; legacy handler signatures remain compatible. Model parameters and display names are not identity authorities.
- Added eight focused tests and an Ubuntu/Windows Python 3.12 workflow covering compileall, the P208.87 suite and P208.84 policy regressions.
- GitHub Actions push run [51389751440](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51389751440) and PR run [51389806497](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51389806497) were queued at last inspection. No test success is claimed. Local tests were not run because repository clone/network access was unavailable in the working environment.
- No OS adapters are connected. P208.88 remains gated on exact-head CI and will add only brokered file read/folder listing with canonical path revalidation.
- No merge into `main`; no force-push or history rewrite. Owner-device Windows GUI acceptance remains separate.

