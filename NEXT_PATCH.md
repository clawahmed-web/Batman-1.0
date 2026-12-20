# Current mainline — P082 merged (20 December 2026)

- `main`: `7640b393670fd0be9801a758467ba2ecbe875e2d`.
- PR #60 / P082 is merged. Linux and Windows accessory regression suites passed ×3 on its tested head.
- P077–P082 merged status and capability limits are reconciled in `PATCHES.md` and `HANDOFF.md` on branch `docs/reconcile-p077-p082-mainline`.
- PR #61 (four-hour delivery operating model) remains open and separate from runtime work.
- **Next implementation: P083 — not started.** The current accessory pipeline supports rigid GLB attachments with explicit model/profile/hash mapping, transform controls, heuristic fit diagnostics and selected-only bounds. It does not support skinned-mesh retargeting or collision detection.
- P083 scope must be selected from inspected current source/UI behavior; do not infer acceptance from patch numbering. Require focused Linux and Windows tests on the latest PR head before merge.
- Owner-device visual acceptance remains outstanding. No new BATMAN UI change is being claimed by this documentation reconciliation.

---

# BATMAN P082 — in review (20 December 2026)

- P080 merged: `195927ac9b992216dc0c17bb51ee8843fe54ede5`.
- P081 merged: `3df3601b276c22b01d3bc97a566c2a25d531d45c`; its Linux and Windows accessory regression suites passed three repetitions each.
- P082 corrects the overlay to show bounds for the current selection only; selection changes clear stale helpers and refresh the selected accessory.
- P082 PR and CI pending. Require Linux and Windows success before merging.
- Branch: `qa/p082-selected-accessory-overlay`.

# BATMAN P081 — in review (20 December 2026)

- P080 PR #58 merged to main as `195927ac9b992216dc0c17bb51ee8843fe54ede5`; Linux and Windows CI both passed, with the accessory suite repeated three times on each platform.
- P081 adds an opt-in world-space bounds overlay for the selected accessory, refreshed during animation and disposed on removal.
- P081 does not claim collision detection or guaranteed visual fit. PR and CI are pending.
- Branch: `qa/p081-accessory-bounds-overlay`. Require Linux and Windows success before merging.

# Current mainline status — 19 December 2026

Runtime code head at this reconciliation: `1af5edf4af58045b10bd6a438278eaee1171f0d5` (P070). This documentation update does not change runtime code.

## Merged patches
- P052 — actual Qwen3 4B acceptance: PR #40, merge `d41fc84d`.
- P064 — aspect-aware VRM camera fit: PR #37, merge `ad33c228`.
- P065 — accurate per-profile memory disclosure: PR #39, merge `18e640e4`.
- P066 — per-assistant Gemini Live voice preferences: PR #41, merge `557e7f5f`.
- P067 — persona editing in Customize: PR #42, merge `d853d59f`.
- P068 — include profile voice store in source/portable Windows packages: PR #43, merge `652fa4be`.
- P069 — cross-assistant concurrent delegation and memory-isolation acceptance: PR #45, merge `44cf088f`.
- P070 — multi-recipient task panel acceptance: PR #46, merge `1af5edf4`.

## Final mainline CI gates — all passed
- A02 Source Alpha: [run 50526179561](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50526179561) — success. Three regression passes, source package, three fresh installs and three actual desktop UI launches.
- A03 Portable Alpha: [run 50526179571](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50526179571) — success. Portable x64 bundle, checksums and three clean launches with normal exit.
- A04 integration and actual local Qwen3: [run 50524993837](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50524993837) — success. Provider/audio/memory/approval/plugin fixtures and authenticated phone-audio WebSocket tests passed three times; actual local `qwen3:4b` passed all nine prompts across three trials. Ollama cloud was disabled.
- P069 cross-assistant concurrency tests passed; EDITH and FRIDAY ran simultaneously on separate workers, with profile-specific memory markers kept isolated.
- P070 actual Qt task-panel test passed three times: a pending EDITH task and a pending FRIDAY task remained separately visible while each awaited its own approval.
- P066/P067 actual Qt captures passed; each assistant's Gemini Live voice and persona can be customized independently. Persona and profile changes remain restart-to-apply.
- P068 fixed the clean-install failure caused by the omitted `app/core/profile_voice_store.py` packaging entry. Both source and portable packages now include the module.

## Product boundaries
- Concurrent delegated tasks across different assistants are supported and tested; each task remains behind its own P030 consent gate.
- Full live desktop profile switching and multiple interactive desktop sessions are not enabled. Profile/persona changes apply after restart.
- P066 voice selection applies to Gemini Live prebuilt voices. Local-model TTS remains provider-dependent.
- Phone-audio WebSocket CI is not a physical Android-to-Windows device test. Owner-device microphone, speaker, pairing and real-world acceptance remain outstanding.

## Next
- Runtime CI gates A02/A03/A04 are green on main.
- Before calling the product owner-device ready, run the packaged build on the actual Windows PC and test Android phone pairing/audio with explicit permissions.
- Choose P071 scope after that acceptance: custom profile lifecycle or mobile companion integration. Do not enable live profile switching until session and memory isolation are separately designed and tested.

The historical entries below are retained for audit. Their earlier “in progress” states are superseded by this current status.



## P027–P030 current-main status — 19 December 2026

