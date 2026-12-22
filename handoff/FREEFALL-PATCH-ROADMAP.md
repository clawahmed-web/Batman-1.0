# Freefall integration patch roadmap — BATMAN 1.0

## Approval and placement
Freefall is approved as an implementation stream inside the BATMAN patch roadmap, not a separate product and not a source-code fork. The existing P209–P230 post-engine backlog numbering is preserved; Freefall work is reserved as P231 onward so no existing patch IDs are silently reassigned. This roadmap is subordinate to the active P208 storage stack and the user-facing interface acceptance gate.

Freefall remains an independently versioned local Computer Use backend connected through MCP. BATMAN owns assistant identity, task state, user permissions, consent, audit records, provider selection and recovery. Freefall never becomes the authority for BATMAN permissions.

## Patch sequence

### P231 — Computer Use provider contract
- Define a provider-neutral interface for start, health, observe, run task, task status, set mode and stop.
- Define normalized capability/status/error models and opaque task IDs.
- Add a fake provider for deterministic tests; no desktop input is enabled.

### P232 — Freefall MCP client and lifecycle
- Add an opt-in Freefall provider adapter and MCP client lifecycle.
- Discover and validate supported tools; handle unavailable backend, reconnect, timeout and process restart.
- Keep local endpoint/token handling private; never log bearer tokens or screen/task content.
- No automatic download, install or update of Freefall.

### P233 — Dry-run observation and planning
- Support observation and plan preview only.
- Make the selected provider, target application, mode and planned actions visible.
- Assert that dry-run cannot send mouse/keyboard input or invoke action tools.
- Use fake-provider tests in CI; live desktop observation remains an explicit manual acceptance step.

### P234 — BATMAN permission broker and confirmation boundary
- Route every proposed action through BATMAN's independent permission broker.
- Require explicit confirmation for destructive changes, sending, purchases/payments, credential entry, external publishing, permission changes and other sensitive actions.
- Enforce target-app allowlists and reject ambiguous or unapproved targets.
- Add policy tests proving backend responses cannot bypass BATMAN permissions.

### P235 — app-scoped Background Mode and emergency stop
- Enable Background only for an explicitly selected, verified application after user opt-in.
- Show target identity, mode, current action and a persistent Stop control.
- Preserve user takeover and immediate stop semantics; fail closed if target identity changes or becomes ambiguous.
- Windows acceptance is required before enabling this mode by default.

### P236 — task monitoring, cancellation and recovery
- Bind Freefall task IDs to BATMAN task/session IDs without mixing assistant conversations or memories.
- Support progress polling, cancellation, timeout, backend restart and unknown-task handling without duplicate submission.
- Redact sensitive data from logs and persist only the minimum permitted task metadata.

### P237 — Computer Use settings and status UI
- Add provider selection, backend health, target app, mode, permissions, progress, confirmation and Stop controls.
- Keep Computer Use opt-in and separate from ordinary chat, voice, Avatar and Persona settings.
- Provide accessible labels/status announcements and truthful unavailable/error states.

### P238 — multi-assistant scheduling and conflict control
- Allow independent assistants to prepare or monitor separate tasks.
- Serialize conflicting input against the same desktop session; prevent two assistants from controlling one target simultaneously.
- Require explicit, auditable handoff when ownership changes.

### P239 — Windows Drive consent and interactive control (deferred)
- Do not enable Drive until a real user-consent UI exists and has passed Windows testing.
- Implement visible takeover, foreground ownership, emergency stop and confirmation for sensitive actions.
- The current Freefall Windows headless client refuses Drive; BATMAN must preserve that refusal until this patch is complete and accepted.

### P240 — Windows/Arabic/real-world acceptance
- Validate supported Windows versions, capture/UI Automation, target identity, stop/takeover, privacy redaction, reconnect and installer integrity.
- Evaluate Arabic voice command quality and task completion with representative applications.
- Keep owner-device acceptance distinct from CI and do not claim success from mocked tests alone.

## Release gates
1. P231–P233: fake-provider and MCP contract tests; Dry-run only.
2. P234: BATMAN permission-broker tests must pass before any real input path is reachable.
3. P235–P237: app-scoped Background only after explicit opt-in and Windows validation.
4. P238: multi-assistant isolation and conflict tests.
5. P239–P240: Drive remains disabled until consent UI, takeover and stop are proven on Windows.

## Security and privacy invariants
- BATMAN permission broker is authoritative; Freefall's own safety gate is additional defense, not a replacement.
- Default mode is Dry-run. No silent transition to Background or Drive.
- Only loopback MCP endpoints are allowed; authenticate local control channels and never expose endpoint tokens in logs.
- Screen/audio may be sent to a configured external model provider only after a clear disclosure and user opt-in.
- Never persist raw screenshots, credentials, typed secrets or full provider transcripts in task history by default.
- User takeover and emergency Stop always outrank model plans.
- No automatic package download, install, update, or privileged execution.

## Source and licensing boundary
Freefall upstream is MIT-licensed. BATMAN will consume it as a separately versioned backend and will not copy or vendor upstream source in this integration stream. Pin reviewed release/source hashes and re-review changes before updating the dependency.

## Current state
- Research assessment is recorded in `research/FREEFALL_INTEGRATION_ASSESSMENT.md`.
- This roadmap is planning only; no Freefall binary has been executed and no live desktop action has been performed.
- P231 has not started. Start implementation only after the active P208 stack is reconciled and the current interface/permission prerequisites are verified.
