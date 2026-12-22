# BATMAN 1.0 — post-self-development feature backlog

Status: proposed numbered scope, recorded after the repository audit on 21 December 2026.
Repository: `clawahmed-web/Batman-1.0`.
Ordering rule: **every item in this document starts only after the Self-Development Engine is implemented, tested, accepted, and its rollback/sandbox controls are verified.** This backlog does not move, replace, or renumber any existing patch. It does not authorize starting the Self-Development Engine early.

## Baseline and no-duplication rules

- The integrated mainline is P173. P174–P199 are an ordered interface/accessibility stack; P200–P208 add profile-isolated interactive sessions, provider routing, independent Qt conversation windows, search/rename, pinning, export, capacity feedback, clear-history and explicit local persistence. Those active patches must be accepted in dependency order before dependent work is based on them.
- P121–P159 audio/VRM lifecycle, browser viseme transport, interruption, reconnect and graceful-shutdown work is already present in the integrated feature history; do not recreate it. P126 is not an outstanding next gap.
- Existing foundations include agent messaging/dispatch, task tickets, independent approvals, scoped consent, concurrent delegated tasks, isolated assistant memories, phone-audio dashboard paths, profile voices, Persona separation, VRM motion, rig diagnostics and accessory editing. New patches must extend those foundations rather than recreate them.
- Air Gestures already appear in `handoff/MARK-CAPABILITIES.md`, but no dedicated numbered patch was found in the reviewed mainline register. P217 formalizes that existing planned capability; it is not a newly invented feature.
- P200–P208 now provide the code foundation for independent interactive sessions, including modeless Qt windows, but the ordered PR stack and owner-device acceptance are still pending. The current profile selector remains restart-to-apply. P218 must build on the existing session/window infrastructure and implement live runtime profile handoff without recreating session storage or conversation windows.
- Do not claim physical Android acceptance, production 3D scanning, or hardware holography until the specific acceptance evidence exists.
- Persona, assistant identity, avatar, voice, memory and permissions remain separate. Private memories and conversations never become shared by default.

## Numbered additions — execute only after the Self-Development Engine

### Multi-agent presence and coordination

| Patch | Title | Scope and acceptance boundary |
|---|---|---|
| P209 | Multi-Agent Presence & Event Bus | Add explicit assistant lifecycle/presence states (active, busy, background, unavailable), typed events, bounded delivery and per-assistant subscriptions. Test ordering, duplicate events, shutdown, reconnect and isolated profiles. This extends AgentHub; it does not replace P031–P037 or P069–P070. |
| P210 | Priority, Interruption & Deferral Manager | Let the user define urgent, normal and low-priority event handling; defer non-urgent interruptions until a safe task boundary; support quiet hours and focus mode. Urgent events may interrupt only under user-configured rules. Test race conditions and no lost reminders. |
| P211 | Assistant-to-Assistant Handoff & Delegation | Allow one assistant to ask another to perform a bounded task with explicit sender/recipient, purpose, expiry and approval. Preserve separate task IDs and consent; never transfer full conversations or memory implicitly. |
| P212 | Floating Assistant Presence & Pop-up Surface | Allow the originating assistant to appear in a small movable, dismissible floating window/avatar, or route the event to the active assistant. Support keyboard/accessibility fallback, focus behavior and safe close/reopen. |
| P213 | Notification Deduplication & Delivery Receipts | Prevent the same reminder/event being announced by both the originating and active assistant. Track queued, displayed, relayed, acknowledged and expired states; retry safely without duplicate speech or pop-ups. |

### Voice, activation and identity

| Patch | Title | Scope and acceptance boundary |
|---|---|---|
| P214 | Per-Assistant Voice Routing & Preview | Bind each assistant profile to its own provider, voice, language, accent, rate and preview/test action across supported TTS paths. Preserve existing provider fallbacks and verify profile isolation; catalogue size alone is not acceptance. |
| P215 | Configurable Wake Phrase & Sound Activation | Add per-assistant opt-in wake phrases and optional clap/snap patterns using a local detector where possible. Include microphone indicator, mute/disable, false-trigger controls and no always-listening claim when the detector is unavailable. |
| P216 | Optional Local Speaker Verification | Add opt-in on-device speaker matching as a convenience signal, never as sole authorization for sensitive actions. Require a second factor such as Windows Hello/phone approval for protected operations; test replay/imitation/noise and provide a full disable/delete path. |

### Camera, gestures and appearance