- The old P027/P028 candidate commits are historical and 88 commits behind current main; do not cherry-pick them. Their runtime identity, six-profile selector, restart boundary and profile-scoped memory are already present in main.
- P029 routes memory reads, writes, search, forget and session summaries to separate profile stores. Legacy shared memory is copied non-destructively to JARVIS only; other assistants start isolated. Tests in `tests/test_p029.py` cover these paths and reject invalid profile IDs.
- The selector is intentionally next-startup only. Live switching and simultaneous multi-assistant sessions are not enabled.
- P065 corrects two stale UI strings that still claimed memory was shared and adds an actual Qt capture assertion for the separate-memory explanation. Require Linux regression ×3 and actual GUI capture ×3.

## 19 December 2026 · A04 Qwen provider retry

The first A04 Qwen3 run timed out on its Arabic prompt after the English prompt passed (HTTP read timeout at 180 seconds); this is a test failure, not a passing model result. `checks/qwen.py` now records transient read timeouts and retries each affected prompt once with a 240-second request timeout; the Ollama CI job timeout is 45 minutes. Validation runs [50464930916](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464930916) and [50464935656](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464935656) are in progress. Do not mark A04 accepted until a full Qwen3 run passes. The A04b protocol suite already passed four tests three times in run 50464607097; A02/A03 Windows Alpha and portable clean-launch checks passed in runs 50464453424 and 50464453372.

## 19 December 2026 · A04b Windows protocol validation

A04b now has corrected PCM16 byte fixtures and asserts WebSocket close codes (4001 for an invalid token; 1003 for invalid frames). Windows run [50464607097](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464607097): integration job passed 99 provider assertions on each of three runs, four phone-dashboard tests on each of three runs, and four parity fixtures on each of three runs. Evidence artifact: [BATMAN-A04-fixtures](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464607097/artifacts/17300491560). A02 source Alpha run [50464453424](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464453424) passed; A03 portable build and three clean launches run [50464453372](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464453372) passed. The A04 local Qwen3 provider job in run 50464607097 is still running; A04 remains open until it finishes. Physical Android-to-Windows pairing, live microphone, interruption and disconnect cleanup still require owner-device testing. Automated protocol tests are not hardware acceptance.

## 19 December 2026 · A04b CI repair in progress

The latest A04b protocol-test update exposed a test-environment issue: the broad A02/A03 unittest discovery imports the FastAPI dashboard test even in the dependency-free source-test stage. The dashboard test now skips only when TestClient is unavailable, while the A04 Windows integration workflow explicitly runs that test after installing app requirements. Validation runs are pending; do not mark A04b accepted until the new A04/A02 checks pass. Physical Android-to-Windows pairing, text command, live microphone, interruption and disconnect cleanup still require owner-device acceptance. The previous A04 Ollama job also hit a transient provider ReadTimeout on its Arabic prompt; a failed-job rerun is in progress.

# BATMAN next steps and historical patch plans

## 18 December 2026 · A04a integration checks

[A04a](handoff/A04a.md) adds Windows provider and local Qwen3 tests. Three local runs passed 38 regression and four integration tests each. Verify Windows evidence before accepting any additional features. A04 remains open.

## 18 December 2026 · A03 Windows packaging verified

The build at 938eb10 passed 38 tests three times, three native setup launches and clean exits in [run 50257829463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50257829463). The A02 appearance check confirmed the existing animated head and three saved accents. See [A03 evidence and limits](handoff/A03.md), [file hashes](handoff/evidence/A03/verification.json), [A02 captures](handoff/A02.md) and [MARK capabilities](handoff/MARK-CAPABILITIES.md). The next outstanding checks are a clean Windows device and A04 live parity. P027/P028 functionality is now integrated in current main; the old candidate commits are historical and must not be cherry-picked. New avatar and mobile ideas remain proposals. Older entries below are historical.

## Future review · Explicit content

طلب مؤجّل من صاحب المشروع. عند مراجعة نماذج المحادثة، نختبر أيها يتيح أوسع نطاق فعلي للمحتوى الصريح بين البالغين بالتراضي. نستخدم تجربة صاحب المشروع مع Grok وتطبيقات مشابهة كمرجع للمقارنة، ونشمل نماذج مفتوحة الأوزان تعمل محليًا.

نقارن نفس الطلبات بالمصري والإنجليزي على النموذج الحالي والبدائل، ونسجّل حالات الرفض وجودة الرد والخصوصية والأداء على جهازه. نحدّد مصدر أي قيد في التطبيق أو النموذج أو الخدمة، ونختار وقتها أوسع خيار عملي من غير إضافة قيود غير ضرورية داخل BATMAN. تظل صلاحيات التحكم بالجهاز منفصلة عن إعدادات المحادثة.

هذه ملاحظة للمستقبل فقط. تظل إعدادات النموذج الحالي وترتيب مراحل Alpha كما هي.

## Earlier plan for patches 021–040


First verify the 001–020 package and ask for Windows evidence only if needed; do not restart. Implement a shared-model multi-assistant engine with JARVIS, EDITH, FRIDAY, ULTRON, VISION and KAREN. Support stable profile IDs, custom display/spoken names, persona prompts, independent profile settings and selectable active assistant. Keep separate conversation contexts; do not claim concurrent agents until tested. Save each patch and test evidence in a separate commit; update handoff. Provide a cumulative installer and undo path. Custom wake-word detection is separate from changing a name; validate support before claiming it works.

