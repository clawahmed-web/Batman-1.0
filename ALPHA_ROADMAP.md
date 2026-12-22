# BATMAN 1.0 — Alpha-first roadmap (owner approved 2026-12-17)

This supersedes feature-first scheduling, not the existing 200-patch scope. Keep main as the integration baseline; use scoped development branches and preserve open PRs, the imported application, original license, and all previous commits. No automation is enabled by this plan.

- A01: clean source packaging and checksums; separate installation/environment; test exclusions. Source packaging is not an EXE.
- A02: COMPLETE on main — source Alpha package, three fresh installs and three actual GUI launches passed in run 50526179561.
- A03: COMPLETE on main — portable x64 package, checksum validation and three clean launches passed in run 50526179571.
- A04: COMPLETE on main — provider/audio/memory/approval/plugin fixtures and authenticated phone-audio WebSocket tests passed three times; actual local Qwen3 4B passed all nine prompts in run 50524993837. Physical device voice tests remain separate.
- A05: implemented in current main — seven assistant profiles, runtime identity/persona, restart-to-apply selector, P029 isolated memory/session summaries, P030 scoped consent, P065 accurate memory disclosure, P066 per-profile Gemini Live voices, P067 persona editing, and P069/P070 concurrent cross-assistant delegated tasks with isolated memory. Live interactive profile switching and multiple desktop sessions remain disabled.
- A06: resume advanced feature plan to P200, with regression and real performance evidence.

Release gates: three repeatable test runs per patch; actual clean Windows launch; screenshots from running GUI; real user/device voice and model tests separately; no unverified feature parity or EXE claim. Source package requires Python and internet and is explicitly not final standalone delivery. Historical P027/P028 candidate SHAs are 88 commits behind current main; their functionality is already represented in the integrated mainline. Do not cherry-pick the stale candidate branches. P065 validates the current UI copy and capture.


## A04a — Windows fixture and real local-model verification

GitHub Actions run [50329315257](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50329315257) completed successfully on Windows. Integration job: 99/99 fixture assertions passed on each of three separate executions (297 assertions total); same installed Windows dependencies used. This is automated fixture coverage, not physical microphone, speaker, phone or laptop testing. Ollama job fetched and verified portable Ollama, ran the app provider against actual local Qwen3 weights with cloud disabled, and passed three English, three Arabic and three context-retention prompts. Replies: English `42`, Arabic `القاهرة`, context `LIME-27`. Per-run response times ranged approximately 33–155 seconds; owner's RTX 3050 performance remains unmeasured. Artifacts: `BATMAN-A04-fixtures` and `BATMAN-A04-Qwen`. This proves the provider can converse with local Qwen3 in Windows CI; it does not establish production quality, speech input/output, unrestricted content behavior or full MARK parity. Next: A04b live voice and phone dashboard acceptance, then the full-body avatar. User wants a Joi-like full-body humanoid with editable body, clothes and appearance; a rendered hologram effect on a display is separate from physical hologram hardware.


## Next focus
A04b real-device voice and phone dashboard acceptance, then implement the customizable full-body humanoid (body/clothing/face/expressions/pose) and live appearance editor. Do not call a monitor-based hologram a physical free-space hologram.


## 19 December 2026 · A02 source Alpha passed; A03 smoke assertion correction
A02 run [50509177461](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50509177461) passed: three fresh source extractions and actual Windows desktop launches. A03 built its isolated 64-bit package, but the clean-launch script searched for the old MARK LVIII title even though the current BATMAN window was visible. P045 corrects this acceptance check. A03 is not accepted until the corrected three-launch smoke test passes.


## 19 December 2026 · P044 protocol hardening complete
P044 merged as `d43de6660c70c78946b245598e26229052adeb36`. Automated Linux/Windows protocol suites passed three times, covering auth, expiry, single-stream ownership, malformed PCM16, queue overflow and disconnect cleanup. This does not complete A04b: actual Android browser mic permissions, Wi-Fi pairing, playback and interruption must still be tested on the owner's devices. A03 portable launch is separately gated by P045.