| Patch | Title | Scope and acceptance boundary |
|---|---|---|
| P217 | Air Gestures & Hand Tracking Controls | Implement the already-listed opt-in camera gesture controls: pinch/select, two-hand scale, wrist rotation and open-palm cancel. Include camera permission, visible tracking state, calibration, false-trigger handling, low-light fallback and immediate disable. |
| P218 | Live Assistant Profile Switching & Runtime Handoff | Move beyond the current restart-to-apply selector by switching the active assistant within the existing P200–P208 session/window architecture. Preserve each profile's model, voice, avatar, Persona, memory, permissions and task state. Do not recreate session registries or conversation windows. Test rapid switches, concurrent sessions, provider failure, shutdown and zero cross-profile leakage. |
| P219 | Live Workspace Layout Editor | Add drag/resize/docking, per-assistant layouts, undo/redo, reset and persistence. Preserve keyboard navigation, compact layouts and a recovery layout if saved geometry becomes unusable. |
| P220 | Full Avatar Appearance Editor | Extend beyond the existing VRM preview/accessory catalog to supported body, face, hair, clothing and material customization. Keep edits reversible, model-compatible and per-assistant; unsupported rigs must fail gracefully. |

### Spatial and physical-world capabilities

| Patch | Title | Scope and acceptance boundary |
|---|---|---|
| P221 | Mobile AR Avatar View | Show a selected assistant avatar anchored in a phone camera view where supported. Clearly label this as screen-based AR, not a free-space hologram; include tracking loss, privacy and battery fallbacks. |
| P222 | Camera Object Capture & 3D Reconstruction | Build an opt-in multi-view capture workflow for textured 3D objects, with scale calibration and uncertainty/occlusion warnings. Never present guessed hidden surfaces or uncalibrated dimensions as measured facts. |
| P223 | Hand-Tracked Virtual Assembly Editor | Let users place, move, rotate, resize and undo virtual parts using tracked hands, with visible selection and tracking feedback. Include mouse/touch fallback and confirm-before-commit behavior. |
| P224 | Step-by-Step Physical Build Guidance | Provide one instruction at a time using approved manuals/project data; allow camera pointing/part identification but pause when the view is ambiguous. Require user confirmation before advancing and never imply that the system physically manipulates objects. |

### Phone, remote access and platform services

| Patch | Title | Scope and acceptance boundary |
|---|---|---|
| P225 | Native Android Companion & Safe Sync | Build a native companion with its own local model/memory where feasible, optional online provider, explicit per-category sync consent, conflict handling and revocation. Keep phone data isolated from desktop memory by default. |
| P226 | Authenticated Wake-on-LAN Relay | Pair a private home relay with the phone; authenticate device identity, send wake requests only through the trusted relay, and report success only after a fresh authenticated desktop check-in. Never expose wake/dashboard ports publicly. |
| P227 | Unified Global Permission Center | Centralize scoped permissions for files, folders, links, phone apps, microphone, camera, remote access and assistant-to-assistant transfers. Show who requested what, purpose, scope, expiry and revocation; fail closed when policy/UI is unavailable. |

### Intelligence, performance and release confidence

| Patch | Title | Scope and acceptance boundary |
|---|---|---|
| P228 | Adaptive AI Router & Offline Fallback | Route tasks by capability, privacy, latency, cost and availability across local/cloud providers; preserve explicit user preference and never silently upload private data. Add deterministic fallback and explain provider limitations. |
| P229 | Resource & Performance Governor | Add configurable CPU/RAM/GPU budgets, background-task throttling, VRM quality scaling, thermal/battery-aware behavior and diagnostics. Never terminate user work silently; expose what was paused and why. |
| P230 | Cross-Feature Acceptance & Recovery Suite | Add end-to-end scenarios spanning multiple assistants, voice, notifications, gestures, avatar, phone pairing, permissions and recovery. Run repeatable Windows/Linux tests and keep physical-device/browser/GPU acceptance separately evidenced. |

## Required execution order

1. Finish and accept the Self-Development Engine first, including sandbox isolation, explicit approval, branch-only edits, tests, diff review, rollback and recovery.
2. Complete the existing P126+ work and integrate the current P121–P125 stack in order; do not skip the existing programme to jump to this backlog.
3. Start P209–P213 coordination foundations before building assistant pop-ups or notification polish.
4. Then P214–P216 voice/activation, P217–P220 gestures/profile/UI/avatar, P221–P224 spatial workflows, P225–P227 phone/security, and P228–P230 routing/performance/acceptance.
5. Each patch must have its own handoff, implementation, focused tests, repeated Ubuntu/Windows CI where applicable, rollback notes and explicit owner-device acceptance status. A planned patch is not an implemented feature.

## Explicit exclusions

- No automatic sharing of private memory, conversations or assistant results.
- No always-on microphone/camera without an explicit, visible, revocable user setting.
- No biometric check as the only authorization for sensitive actions.
- No claim of physical hologram projection from an ordinary screen.
- No claim of physical object measurement without calibrated capture and uncertainty reporting.
- No unrestricted self-modification, direct writes to `main`, or unreviewed execution of generated code.