## Import verification (2026-12-16)
35/35 original files verified plus handoff/020.md; 46 local regression tests pass. Check CONTENTS_CHECKLIST.md and handoff/IMPORT-VERIFICATION.md. Resolve outstanding Windows/live acceptance separately; do not assert completion without evidence. No P021 code has been started yet.


## P021 update
Stable identity module implemented; local tests 3/3 on three runs. Windows integration pending. Next P022. See handoff/021.md.

## P022 update
Profile validation implemented. Local Linux unittest discovery: 6/6 passed on each of three actual runs, including P021 regression. Windows integration pending. Next P023. Earlier P021 test claim lacked execution evidence; the current rerun supplies it.


## P023 update
Profile persistence implemented; three new tests passed on each of three local Linux runs. App integration and Windows acceptance pending. Next P024. See handoff/023.md.


## P024 update — partial runtime integration
P021-P023 registry integrated into app/core and initialized at desktop startup. BATMAN portable root retains upstream config/memory layout, with a guard against the known %LOCALAPPDATA%/Mark-LVIII installation. Eight actual isolated Linux tests passed on each of three runs. The full GUI, startup hook, other legacy path consumers, installer, model routing and Windows acceptance remain untested. Historical P021-P023 test claims are not independently verified; P024 tests cover their integrated registry behavior. Next P025: active profile selection and complete path/installer audit. See handoff/024.md.


## P025 update
Active profile selection backend with stable ID and atomic persistence. Actual local Linux runs: P024+P025 14/14 three times (0.104s, 0.108s, 0.088s). P024 fixture sources verified against remote blob IDs. UI, prompt routing, full path audit and Windows acceptance pending. Next P026 profile editing. See handoff/025.md.


## P026 update
Validated profile editor and local management CLI (list, active, select, edit), with stable IDs and independent names/personas. Actual Linux tests P024–P026 20/20 on each of three runs (0.141s, 0.119s, 0.119s). CLI is for source use while desktop application is closed; desktop UI and model still use upstream assistant config and do not yet consume active selection. Next P027: unify identity readers and prompt routing, then audit installer/path consumers. Windows build pending. See handoff/026.md.


## Alpha-first priority (owner approved)
See ALPHA_ROADMAP.md. A01 clean source package builder and fixture tests (6/6 three runs); full package/Windows launch pending. Next A02 Windows CI and actual GUI smoke. P027/P028 functionality is integrated in current main; old candidate branches are stale and must not be cherry-picked. Preserve the 200-patch scope. See handoff/A01.md.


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


## A04a — Windows fixture and real local-model verification

GitHub Actions run [50329315257](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50329315257) completed successfully on Windows. Integration job: 99/99 fixture assertions passed on each of three separate executions (297 assertions total); same installed Windows dependencies used. This is automated fixture coverage, not physical microphone, speaker, phone or laptop testing. Ollama job fetched and verified portable Ollama, ran the app provider against actual local Qwen3 weights with cloud disabled, and passed three English, three Arabic and three context-retention prompts. Replies: English `42`, Arabic `القاهرة`, context `LIME-27`. Per-run response times ranged approximately 33–155 seconds; owner's RTX 3050 performance remains unmeasured. Artifacts: `BATMAN-A04-fixtures` and `BATMAN-A04-Qwen`. This proves the provider can converse with local Qwen3 in Windows CI; it does not establish production quality, speech input/output, unrestricted content behavior or full MARK parity. Next: A04b live voice and phone dashboard acceptance, then the full-body avatar. User wants a Joi-like full-body humanoid with editable body, clothes and appearance; a rendered hologram effect on a display is separate from physical hologram hardware.


## A04b — phone audio protocol hardening
Run the Windows A04 workflow; require all dashboard tests to pass. Then request a real Android phone + Windows laptop acceptance pass for pairing, text command, live mic, interruption, and disconnect cleanup. Continue only after evidence is recorded.


## 19 December 2026 · A04 Qwen3 result and next execution point

- PASS: [run 50464935656](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464935656), both `integration` and `ollama` jobs successful. Three trials each passed English (42), Arabic (القاهرة), and context retention (LIME-27): 9/9 model assertions.
- FAIL retained: [run 50464930916](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50464930916), Arabic model answer `قاهرة` failed exact semantic expectation in all three trials after timeout retries. Do not erase this failure from history.
- A04 automated provider gate is satisfied by the successful run. Physical phone/microphone acceptance is still open.
- Execution resumes at P027: reapply the runtime identity and branding candidate to latest main, then P028 selector. The candidate commits are based on stale commit `147e126dbf1fa5212db64a7c70b5013eaa6e9c87`; no direct merge/cherry-pick. P028 must continue to state that memory is shared until isolation is implemented.


## 19 December 2026 · P027/P028 CI passed; next is P029