## 19 December 2026 · P045 merged; A03 smoke retest pending
P045 merged as `a1cc4df27eed0ede4a7e127dba4f3c0b10b32a6d`; its tests passed. The corrected main-branch A03 workflow must still complete three clean launches before the portable Alpha is accepted. P046 makes P044 phone-mic health visible in the mobile dashboard for A04b owner-device testing.


## 19 December 2026 · P046 merged; phone input-level diagnostics next
P046 merged as `021115cf800719bd3149d154023489ac4f33da17`. The mobile dashboard now shows phone-mic ownership and transport health. P047 adds a live input-level meter without recording audio, so the A04b device test can distinguish a connected but silent microphone from actual captured speech. Physical Android acceptance remains separate.


## 19 December 2026 · A02/A03 clean Windows acceptance passed
- A02 run [50510690034](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50510690034): source package, three fresh extracts and three real desktop launches passed.
- A03 run [50510689992](https://github.com/clawahmed-web/Batman-1.0/actions/runs/50510689992): isolated portable x64 build and three clean BATMAN.exe launches passed.
- A04 integration/phone-audio checks passed; actual local Qwen3-weight provider test remains in progress. Phone microphone and speaker tests still require a physical Android device.


## 19 December 2026 · Phone audio diagnostics complete; full-body avatar work begins
P044–P048 added authenticated phone microphone lifecycle controls, dashboard health counters, input-level meter and local speaker test tone. Their automated Linux/Windows suites and UI captures passed. Physical Android mic/speaker/Wi-Fi testing remains owner-device acceptance.

P049 begins the full-body humanoid avatar path using a pinned MIT/CC0 VRM Avatar Maker pack, kept optional and separate from the base BATMAN installer. The existing holographic head remains available until the new VRM creator and per-assistant import are integrated.


## 19 December 2026 · Full-body avatar creator pack published
P049 published the optional MIT/CC0 VRM Avatar Maker pack as a GitHub Release. The 136 MB archive is pinned to a fixed upstream commit and checksum. P050 adds safe local installation; P051 will integrate the creator with per-assistant avatar profiles. The pack remains optional and does not increase base BATMAN installer size.


## 19 December 2026 · VRM creator integration
P050 added the explicit, checksum-verified optional avatar creator installer. P051 adds a desktop AVATAR STUDIO workflow and stores validated VRM files per assistant. The editor runs from a loopback-only local server; no third-party upload is used. P052 will add the in-app full-body renderer, replacing the current head-only visual only after a valid model is available.


## 19 December 2026 · P053 merged; P054 startup repair
P053 merged with local full-body VRM preview support. P054 fixes a dialog-construction defect found during code review and adds runtime Qt coverage. The main HUD still uses the existing holographic head; embedding the VRM preview into the main window is a later, separate integration step.

## 20 December 2026 · P117 dynamic motion preservation; P118 merged
P117 removed static pose controls and manual bone overrides so the live VRM runtime remains responsible for continuous movement. P118 then added additive full-body procedural motion for supported humanoid bones, with state-driven gestures, distinct assistant motion styles, reduced-motion support and source-pose preservation. PR #117 merged as `5dc503666b7c64b0f005aa4e1a14bc3cf8f74cf8` after all 39 exact-head workflow runs passed, including P057/P058 on Windows and Ubuntu. Physical visual acceptance with representative real VRM models remains separate.

## 21 December 2026 · P119 merged; P120 lifecycle hardening
P119 merged as `de43d5b320ccb5b142fed1d12cff97df87b5bb66` after all 32 exact-head workflows passed, including P057/P058, P074/P075 and Windows Alpha checks. P120 now hardens VRM model loading: one verified binary payload, stale-load cancellation, safe reload behavior, accessory race protection and resource cleanup. Browser/WebGL visual acceptance remains separate. Persona and Avatar remain separate; assistant identity profiles retain independent motion styles. A04b physical Android pairing, microphone input, interruption and disconnect cleanup remain separate owner-device acceptance tasks.
