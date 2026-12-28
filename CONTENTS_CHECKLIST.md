## 23 December 2026 · P208.87 trusted runtime identity propagation

Branch `qa/p208-87-trusted-action-profile-context`, Draft PR #330, stacked on P208.86 / PR #328. The patch propagates the process-frozen assistant profile ID through action/plugin dispatch; no OS adapters are connected. Ten focused tests and Ubuntu/Windows Python 3.12 CI are committed. Local tests were not run; exact-head CI remains queued. This section records exact Git blob IDs, not Windows/live acceptance.

| Committed | Path | Git blob SHA-1 |
|---|---|---|
| YES | `app/core/runtime_identity.py` | `62368bb6bd56d281487c6b3d288ad9c136f5925c` |
| YES | `app/core/action_loader.py` | `c0f9fe02914c45881a4e18829ae9637cdcd0bb47` |
| YES | `app/core/plugin_loader.py` | `9c9b754d09c312d00301cf2c7cebf08898bc9c77` |
| YES | `app/main.py` | `2cda4caa6dcce6688a994026314712b8437ca413` |
| YES | `tests/test_p208_87_trusted_action_profile_context.py` | `86de3facf577f7ecb0a6cff26bc9e642f4fc0eba` |
| YES | `.github/workflows/p208-87-trusted-action-profile-context.yml` | `37a701f8fd6b1a41f21c4137fecef91137086c51` |
| YES | `handoff/P208.87-trusted-action-profile-context.md` | `20aab9ebfae6ec7569c1545de6aedc9530514994` |
| YES | `README.md` | `363d8458a1be1f0f4dbad31fa07e4ace15f4659a` |
| YES | `HANDOFF.md` | `a7f7fd16cb6384843fa053bbb715a78c03915ca2` |
| YES | `PATCHES.md` | `d2478cef3bd2f90ea0d633e2ff3464ed7ee247f8` |
| YES | `NEXT_PATCH.md` | `42211680d16a852ca628fb714d4852edc82d73ee` |
| YES | `PROJECT_STATUS.md` | `4caedd48ada9f7c8169ad83d5b9729a9b8f69b81` |
| YES | `handoff/IMPORT-VERIFICATION.md` | `f3be4f3696cfeafad43ead34428edfafbceff162` |