- PR [#1](https://github.com/clawahmed-web/Batman-1.0/pull/1) contains P027 runtime identity/branding and P028 six-profile header selector.
- Both CI runs passed: [50467659864](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467659864) and [50467664982](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467664982). Each run passed 44 regression tests three times and three actual Qt GUI captures. The four A04 phone-dashboard tests are intentionally skipped in this separate regression suite and remain covered by the A04 Windows workflow.
- Screenshot artifact: [BATMAN-P028-real-Qt-screenshots](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50467659864/artifacts/17300794372).
- P027/P028 do not isolate memory or orchestrate multiple agents. Shared memory is disclosed in the UI.
- Next P029: audit all memory read/write, search, summarization and prompt-injection call sites. Implement per-profile memory namespaces with a backward-compatible default namespace, explicit migration, no destructive moves, and regression tests for cross-profile leakage. Do not begin live assistant switching until memory isolation is complete.


## 19 December 2026 · P029 passed; next P030

- PR [#2](https://github.com/clawahmed-web/Batman-1.0/pull/2) isolates memory by stable profile ID, preserving the legacy shared file and copying it only into JARVIS's namespace without deleting the original.
- [Run 50468115388](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468115388) passed compile, 49 tests in each of three executions (45 passed + 4 A04-specific skips each), and three real Qt window captures. Artifact: [screenshots](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468115388/artifacts/17301024314).
- First run [50468041961](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50468041961) failed only because the test searched an underscored key without applying the existing underscore-to-space normalization. Fixture corrected; production search behavior unchanged.
- Next P030: build the permission/consent layer. Default each cross-assistant share to one explicit approval; allow optional persistent grant only for a named assistant and named scopes (memory, task, file, conversation context); provide revocation and audit. Never grant file/device access merely because memory sharing was allowed. Private adult-fantasy conversation data is never covered by a persistent grant and requires per-share confirmation.


## 19 December 2026 · P030 validated; next P031

- PR [#3](https://github.com/clawahmed-web/Batman-1.0/pull/3) implements the human consent surface and persistent grant manager.
- Default approval is per operation. ALWAYS ALLOW is tied to exact sender→recipient→scope. Revocation is available. adult_fantasy cannot receive persistent permission. No UI fails closed.
- [Run 50469532976](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469532976) passed 58 tests × 3 (54 pass + 4 A04-specific skips each) and three actual Qt captures. Artifact [BATMAN-P030-consent-and-profile-UI](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469532976/artifacts/17302276668).
- Next P031: implement Agent Communication Hub for assistant-to-assistant memory/task/file/context transfers. Every transfer must call request_share before reading/transmitting payload; no bypass around consent. Preserve exact sender/recipient/scope checks and adult-fantasy once-only rule. Do not enable background or automatic sharing.


## P030 final acceptance

[Run 50469942176](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176) passed Linux regression (58 tests × 3), Windows profile-memory/permission regression (14 tests × 3), and three actual Qt captures. Artifact: [BATMAN-P030-consent-and-profile-UI](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176/artifacts/17303150220). P030 is ready to merge. Next P031: implement the Agent Communication Hub and require request_share for every memory/task/file/context transfer.


## 19 December 2026 · P030 merged; P031 implementation in CI

- P030 merged to main as `677d9e04783a9b888021fcb222d3f98bc2195aa0` after run [50469942176](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50469942176) passed Linux regression, Windows memory/permission tests, and actual Qt UI captures.
- P031 branch: `qa/p031-agent-communication-hub`. Adds the in-memory profile-keyed AgentHub and mandatory P030 consent gate for message, task, memory and file transfer scopes. Payloads are JSON-safe, capped at 64 KiB, snapshotted before approval, and not persisted. Recipient is checked again after approval.
- Six P031 tests cover consent routing, scope mapping, missing recipient, unregister-before-approval, invalid/oversized payloads and payload snapshot integrity.
- CI workflow: `.github/workflows/batman-p031-agent-hub.yml` (complete Linux suite ×3; Windows P029/P030/P031 security suites ×3). Do not accept P031 until both jobs pass.
- Limit: no built-in assistant handlers are registered yet; simultaneous task execution, model dispatch and full orchestration remain future patches. Continue with P032 after acceptance: wire trusted assistant runtime adapters to the hub, then test isolation and concurrent task lifecycle.


## 19 December 2026 · P031 accepted; P032 next

- P031 merged to main: `7ace3034ee9e577f883ffecf5eebe5d76905bd81`.
- CI [run 50470252463](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50470252463) passed Linux 64-test regression × 3 (four intentional A04 skips per run) and Windows P029/P030/P031 security tests (20 tests × 3).
- AgentHub now routes message/task/memory/file transfer through P030 consent; payload snapshots are bounded, in-memory and revalidated before delivery.
- P032: add bounded concurrent task scheduling and explicit per-assistant task lifecycle/cancellation. Preserve per-operation approval; no silent background transfer. Do not claim production model adapters until connected to the actual provider runtime.


## 19 December 2026 · P032 implementation candidate

- Branch: `qa/p032-agent-task-runtime`.
- Added bounded concurrent task runtime (1–16 workers; configurable outstanding queue up to 256), per-task IDs/status/Future, explicit profile handler registration and shutdown behavior.
- All tasks flow through P031 AgentHub and P030 approval; denied tasks fail with PermissionError. Concurrent work runs only after each transfer is approved or covered by an exact existing grant.
- Four tests cover approval lifecycle, two simultaneous approved tasks, queue bound/denial, and shutdown.
- CI: `.github/workflows/batman-p032-agent-runtime.yml` (full Linux suite ×3; P029–P032 security/runtime suites ×3 on Windows). Do not accept until both jobs pass.
- Limitation: not connected to the desktop live provider session; built-in assistants still need trusted provider adapters. P033 should implement those adapters and connect real profile-specific prompt/context to the provider without sharing conversation history.


## 19 December 2026 · P032 accepted; P033 next

- P032 merged to main as `25304f70e9d56563a7bf14f15588a8b88d9668ff`.
- Final CI [run 50470576849](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50470576849): Linux 69 tests × 3 (four intentional A04 skips per pass); Windows P029/P030/P031/P032 suites 25 tests × 3. Both jobs passed.
- Runtime supports bounded concurrent tasks, task IDs/status/Futures, queue caps, and pending-task resolution on shutdown. Cross-profile task transfer still goes through explicit P030 consent.
- P033: inspect provider contract and integrate trusted per-profile model adapters with distinct conversation histories, using actual configured provider capabilities. Keep the active desktop assistant unchanged unless an explicit UI selection is made; do not claim live profile switching until implemented and tested.


## P033 candidate — provider-backed assistant dispatch

Branch: `qa/p033-agent-provider-dispatch`. Candidate implementation is in `app/core/assistant_dispatch.py`, with six tests and a dedicated Linux/Windows CI workflow. Review the diff and wait for both CI jobs before merging. P034 should connect the dispatcher to an explicit desktop delegation UI and surface task status/results without bypassing P030 consent or P032 limits.


## 19 December 2026 · P033 merged; P034 candidate

P033 is merged to main as `60b65e58517cc7e03a230b28e752ea2a04019f75`. Both PR-head workflows passed: P033 provider/runtime checks [50476481585](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476481585) and the P027–P030 Qt UI regression [50476481630](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50476481630).

P034 candidate branch: `qa/p034-desktop-agent-task-panel`. The header now exposes ASSISTANT TASKS; the panel selects a recipient, accepts a bounded text task, and shows approval/running/completed/denied state plus the result. It lazily initializes the configured provider dispatcher and binds task approval to the existing human permission banner. All submissions still flow through P030 consent and P032 bounded execution. Task history is capped at 100 entries.

CI is pending. Require the full Linux regression ×3 and Windows task-board, dispatch, and Qt panel smoke tests ×3 before merging.

Next after P034: P035 should harden task lifecycle controls (explicit cancellation, retry rules, and stale-task cleanup) without bypassing consent or exceeding P032 queue bounds.


## 19 December 2026 · P034 merged; P035 candidate

P034 merged to main as `d1808ddf0db2776e8c772ebe3fbdbbb01efb7535`. Both validation workflows passed:
- [P034 Linux/Windows task panel checks — 50497637070](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497637070)
- [P027–P030 actual UI + Windows permissions + regression — 50497637098](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497637098)

P035 branch: `qa/p035-task-lifecycle-controls-main`. Adds cancellation of pending approval only, retry for terminal failed/denied/cancelled tasks using a fresh consent flow, and stale terminal-history cleanup. Running tasks are not force-killed. Desktop panel exposes CANCEL PENDING and RETRY FAILED.

CI is pending. Require the complete Linux suite ×3 and Windows lifecycle/dispatch/UI suites ×3 before merging.

Next after P035: P036 should add persistent, privacy-safe task history and recovery semantics with explicit retention controls; never persist raw conversation or task payloads by default.


## 19 December 2026 · P035 accepted; P036 candidate

P035 merged to main as `4c4fd0b6c03107d390b72cce636fdd49adec1184`. Its Linux regression and Windows task lifecycle/board/UI/dispatch tests passed three times in [50497997235](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50497997235). Companion P034, P031, P032 and P027–P030 workflows also passed.

P036 branch: `qa/p036-private-task-history-main`.
- Persistent SQLite metadata only: opaque task ID, sender/recipient profile IDs, status, timestamps.
- Never persist task text, prompts, provider output, conversation content, credentials, or keys.
- Recover incomplete records as `interrupted` at application startup.
- Explicit retention selection and clear-history action in the desktop task panel.
- Bounded store (default 500 records) and tests for recovery, pruning, capacity, clearing and privacy boundary.

Require the full Linux suite ×3 and focused Windows P036 suite ×3 before merging.

Next after P036: P037 should add a user-visible recovery view for interrupted tasks, with an explicit manual re-submit action that always obtains fresh P030 consent. Never automatically replay tasks after restart.


## 19 December 2026 · P036 accepted; P037 candidate

P036 PR [#9](https://github.com/clawahmed-web/Batman-1.0/pull/9) merged to main as `6f51f56c8fb256ddcd01dce7e6aac2991fe30a66`. P036 Linux regression and Windows history tests passed; companion task panel, lifecycle and UI/security workflows also passed.

P037 branch: `qa/p037-interrupted-task-recovery-main`.
- Display interrupted metadata records after restart.
- Add an explicit RESUBMIT INTERRUPTED action.
- Never persist or reconstruct the original task body. The user must type replacement text.
- Create a new task ID through AgentTaskBoard/Runtime/Hub, preserving the P030 approval boundary.
- Reject non-interrupted records, unknown IDs, and records owned by another sender profile.
- Never auto-replay tasks on startup.

Require full Linux regression ×3 and focused Windows recovery + Qt UI tests ×3 before merging.

Next after P037: P038 should improve task-history usability with search/filtering and per-record deletion, preserving profile isolation and metadata-only storage.


## 19 December 2026 · P037 accepted; P038 candidate

P037 merged as `0c3169d888a7b82dcb603f6bab1c77b9739450b5` after Linux/Windows recovery tests and companion P034/P035 checks passed.

P038 adds profile-scoped task-history search, status filtering, and per-record deletion for terminal records only. Active tasks and other profiles' records must remain protected. Require full Linux regression ×3 and focused Windows P038 + task-panel tests ×3 before merge.

Next after P038: P039 should add safe task-history export of metadata only, with explicit user action and no task body or conversation content.


## 19 December 2026 · P039 candidate — safe task-history export

- Adds an explicit Save As action for JSON or CSV export of the active assistant's filtered history.
- Export schema is allow-listed to task ID, sender profile, recipient profile, status, and timestamps only. Task text, prompts, model results, and conversation content are excluded.
- CSV cells beginning with spreadsheet formula prefixes are escaped to reduce formula injection risk.
- Implements profile-scoped retention/clear store methods invoked by the P038 board; clearing affects only terminal records owned by the active sender and preserves active work.
- Requires full Linux regression ×3 and focused Windows export/history + Qt UI tests ×3 before merge.


## 19 December 2026 · P039 merged; P040 candidate

P039 PR [#12](https://github.com/clawahmed-web/Batman-1.0/pull/12) merged to main as `79ff376b847916bdfdb8544d1ce36ac08ddfd438`. Linux full regression and Windows focused history/UI tests passed three times each. JSON/CSV export is metadata-only and requires an explicit Save As action. No physical owner-device acceptance is claimed.

P040 completes task-history status filtering by exposing all lifecycle states, including requesting approval, awaiting approval, and running. Require Linux regression ×3 and Windows task-panel tests ×3 before merge.


## 19 December 2026 · P040 merged; P041 candidate
P040 merged to main as `c0858b9408f25fb587575acf93cd7eb06a01e617` after Linux full regression and Windows task-panel tests passed three times each.

P041 starts the roadmap's customizable humanoid work with a per-assistant appearance configuration/persistence layer. It does not yet render a 3D avatar. Require Linux full regression ×3 and Windows focused P041 tests ×3 before merge. After P041, add a licensed rigged avatar asset and renderer/editor in separate, testable increments; keep A04b physical phone/microphone acceptance explicitly open.


## 19 December 2026 · P041 merged; P042 candidate
P041 merged as `75d8b2fe2e215c3a3e52bd75c7d201b1c6c82e6e`; its Linux and Windows focused test workflows passed three repetitions each. The companion P027–P030 UI regression is tracked separately.

P042 repairs a real Windows source Alpha packaging defect: `core.runtime_identity` was omitted from the source bundle despite being imported by the desktop UI. The P041 appearance profile module is also added to the extension allow-list. Do not call the Alpha package healthy until the post-merge A02 clean extraction and actual GUI launch pass three times.


## 19 December 2026 · P042 merged; P043 candidate
P042 merged as `2c90da54d3791e110b3f8ea25184f680badbaa43` after Linux regression and Windows package-builder tests passed three times. The subsequent A02 launch passed package build, three fresh extraction/checksum validations and dependency installation, but exposed the next missing extension import: `core.permissions`.

P043 expands the Alpha extension allow-list to include all 13 project-added Python modules absent from the pinned upstream manifest. Do not mark A02 accepted until the clean Windows desktop launches three times.


## 19 December 2026 · P043 merged; P045 candidate
P043 merged as `ec67e9b08818b87cdcb5aa72f65da1dffaf9120e`. A02 source Alpha is now green: Windows built and extracted three clean copies, installed dependencies and launched the actual desktop UI three times.

A03's portable package and isolated runtime bundle built successfully, but its smoke script timed out waiting for the old `MARK LVIII` title even though the live window title was `JARVIS — BATMAN 1.0`. P045 updates the smoke assertion and README. P044 phone-audio lifecycle work is also under CI.


## 19 December 2026 · P044 merged; P045 candidate
P044 PR [#17](https://github.com/clawahmed-web/Batman-1.0/pull/17) merged as `d43de6660c70c78946b245598e26229052adeb36`. Linux full regression and Windows phone-audio protocol suites passed three times; companion P027–P030 UI regression also passed. Live Android microphone, Wi-Fi, playback and interruption still require owner-device acceptance.

P045 corrects the A03 clean-launch script's stale MARK LVIII title check. The executable had opened the BATMAN 1.0 window; the test was waiting for the wrong title. Require three successful clean portable launches before A03 acceptance.


## 19 December 2026 · P045 merged; P046 candidate
P045 PR [#18](https://github.com/clawahmed-web/Batman-1.0/pull/18) merged as `a1cc4df27eed0ede4a7e127dba4f3c0b10b32a6d`. The stale A03 smoke title check now matches the actual BATMAN window. Its Linux and Windows test suites passed three times, with companion UI regression green. A fresh main-branch A03 run is required to confirm the corrected portable launch.

P046 surfaces the P044 phone-audio health endpoint in the mobile dashboard so the user can see MIC LIVE/OFF/BUSY and dropped/invalid frame counters during A04b testing.


## 19 December 2026 · P046 merged; P047 candidate
P046 PR [#19](https://github.com/clawahmed-web/Batman-1.0/pull/19) merged as `021115cf800719bd3149d154023489ac4f33da17`. The mobile dashboard now exposes authenticated MIC OFF/LIVE/BUSY status and audio queue counters. Linux and Windows tests passed three times, and the companion actual-UI capture passed.

P047 adds a privacy-preserving input-level meter based on transient PCM16 RMS/peak metrics. It stores no raw audio and resets levels on disconnect, helping distinguish browser permission issues from a live but silent microphone.


## 19 December 2026 · P047 merged; P048 candidate
P047 PR [#20](https://github.com/clawahmed-web/Batman-1.0/pull/20) merged as `de422fa940fd9b0516d9dbdd93058e690e97c588`. The phone dashboard now reports a live PCM16 input meter and peak level without storing raw audio. Linux and Windows suites passed three times.

A02 and A03 were also revalidated after P046: source install launched the desktop UI three times, and the isolated portable BATMAN executable passed three clean launches with bundled runtime checks. A04's actual Qwen3-weight test remains in progress; physical phone microphone/speaker acceptance remains separate.

P048 adds a local speaker tone test so the phone owner can verify output without uploading or recording audio.


## 19 December 2026 · P048 merged; P049 candidate
P048 PR [#21](https://github.com/clawahmed-web/Batman-1.0/pull/21) merged as `9da7129390620efba1e24b074b84ae0a2f85eca6`. The mobile dashboard now includes a local speaker test tone. Linux, Windows and companion UI tests passed three times.

P049 establishes a pinned, license-audited full-body avatar creator pack from the MIT/CC0 VRM Avatar Maker. The optional pack is about 158 MB uncompressed and stays outside the base installer. P050 will install it locally with checksum verification; P051 will integrate the VRM editor handoff into assistant profiles.


## 19 December 2026 · P049 merged; P050 candidate
P049 PR [#22](https://github.com/clawahmed-web/Batman-1.0/pull/22) merged as `ce6eee0b32f62dc90a6d879cf3f902c2a0521dc3`. The optional VRM Avatar Maker pack was published at [avatar-creator-pack-v1](https://github.com/clawahmed-web/Batman-1.0/releases/tag/avatar-creator-pack-v1). It is 136,023,544 bytes compressed, pinned to the MIT/CC0 upstream source and SHA-256 verified.

P050 adds a safe, user-triggered installer and includes its module in both source and portable package manifests. P051 will add the actual editor launch and per-assistant VRM import.


## 19 December 2026 · P050 merged; P051 candidate
P050 PR [#23](https://github.com/clawahmed-web/Batman-1.0/pull/23) merged as `f071ebd1c0628023027245721cf0f7e7d18791b3`. The optional 136 MB avatar creator installer now verifies the pinned release SHA-256, rejects unsafe ZIP paths/symlinks and atomically installs the editor. It is included in both Alpha source and portable package manifests. Linux/Windows tests passed three times.

P051 adds an AVATAR STUDIO entry from the Appearance panel, a localhost-only editor server and per-assistant VRM import/storage. P052 will render the imported full-body model inside BATMAN.


## 19 December 2026 · P053 merged; P054 candidate
P053 merged as `6be3050050af0311ca8824c2de634711554a0f88` and adds the local full-body VRM preview. Its Linux and Windows preview/packaging suites and companion UI capture passed. Review then found P051 created `AvatarCreatorServer` before `AvatarModelStore`, preventing AVATAR STUDIO from opening. P054 fixes that ordering and adds a runtime Qt dialog test. The preview is currently a local browser window, not yet embedded in the main HUD.


## 19 December 2026 · P055 candidate
P055 embeds the P053 full-body VRM preview in a BATMAN-owned window through PyQt6-WebEngine. The preview continues to use local vendor libraries and the loopback-only model endpoint. The Windows portable bundle must include WebEngine binaries, process and resource pack; the base installer grows accordingly. The main HUD's holographic head is not replaced by this dialog yet.


## 19 December 2026 · P056 candidate
P056 adds a direct path from AVATAR STUDIO to the main BATMAN HUD: select a profile with an imported VRM, choose USE AS MAIN AVATAR, and the full-body model becomes the central visual. RETURN TO HOLOGRAM restores the existing animated head. The preview server is owned by MainWindow and stopped on return/shutdown. Camera/video overlays retain their existing stack slots. Linux and Windows runtime tests are pending.


## 19 December 2026 · P057 candidate
P057 connects BATMAN's existing SPEAKING state to the selected full-body VRM avatar. The local page animates the VRM AA mouth expression while speech is active and closes it when speech ends. No raw audio is captured or stored; this is state-reactive mouth movement, not phoneme-level lip sync. Linux and Windows tests are pending.


## 19 December 2026 · P058 candidate
P058 adds local idle life to the full-body VRM: periodic blinking and subtle chest/spine breathing while preserving the P057 speaking-mouth animation. It is deterministic and does not infer emotion or process audio. Linux and Windows validation is pending.


## 19 December 2026 · P059 candidate
P059 adds RESET VIEW controls to the in-app full-body avatar preview and main HUD. The control recenters the camera and orbit target locally without reloading the imported model. Linux and Windows validation is pending.


## 19 December 2026 · P060 candidate
P060 persists the full-body HUD selection independently for each assistant. The selected profile is restored on next launch; RETURN TO HOLOGRAM clears the choice, while normal app shutdown preserves it. Removing the VRM also removes its selection. Linux and Windows validation is pending.


## 19 December 2026 · P061 candidate
P061 connects the existing per-assistant appearance store to the VRM renderer. AVATAR STUDIO can select and persist neutral, happy, thinking, concerned or focused expression presets for each assistant. The full-body preview and main HUD apply the selected preset after page load, while speech mouth movement, blinking and camera reset remain. Linux and Windows tests are pending.


## 19 December 2026 · P062 candidate
P062 adds RELOAD MODEL controls to the preview dialog and main HUD. The preview now reports unavailable WebGL and graphics-context loss instead of failing silently. Reload retries the local page/model without restarting BATMAN or reinstalling the creator. Linux and Windows tests are pending.


## 19 December 2026 · P063 candidate
P063 auto-frames each imported VRM using its actual world-space bounds. Camera distance, clipping planes, orbit limits and floor footprint adapt to model dimensions; RESET VIEW returns to the fitted view. This avoids relying on one fixed camera distance for every avatar. Linux and Windows validation is pending.


## 19 December 2026 · P052 re-established after P065

- P065 merged as `18e640e4f68fef421f942cb3bda1a645b2ec44d3` with Linux regression, Windows memory/permissions and three actual UI captures passing.
- P052 is now reapplied on `qa/p052-qwen3-after-p065`, based directly on current main to avoid the old PR's documentation conflict.
- Require the Qwen3 contract workflow and A04 integration plus actual-weight Ollama run to pass on this new PR head. No merge until all pass.


## 20 December 2026 · P072/P073 merged; P074 in review

- P072 merged as `8e2f9a025d040c6c9e4b8c5606a5881054eeff81`; its dedicated Linux catalog and Windows Qt dialog workflows passed on both push and pull-request events, with three repetitions per focused test suite.
- P073 merged as `a36fced33f02c8fa4a2461559a690d95b8c812d6`; saved per-assistant appearance is loaded into the local VRM preview.
- P074 PR #52 (`qa/p074-avatar-appearance-editor`) adds profile-scoped body/face/hair/outfit preferences, proportion controls and validated color inputs. Compatible body/face presets map to normalized VRM bones; generic hair/outfit mesh replacement is not claimed because VRM assets do not share universal mesh/material names.
- P074 is not accepted until its latest Linux and Windows Qt workflows pass three repetitions. Owner-PC visual acceptance remains separate.

## Next after P074

Build a model-aware customization layer: inspect imported VRM humanoid bones, expressions, meshes and material names; expose only controls supported by that specific model, and offer licensed replacement assets for hair/clothing where available. Keep every model and appearance profile isolated per assistant.
\n\n## 20 December 2026 · P075 candidate\n\nP075 adds model-aware VRM inspection in the local preview. It discovers normalized humanoid bones, expressions exposed by the loaded VRM expression manager, mesh names and material names, then reports which appearance controls have matching model support. Hair/outfit mesh replacement remains explicitly unsupported until compatible licensed assets and a safe replacement pipeline exist. Linux and Windows regression workflows run the focused suites three times.\n\n\n## 20 December 2026 · P076 candidate\n\nP076 introduces a profile-scoped local accessory catalog for hair and outfit GLB assets. It validates GLB structure, rejects external resource URLs, requires explicit license metadata and optional HTTPS provenance, records SHA-256 integrity, and supports model-hash compatibility metadata. The catalog deliberately labels assets `catalogued_not_attached`: arbitrary accessories are not automatically attached to a VRM until a model-specific rig/material mapping and visual acceptance step exist. Linux and Windows focused suites run three times.\n

## P078 delivered on candidate branch
Local accessory preview integration is implemented on `qa/p078-avatar-accessory-preview-ui`: loopback catalog routes, exact model-hash filtering, SHA-256 verification in the preview, explicit anchor selection, attach/remove controls, and cross-platform contract tests. Do not merge until CI passes on both platforms. Visual fit and transform controls remain unverified.


## 20 December 2026 · P078 merged; P079 candidate

- P078 PR [#56](https://github.com/clawahmed-web/Batman-1.0/pull/56) merged to main as `58e1e47fe2e263f1982a113cc53de2baabfc61b5` after its Linux and Windows focused server/preview/attachment suites passed three repetitions each in [run 50613823279](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50613823279).
- P079 branch: `qa/p079-accessory-transform-mapping`.
- Adds numeric XYZ position, XYZ rotation and XYZ scale controls with the existing P077 validation limits.
- Saves mappings in browser local storage under a key containing the assistant profile ID, exact VRM SHA-256 and exact accessory SHA-256. A different profile, model or asset cannot reuse the saved mapping.
- Supports apply/save, reset/save, restore on attach, and explicit re-anchoring only to a humanoid bone exposed by the active model.
- Adds mapping persistence tests and preview contract checks; Linux and Windows suites are configured for three repetitions.
- No visual fit claim: a real VRM plus compatible GLB must still be loaded and visually accepted on the owner device.


## 20 December 2026 · P079 merged; P080 in review

- P079 PR [#57](https://github.com/clawahmed-web/Batman-1.0/pull/57) merged to main as `49cac708e724f669f2f06fd990586c31d71c8cf1`.
- Its latest Linux and Windows workflow [50614323130](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50614323130) completed successfully; both platforms ran the server and focused accessory suites three times.
- P079 fixes validation order so an unavailable humanoid anchor is rejected before a saved mapping is written.
- P080 PR [#58](https://github.com/clawahmed-web/Batman-1.0/pull/58) adds non-blocking accessory-to-avatar size diagnostics based on world-space bounds.
- P080 warnings are explicitly heuristic: they do not claim collision detection, correct rig placement or guaranteed visual fit.
- P080 Linux/Windows workflow [50614641244](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50614641244) is pending. Require both platforms and three repetitions before merging.

- Review correction: avatar world-space bounds are now captured before attaching the accessory, preventing the accessory from inflating its own comparison baseline. The preview test asserts this ordering, and the Box3 integration assertion was corrected.
- Latest PR head `4a3cc5d28a25ddbfc3e0a8c7e7da0d3586ec41ea`; latest dedicated workflow [50614807520](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50614807520) remains queued. Do not merge until Linux and Windows finish successfully.