Implementation source head: `036a1f351ae8fbe933f70298cb3dd774bef2bd02`. Exact test-code commit `5c83ce7c75b971588026cc19a914504ce928d4ae`: push run [51396311068](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51396311068) and PR run [51396329766](https://github.com/clawahmed-web/Batman-1.0/actions/runs/51396329766) are queued; no test success is claimed. Owner-device Windows GUI acceptance remains open. See [P208.87 handoff](handoff/P208.87-trusted-action-profile-context.md).

# BATMAN 1.0 — Contents and acceptance checklist

## 18 December 2026 · A04a integration checks

[A04a](handoff/A04a.md) adds Windows provider and local Qwen3 tests. Three local runs passed 38 regression and four integration tests each. Verify Windows evidence before accepting any additional features. A04 remains open.

## 18 December 2026 · A03 Windows packaging verified

The build at 938eb10 passed 38 tests three times, three native setup launches and clean exits in [run 50257829463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50257829463). The A02 appearance check confirmed the existing animated head and three saved accents. See [A03 evidence and limits](handoff/A03.md), [file hashes](handoff/evidence/A03/verification.json), [A02 captures](handoff/A02.md) and [MARK capabilities](handoff/MARK-CAPABILITIES.md). The next outstanding checks are a clean Windows device and A04 live parity. Keep P027 and P028 separate through review. New avatar and mobile ideas remain proposals. Older entries below are historical.


Baseline: original handoff source manifest, 16 Dec 2026. Compare exact Git blob IDs, not just file names. A checked upload does not mean Windows acceptance. Root documents intentionally may differ from local baseline to reflect migration.

## Root documents
- [x] `README.md`
- [x] `AGENTS.md`
- [x] `HANDOFF.md`
- [x] `PATCHES.md`
- [x] `NEXT_PATCH.md`
- [x] `.gitignore`
- [x] `handoff/020.md`

## Source and release manifest

| Imported, exact | Path | Expected Git blob SHA-1 |
|---|---|---|
| YES | `patches/00-original-installer/Install-Mark.cmd` | `8156f0310e6dd98cb5349a05ab4864c10556eb6c` |
| YES | `patches/00-original-installer/README.txt` | `4448c75a1d0f911311dffe3f0cbe78a828ccc4b5` |
| YES | `patches/00-original-installer/install.py` | `cafc68d3afe68875f8d9c7a628b9ccde53a89955` |
| YES | `patches/01-api-bridge/Add-Bridge.cmd` | `fd7608e72ea1449da101534f65bd4fb5c7a59f59` |
| YES | `patches/01-api-bridge/Install-Mark.cmd` | `8156f0310e6dd98cb5349a05ab4864c10556eb6c` |
| YES | `patches/01-api-bridge/README.txt` | `3ce0955b39a32fb5f85714f7b218c69464ca19f5` |
| YES | `patches/01-api-bridge/TEST_REPORT.txt` | `277b32993d6f6bf63979794611998928fd4c1388` |
| YES | `patches/01-api-bridge/bridge-services.example.json` | `e2c2b20e182d447ea4453a3363507c138250a7f8` |
| YES | `patches/01-api-bridge/bridge_install.py` | `f47ab9bf6255eae3685028c5aa0516e3d372f825` |
| YES | `patches/01-api-bridge/external_api_bridge.py` | `bb0d239e7c007308700c5ffd57725aae818a2261` |
| YES | `patches/01-api-bridge/install.py` | `f5bb90ca5aed9882f88cef573f47e327f2621e70` |
| YES | `patches/01-api-bridge/test_bridge.py` | `7a5e9b18e4ac56ba5e5ea3a2a55bee4a6ea74c48` |
| YES | `patches/02-avatar-manager/Enable-3D.cmd` | `1f53fed94da663a6d5974eb56a4d97a0a20eced2` |
| YES | `patches/02-avatar-manager/Install-Avatar.cmd` | `77f3918ad29b175087bf18ee13009a01df986f92` |
| YES | `patches/02-avatar-manager/README.txt` | `b673d4453b78cab8c47e72da49abfd3589e852c9` |
| YES | `patches/02-avatar-manager/TEST_REPORT.txt` | `0e1c98f1eecb7ddf41b5c81f2e749c057accb2bc` |
| YES | `patches/02-avatar-manager/Undo-Avatar.cmd` | `947bbf1743d3ee51a5654eee203d35159662498b` |
| YES | `patches/02-avatar-manager/avatar_manager.py` | `16562681b19650370d2bfa897a0426100125fe6b` |
| YES | `patches/02-avatar-manager/install_avatar.py` | `4bcd848b68bd4fde7b6876ecbb762be139d67e34` |
| YES | `patches/02-avatar-manager/test_installer.py` | `b02188494208b7a9e92740d3bf415e78f1766529` |
| YES | `patches/P001-P020/Install-Patch.cmd` | `8b5d9009286496460cf67450aa15724badce59c1` |
| YES | `patches/P001-P020/PATCHES.md` | `25a07ffd797dd8d397c31151b45dd28adc614f10` |
| YES | `patches/P001-P020/README.txt` | `aaf4a51e21fa5c5daf281bbd1ae379074e67b83c` |
| YES | `patches/P001-P020/TEST_REPORT.txt` | `c1103c7e51383fb9c2bf8be361c93b0ccf9a53dd` |
| YES | `patches/P001-P020/Undo-Patch.cmd` | `d7d8c55affc666659915eb0060157a3879aa66cd` |
| YES | `patches/P001-P020/bridge-services.example.json` | `e2c2b20e182d447ea4453a3363507c138250a7f8` |
| YES | `patches/P001-P020/external_api_bridge.py` | `be5d07046ad1006e0a7b0e4cc3ae89923a9f3006` |
| YES | `patches/P001-P020/install_patch.py` | `6da89975672a8ee3ba65e15093b2f934aa8524ac` |
| YES | `patches/P001-P020/mark_tools.py` | `7c68e4e1888d3d8484eeee0ac9c182b96bdc83d0` |
| YES | `patches/P001-P020/test_patch.py` | `43fd751b170cab9324d564b9cbfbd06d6d49ca3b` |
| YES | `releases/Mark-LVIII-Avatar-Manager-v0.1.zip` | `2a339418dc38e9e125bcd0e5928a386edf8a2e36` |
| YES | `releases/Mark-LVIII-External-API-Bridge.zip` | `98386dac071d5f261597c1b7ce7fe2ae719991f6` |
| YES | `releases/Mark-LVIII-Patch-001-020.zip` | `e78cb6ec78497c79b09c9ad7205eff98facb5f2a` |
| YES | `releases/Mark-LVIII-Windows-Installer.zip` | `9e16023a25709081dcad16d34e0030773b170c01` |
| YES | `releases/SHA256SUMS.txt` | `e59c25cfae7009bca703008b3b23476400dac958` |

## Reviewer acceptance gate
- [x] All manifest entries exist and hashes match; no missing source, tests, installers or archives.
- [x] Verify ZIP SHA-256 using releases/SHA256SUMS.txt. Local original archives all passed; remote Git blob IDs match byte-identical local archives.
- [x] Reran suites separately against matching local source: 12 bridge, 5 avatar (temporary LOCALAPPDATA), 29 P001–020. See handoff/IMPORT-VERIFICATION.md; Windows acceptance still pending.
- [ ] Test installation and rollback on Windows without erasing configuration, API keys, memory or avatars.
- [ ] Verify /mark mkdir/create/read/list/stat, URL opening, message-export search, permission denial, bridge services and live weather.
- [ ] Verify actual GUI, provider routing and natural-language tool invocation; Wrong Entry Method root cause remains open.
- [ ] Confirm Ollama/Gemini, Whisper/Piper and avatar operation separately.
- [x] Original six-commit history is recorded in handoff/IMPORT-VERIFICATION.md; remote commits are a reconstruction, not original history. Original Git bundle verified locally, not imported.
- [ ] Windows/live integration acceptance remains open. Source import is complete; do not confuse source completeness with product acceptance. No new patches started in this migration.

## Future patch checklist (repeat in handoff/NNN.md)
- [ ] Scope and acceptance criteria; base SHA; source change; tests and actual results; known limitations; rollback; cumulative archive/hash if applicable; commit SHA; update PATCHES.md, NEXT_PATCH.md, HANDOFF.md, and this manifest. No live credentials. Never assert Windows acceptance without evidence.


## Import verification — 2026-12-16
35/35 manifest paths present and exact; original handoff/020.md also matches. Root docs intentionally reflect the migration. Original upstream full checkout is not included; these are the existing extension packages. See [import verification](handoff/IMPORT-VERIFICATION.md).

## P022 update
Profile validation implemented. Local Linux unittest discovery: 6/6 passed on each of three actual runs, including P021 regression. Windows integration pending. Next P023. Earlier P021 test claim lacked execution evidence; the current rerun supplies it.

New blobs: validation.py `88171566506e52ac89e56afcfac8d9bd96ef67a6`; test_validation.py `675d5f1aaae90428c96670006c710639ea0efff5`.

## Full application baseline
- [x] Imported and verified 152 original upstream files under app/. See UPSTREAM_MANIFEST.json for each path, Git SHA-1 and SHA-256.
- [ ] Apply and validate existing BATMAN patches against app/.
- [ ] Windows installation and live audio acceptance.


## P023 update
Profile persistence implemented; three new tests passed on each of three local Linux runs. App integration and Windows acceptance pending. Next P024. See handoff/023.md.


## P024 update — partial runtime integration
P021-P023 registry integrated into app/core and initialized at desktop startup. BATMAN portable root retains upstream config/memory layout, with a guard against the known %LOCALAPPDATA%/Mark-LVIII installation. Eight actual isolated Linux tests passed on each of three runs. The full GUI, startup hook, other legacy path consumers, installer, model routing and Windows acceptance remain untested. Historical P021-P023 test claims are not independently verified; P024 tests cover their integrated registry behavior. Next P025: active profile selection and complete path/installer audit. See handoff/024.md.


## P025 update
Active profile selection backend with stable ID and atomic persistence. Actual local Linux runs: P024+P025 14/14 three times (0.104s, 0.108s, 0.088s). P024 fixture sources verified against remote blob IDs. UI, prompt routing, full path audit and Windows acceptance pending. Next P026 profile editing. See handoff/025.md.


## P026 update
Validated profile editor and local management CLI (list, active, select, edit), with stable IDs and independent names/personas. Actual Linux tests P024–P026 20/20 on each of three runs (0.141s, 0.119s, 0.119s). CLI is for source use while desktop application is closed; desktop UI and model still use upstream assistant config and do not yet consume active selection. Next P027: unify identity readers and prompt routing, then audit installer/path consumers. Windows build pending. See handoff/026.md.


## Alpha-first priority (owner approved)
See ALPHA_ROADMAP.md. A01 clean source package builder and fixture tests (6/6 three runs); full package/Windows launch pending. Next A02 Windows CI and actual GUI smoke. P027/P028 remain unmerged until reviewed. Preserve the 200-patch scope. See handoff/A01.md.


## A02 candidate — Windows CI
Added checksum verification/extraction, actual packaged Qt desktop smoke harness and Windows workflow with three regression and three GUI runs. Local packaging fixture tests A01+A02 passed 12/12 three times (0.051s, 0.035s, 0.038s); GUI harness syntax compiled. Windows CI, full package, screenshots, model and audio acceptance pending. See handoff/A02.md. Do not proceed to A03 until Windows CI is verified.


## A02 Windows retry 1
Run 50127331607 failed at the first regression pass: 31/32 passed, test_frozen_root compared an 8.3 Windows temporary directory alias (RUNNER~1) with its resolved long path (runneradmin). The production path is intentionally resolved. Fix the fixture expectation to resolve the same path; leave the isolation guard unchanged. Compilation reached test execution; dependency installation, full package and GUI captures were skipped. No artifacts. Retry pending; A03 remains gated on Windows GUI acceptance.


## A02 accepted for source packaging and Windows GUI startup

[Windows run 50152061775](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50152061775) at 20ade5fbdfb87939481f0d032b2fc84199a67134 passed all 32 tests on three passes, the dependency check and three Qt window launches. See [A02 evidence](handoff/evidence/A02/verification.json) and [limitations](handoff/A02.md). Next is A03 portable EXE packaging. Live conversations, speech and hardware remain unverified.

## A03 portable EXE candidate

[Packaging and tests](handoff/A03.md) · [Files and hashes](handoff/A03-files.json). All 38 tests passed three times locally. Windows EXE build and three native launches are pending. Check the dedicated standalone Windows workflow before acceptance. Preserve the A02 baseline.

## A03 retry 1

Run 50256907288 built the native ZIP after 38/38 tests three times. The clean runner detected a Python command in the Windows-only PATH and stopped before launch. Give the test an empty search directory and retain all checks on the runtime DLL paths and GUI. Local regression 38/38 on three passes. Source workflow 50256907328 also passed. Await fresh Windows evidence. Revert this test change independently to undo it.

## A02 additional appearance check

See [the A02 follow-up](handoff/A02.md). Windows will check the existing LOOK and FACE controls in three colours. This only extends the capture harness and adds no avatar code. Local regressions passed 38/38 on three passes. Track A03 launch evidence separately.


## 23 December 2026 — P208.81–P208.83 continuation assets

These additions are on the active stacked development branch `qa/p208-83-parallel-assistant-conversations`, not yet merged to `main`. Compare Git blob SHA-1 values against the branch before importing. The P208.81–P208.83 patches modify tests, GitHub Actions workflows and handoff/documentation only; no production runtime files were changed, so no ZIP installer was generated.

| Verified | Path | Git blob SHA-1 |
|---|---|---|
| YES | `tests/test_p208_81_recovery_review_qt_harness.py` | `b96f1d3d931ef9f42014595730c0d9846a5c454f` |
| YES | `tests/test_p208_82_conversations_temp_root_integration.py` | `22aff985753eba0660441a125b1ca4cba672b5ba` |
| YES | `tests/test_p208_83_parallel_assistant_conversations.py` | `6f29013b67b518fe60b97301252d26a83de08160` |
| YES | `tests/test_p202_conversation_ui.py` | `31e4e226c5c4c3f852058e4a939e146efd44d49d` |
| YES | `tests/test_p206_session_capacity.py` | `64a61d779a6586073f9cd24d42379e22d5306fec` |
| YES | `tests/test_assistant_session_store.py` | `9acfe1bb71f50777123ebc3ca44ae4b6ddab935d` |
| YES | `.github/workflows/p208-81-recovery-review-qt-harness.yml` | `664090995965a6d1b56722357d56ebf750f57fda` |
| YES | `.github/workflows/p208-82-conversations-temp-root-integration.yml` | `2f37cba01e5b490e33b75af259b869fbe47ba1c0` |
| YES | `.github/workflows/p208-83-parallel-assistant-conversations.yml` | `c489d6300340ecbd5fbf04aa1cf0c00b05d3b3ff` |
| YES | `handoff/P208.81-recovery-review-qt-harness.md` | `f4986053eabf3b993b859a5294940f8d4b3f7f20` |
| YES | `handoff/P208.82-conversations-temp-root-integration.md` | `4a0357a02b360e634b4518273b126ccaf6ec9fb7` |
| YES | `handoff/P208.82-ci-correction.md` | `cfef571722f4b289b82de81828df2b3f0bbd9d0e` |
| YES | `handoff/P208.83-parallel-assistant-conversations.md` | `b7f39644c0dfa78f0d51625859a4b04d0579eb5e` |

### Exact CI evidence
- P208.81: current branch-head run 51364246973 and inherited P208.58–P208.69 run 51364246547 passed Ubuntu and Windows.
- P208.82: corrected implementation/workflow commit `5a26d5a0fb476bf781fdcae8f6c57bfac3e38094`, run 51365381640, passed Ubuntu and Windows. Missing test-only `psutil` dependency was corrected and documented.
- P208.83: conversation-window test commit `21126373f4e92bc04ff883b8e365182e1c2a3eca` plus expanded workflow commit `5f5c921bff3d8301c9e64614f709813785022d44`, run 51370784002, passed Ubuntu and Windows with 95 tests per platform including P202/P206/P208.1 inherited suites.
- CI is automated Qt/store/provider-boundary testing; full MainWindow startup, live external provider, Windows owner-device, screen-reader and end-user acceptance remain separate.

### Continuation-updated root and verification documents

| Verified | Path | Git blob SHA-1 |
|---|---|---|
| YES | `README.md` | `07c99141b2dbf31b825c9f93a404c5c8d0d2b27b` |
| YES | `HANDOFF.md` | `aca06d53e31b86d96c54fa8cd602cec7d0996c94` |
| YES | `PATCHES.md` | `f135faf659bf78e82deba177f5aef41b35ce172a` |
| YES | `NEXT_PATCH.md` | `f02918857f39c826f739e74c8304b91963f18c98` |
| YES | `PROJECT_STATUS.md` | `4c11da5a205ae571c0b2b2d001897e0855be0628` |
| YES | `handoff/IMPORT-VERIFICATION.md` | `1595fae3603bfaf9bfe43ecc0aecba470f8a0f39` |


## P208.84 exact continuation assets — 23 December 2026

Branch: `qa/p208-84-resource-capability-policy`; Draft PR #326, stacked on P208.83 / PR #320. Code/test commit `8b2bb44ce8b5a66157a6633ccc35890376db740a` passed Ubuntu/Windows run 51374861192. Later commits update documentation only.

| Verified | Path | Git blob SHA-1 |
|---|---|---|
| YES | `app/core/resource_capabilities.py` | `f38cee8379a5efc6e2fe43e4ec54361d6aa369ff` |
| YES | `tests/test_p208_84_resource_capabilities.py` | `2bcc95f1eecf0e241383cc26dadaa4f98b97187c` |
| YES | `.github/workflows/p208-84-resource-capability-policy.yml` | `21918fc2f66d63cbe1a48fefbad2bd907497d3bb` |
| YES | `handoff/P208.84-resource-capability-policy.md` | `b4f1813c35927c2421e634343061663adda79058` |
| YES | `README.md` | `09e91d4b906b13e29d5bfdf22b345eeb432c9804` |
| YES | `AGENTS.md` | `b6eca2e2bfa2cdcc6da563260dd5c7487f2b0301` |
| YES | `HANDOFF.md` | `1b0e131c56333f381df633a42c8f087e62b1a6ec` |
| YES | `PATCHES.md` | `8dede5eb9c9cfed4ca4288f800cf7b04c4c39b0a` |
| YES | `NEXT_PATCH.md` | `c00fe926afc9775511c81b9fd01e3a13c39880c9` |
| YES | `PROJECT_STATUS.md` | `135a33753bfc54def54797b83d1dec8b4a1cc32f` |

CI evidence: run 51374861192 passed compileall and 43 tests per platform (P208.84 12, P030 15, P031 6, P178 4, P197 6). Acceptance remains policy-only; no UI or OS adapter integration is claimed.


## P208.86 exact continuation assets — 23 December 2026

Branch: `qa/p208-86-resource-permission-manager`; Draft PR #328, stacked on P208.85 / PR #327. Exact tested tree commit `f1992a1087988645e5549e57cb6272d76bf7e420` includes parent reconciliation, DEVICE ACCESS/display-name UI, P030 separation regression, timer hardening, P173 and Persona/Avatar test steps; Ubuntu/Windows run 51384582994 pending. Later commits update documentation only.

| Verified | Path | Git blob SHA-1 |
|---|---|---|
| YES | `app/core/resource_capabilities.py` | `caa662ff881848649f8c11f4a131457fc03de290` |
| YES | `app/core/resource_permission_requests.py` | `387900eb59a3bb785f37436b1a4c6e528f04ba22` |
| YES | `app/gui/overlays.py` | `76115e73e7420167342efc28c5303009a81fee53` |
| YES | `app/gui/window.py` | `bd96f74f2ea5df3cc246eb7bfef72f5d6c4c52d1` |
| YES | `tests/test_p208_84_resource_capabilities.py` | `ee16430150e1e61c77f81dc189d30242cdb173c5` |
| YES | `tests/test_p208_86_resource_permission_manager.py` | `01eda7b7398dcd0e9a806b75e8d56855b0905f4b` |
| YES | `.github/workflows/p208-86-resource-permission-manager.yml` | `0c2de279f2e7160f79091ad4485ac8808721ae2a` |
| YES | `handoff/P208.86-resource-permission-manager.md` | `8b793318b45e8c306c16973bbb330bd0dbea947e` |
| YES | `handoff/IMPORT-VERIFICATION.md` | `492a368c19f31905928f01cce0d89cd1214c344a` |
| YES | `handoff/P208.43-result-share-pagination.md` | `8e1c81053add1fcd6f93ac69e5982a9378f99500` |
| YES | `handoff/P208.44-streamed-task-history-export.md` | `b7be07b9ac128b059666eb227d3855d87d84bda9` |
| YES | `handoff/P208.45-streamed-share-audit-export.md` | `9b7324174d132b75e43d8e9f0711308d9968d8d4` |
| YES | `README.md` | `5735ed43e2c3f0411477d89ab93d3fea844403b1` |
| YES | `HANDOFF.md` | `483d581c4ac50cf8e8760b808ef9bb6498fd2381` |
| YES | `PATCHES.md` | `f34c956e28580e0f1c35d1983ee6349162b640f7` |
| YES | `NEXT_PATCH.md` | `cec8c2c9b897b224087d9fb758e98f021194345f` |
| YES | `PROJECT_STATUS.md` | `6f63038d496fd293bd84efddebc281ded6a3363d` |

Mainline reconciliation: three P208.43–P208.45 handoff files were copied from main; no merge/force-push. Main remains 12 commits ahead of the shared merge base; see IMPORT-VERIFICATION.md.

| YES | `app/core/resource_permission_requests.py` | `76aa17140b34744479d63626af9302356d80b3c6` |
| YES | `tests/test_p208_85_resource_permission_requests.py` | `be949360f14d254b11c2c74a0978badac822294e` |
## P208 inherited P202/P206 test repair — 23 December 2026

Active branch: `qa/p208-explicit-local-session-store`, PR #228. These are test and handoff assets only; no runtime code changed in this repair.

| Verified | Path | Git blob SHA-1 |
|---|---|---|
| YES | `tests/test_p202_conversation_ui.py` | `be1ccd9011d3cf422365e9df3e7208657bb4c4ba` |
| YES | `tests/test_p206_session_capacity.py` | `51dd20da55c01a13e05b710ac5ad18d0ca89e4ed` |
| YES | `handoff/P208-inherited-test-repair.md` | `09f5d0e523824e9f86d412cc4fa23fb63e187445` |

CI run 51370461392 passed compileall and the 54-test session/persistence regression suite three times on Ubuntu and Windows. The initial failing runs 51073209860 and 51075197629 are retained as historical evidence; the failures were a whitespace-sensitive source assertion and an AST test variable typo.
## P208.80 exact continuation assets — 23 December 2026

Active branch: `qa/p208-80-recovery-review-readiness`, child of P208.79 / PR #315. P208.80 is not merged to main. Git blob hashes below identify the exact current branch assets after parent reconciliation and the passing cross-platform CI run 51368369281.

| Verified | Path | Git blob SHA-1 |
|---|---|---|
| YES | `app/gui/window.py` | `cce4c04b8ec3d40bc8fafd9974a51119ad7d9cba` |
| YES | `tests/test_p208_69_removal_transition_failures.py` | `5f702ee108159c174b1547eaeb9dfd525887b194` |
| YES | `tests/test_p208_80_recovery_review_readiness.py` | `4c174bac80efa98e18ee8be734aa43122450f5cf` |
| YES | `.github/workflows/p208-80-recovery-review-readiness.yml` | `07bd4b563ff93ef38619a9ecaa570770ae07b9db` |
| YES | `handoff/P208.80-recovery-review-readiness.md` | `dafd26021309df15727146ba1163ba38424d93c8` |
| YES | `HANDOFF.md` | `34c808e581933af5c8508d1c8917756c7ffca5a6` |
| YES | `NEXT_PATCH.md` | `cd372cfe8d92f171db1096ee7e2ee7b886f80fbd` |
| YES | `PATCHES.md` | `5f4c05e63ff852025e06b3e4d6a064cd64e1f378` |
| YES | `PROJECT_STATUS.md` | `41b5d98da2ea06496d5f618db40c14d5989144d4` |

Validation: run 51368369281 passed Ubuntu and Windows, including P208.69 transition-failure tests now explicitly invoked by the P208.80 workflow. Windows capability-dependent skips are documented in the P208.80 handoff. No merge or force-push was performed.

| Verified | Path | Git blob SHA-1 |
|---|---|---|
| YES | `handoff/IMPORT-VERIFICATION.md` | `79b2d0833f25fefcb57a15e066a6de5dd24ee07d` |
