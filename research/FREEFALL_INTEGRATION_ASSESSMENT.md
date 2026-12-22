# Freefall computer-use integration assessment

Date: 23 December 2026  
Target: `walidboulanouar/freefall`  
Observed release: `0.3.0` (17 December 2026)  
Reviewed upstream main commit: `296e5fd65050366608cd101fd8dc8e2739c09315`  
License inspected: MIT  
Status: research only; no Freefall source has been copied or modified.

## Executive finding

Freefall is a model-agnostic voice-and-screen computer-use agent, not a self-development engine. Its planner emits desktop commands, a separate decision model handles bounded judgments, a safety gate checks commands and confirmations, and an executor interacts with the desktop. It can therefore provide a substantial computer-use backend for BATMAN, while BATMAN retains its own identity/persona system, task orchestration, memory, permission policy, and self-development engine.

The most practical first integration is a separately launched Freefall MCP sidecar. BATMAN would be an MCP client; Freefall remains an independently versioned process. This avoids importing platform-specific UI code into BATMAN and keeps the integration reversible.

## Source evidence inspected

- `README.md`: product architecture, operating-system support, four interaction modes, data disclosure, MCP tools, provider matrix, and safety behavior.
- `pyproject.toml`: Python package version 0.3.0, Python >=3.11, exact-pinned dependencies and the MIT package license declaration.
- `LICENSE`: MIT license text, copyright 2026 Freefall contributors.
- `src/freefall/providers/deepseek.py`: DeepSeek provider implementation using the OpenAI-compatible streaming adapter.
- `src/freefall/providers/__init__.py`: provider registry includes `deepseek`.
- GitHub code search also located Freefall's MCP/CLI safety-gate integration and Windows control test modules. The full Windows runtime and owner-device behavior have not been independently executed in this assessment.

## What Freefall already provides

### Computer-use pipeline
1. Continuous/change-gated screen frames and voice/transcript input.
2. Planner model streams one desktop command per line.
3. A separate fast decision backend handles bounded questions such as intent, completion, risk and stale-plan checks.
4. Each command passes the safety gate.
5. The executor posts the input and fresh screen frames feed the next decision.

### Interaction modes
- **Dry-run:** plans and previews, but posts no input.
- **Background:** uses the target app's accessibility/input path while leaving the pointer in place.
- **Drive:** uses the real mouse and keyboard; user input takes over and stops the current command.
- **Guide:** points/highlights/explains and refuses acting commands.

The README says Esc twice within one second stops everything. Confirmation prompts are used for actions such as sending, deleting, paying and entering credentials. The command-line interface defaults to dry-run unless live mode is explicitly requested.

### DeepSeek support
- DeepSeek is an explicit provider, not merely a generic OpenAI-compatible endpoint.
- The provider implementation uses `deepseek:<model>` and `DEEPSEEK_API_KEY`.
- The README identifies `deepseek:deepseek-flash` as the image-reading planner model and warns that `deepseek-v4-pro` is text-only and cannot plan from screen pixels.
- DeepSeek ASR is also listed as an option; when DeepSeek is the planner and no OpenAI key is set, the app/serve path can use `deepseek:asr`.
- The project also supports local/self-hosted providers including Ollama, LM Studio and vLLM. Actual model availability, cost, latency and Arabic command reliability must be measured separately.

### MCP integration surface
The README documents an MCP server exposed by `freefall mcp`, with tools including:
- `freefall_observe`
- `freefall_run_task`
- `freefall_task_status` / `freefall_tasks`
- `freefall_act`
- `freefall_decide`
- `freefall_point`
- `freefall_stop`
- `freefall_set_mode`

The MCP server routes commands through the same Freefall safety gate. It supports stdio and an HTTP mode bound to loopback with a bearer token. The README explicitly advises using a random token for HTTP.

## Compatibility and risks

### Windows is not a production acceptance yet
The README marks Windows and Linux as Preview; the Windows MSI is described as unsigned. This is a release/installation and trust limitation, not proof that the Windows computer-use path is unusable. BATMAN's primary target is Windows, so we must run a clean VM/CI test and then owner-device tests before enabling Drive mode.

### Safety policy must remain layered
Freefall's safety gate is useful but must not become BATMAN's sole permission authority. BATMAN must independently enforce:
- user-approved target applications and allowed folders;
- per-assistant capability scopes;
- explicit approval for destructive, financial, credential, permission-changing, external-publishing and account actions;
- a central stop action that cancels the Freefall task and any BATMAN wrapper task;
- a local audit record of requested operation, target, mode, consent decision and result, without logging passwords, API keys or screen contents.

The two permission systems must fail closed. A Freefall confirmation must not silently satisfy a stricter BATMAN approval requirement.

### Screen and voice privacy
Freefall sends screen/voice data to the selected hosted model after consent. Its README describes disclosure before first capture and a Private mode that captures one selected app; password field values are not read. BATMAN must show its own disclosure before starting a sidecar, expose the selected model/provider and target app, and offer a local-only or dry-run path. Never assume that using a local desktop process means screen data stays local.

### Process and dependency isolation
Do not vendor Freefall into BATMAN's Python environment at the first step. Run it as a separately versioned sidecar with:
- explicit executable path and version/hash check;
- no inherited BATMAN secrets except the one provider key the user selected;
- stdio MCP as the default transport;
- HTTP MCP only on 127.0.0.1 with a generated token if stdio is unavailable;
- bounded startup/health timeout, clean shutdown and forced-stop fallback;
- explicit user-visible status and logs with secrets redacted;
- no automatic downloads or self-updates without approval.

## Recommended BATMAN integration sequence

### F0 — compatibility spike (next)
- Pin the reviewed Freefall release/tag and verify release SHA256SUMS.
- Build/run the documented fake-provider dry-run without desktop input.
- Verify MCP startup, tool discovery, status polling and stop behavior.
- Run Windows-specific unit/CI tests and a clean portable/VM smoke test.
- Record which operations are actually available on Windows Preview versus macOS-only UI.

### F1 — isolated sidecar adapter
- Add a BATMAN `ComputerUseProvider` interface with `start`, `health`, `observe`, `run_task`, `task_status`, `set_mode` and `stop`.
- Implement `FreefallMcpProvider` behind a feature flag. No dependency on Freefall internals.
- Default to dry-run. Require a separate opt-in for Background and a further explicit opt-in for Drive.
- Map every Freefall action to BATMAN's permission broker before sending it.

### F2 — UI and orchestration
- Add a provider status panel: not installed / unsupported / starting / ready / busy / stopping / failed.
- Display current target app, mode, task progress, pending confirmation and Stop.
- Keep each assistant's task context and consent independent.
- If Freefall is unavailable, fail clearly and leave BATMAN's normal chat/task system unaffected.

### F3 — acceptance
- Automated: MCP protocol, tool schema validation, command allow/deny, cancellation races, timeout/restart, secret redaction, no accidental Drive mode, and Windows process cleanup.
- Manual Windows: Notepad/Explorer/browser form-fill in a disposable test account, focus/target isolation, interruption, password fields, multi-monitor and scaling.
- Arabic: voice-to-text and planner command quality with an approved test set.
- Privacy: prove no capture starts before disclosure/consent and that logs contain no screen content or secrets.

## Explicit non-goals

- Freefall does not replace BATMAN's assistant/Persona/Avatar architecture.
- Freefall does not provide BATMAN's autonomous self-development workflow, Git branch management, code sandbox, project-wide test strategy or rollback governance.
- No automatic merge, code write, deletion, purchase, payment, password submission or external publishing is allowed through the initial integration.
- No changes are proposed to the upstream Freefall repository.

## Decision

Proceed with an isolated MCP compatibility spike, not a direct code merge. If Windows Preview passes the required tests, keep Freefall as an optional Computer Use backend. If it does not, use the assessment to implement only the missing Windows adapter inside BATMAN while preserving the same permission and MCP-facing interface.

## Validation status

This report is based on repository source/document inspection. No Freefall executable was run, no Windows VM was launched, no API key was used, and no live desktop action was performed. The assessment is not a security audit or a claim of Windows acceptance.


## Follow-up: Windows implementation and CI inspection

A deeper pass inspected `clients/windows/README.md`, `clients/windows/Cargo.toml`, `clients/windows/tests/e2e_windows.rs` and `.github/workflows/ci.yml`. This materially sharpens the Windows assessment:

- Windows is not just a placeholder or a macOS wrapper. Freefall has a dedicated Rust Windows client and real Win32 backends for capture, UI Automation, background input, SendInput, process/window identity and low-level stop/takeover hooks.
- The Windows client uses a shared Rust core and communicates with the Python brain over loopback WebSocket.
- The documented Windows path defaults to Dry-run. Background mode requires `--private APP` and binds to a specific app instance; it refuses some ambiguous targets such as Windows Terminal and ApplicationFrameHost.
- Private mode captures only the selected app's windows, and the README describes password fields as excluded from accessibility value reads and element actions.
- Windows Drive mode is explicitly refused by the current headless Windows binary because it lacks a consent UI. This is a concrete feature gap, not merely a release-label caveat.
- The repository's CI includes a `windows-latest` job that builds/tests the Windows client and runs desktop end-to-end tests against a fixture app, including capture, UI Automation, password-field exclusion and Esc-twice stop behavior. The MSI job also builds, installs, checks and removes the installer on a Windows runner.
- These are meaningful automated Windows-runner tests, but they do not prove compatibility with the user's own Windows build, GPU, display scaling, applications or security configuration.

### Updated integration decision
The Windows client is mature enough in architecture to justify an F0 compatibility spike, but BATMAN must not assume all four macOS modes are available on Windows. Initial integration should expose only the capabilities the Windows backend can demonstrate: Dry-run and app-bound Background mode. Keep Drive disabled until Freefall provides an explicit Windows consent UI and its own test coverage proves takeover/stop behavior in that mode. BATMAN's independent permission broker remains mandatory.

No Windows executable was downloaded or launched during this source review. The CI workflow and tests were inspected, not rerun by this assessment.

## Follow-up: MCP bridge and Windows control boundaries

Inspected `src/freefall/mcp/__init__.py`, `src/freefall/safety/gate.py` and `clients/core/src/runner.rs`.

- Freefall's MCP bridge has a Windows-specific local control channel: it reads an endpoint file containing a loopback port and a per-run token, then sends authenticated operations to the brain. On Unix it uses a local Unix socket.
- HTTP MCP requires a bearer token of at least 32 printable ASCII characters and explicitly refuses a non-loopback host; the documented setup binds to `127.0.0.1`.
- The MCP bridge can fall back to a local session when there is no active client. The README describes that state as dry-run only; BATMAN must not assume a live Windows desktop is attached just because the MCP server responds.
- The MCP tool `freefall_run_task` returns a task ID; BATMAN must poll `freefall_task_status` and treat IDs as opaque and potentially unavailable after a brain restart. Unknown task IDs must never cause an automatic duplicate submission.
- `freefall_set_mode` is intended to change mode only while idle; the MCP tool documentation says only the app can grant Drive consent.
- The Windows runner rejects Drive mode with an explicit error because its headless binary has no app consent flow. Background mode is also rejected unless a specific `--private APP` target is supplied.
- The Windows runner's default is Dry-run. Its live run asks for consent to named hosted recipients before the first frame; the client also reports which hosted services receive screen, text or audio.
- The safety gate hard-denies dangerous shell text, asks for confirmation on destructive/close/send shortcuts, and asks on high-risk operations such as messages, deletion, payments and credentials. It still permits ordinary clicks and typing without a prompt, so BATMAN's stricter policy must be applied before Freefall receives a task.

### Updated F0 go/no-go tests
1. Start the Windows brain/client and MCP bridge in a disposable Windows VM; confirm `freefall_observe` returns the correct target and frame scope.
2. Confirm no client attached means dry-run only and no input reaches the desktop.
3. Run a `--private notepad` Background task and prove every frame and UI Automation read belongs to that exact process instance.
4. Verify the password field is absent from accessibility values and cannot be targeted for element actions.
5. Verify `freefall_stop` cancels an active task, the Esc-twice hook stops it, and the brain/client exit without orphan processes.
6. Verify Drive mode is refused on Windows today; BATMAN must keep the Drive option disabled until an explicit Windows consent UI is implemented and tested.
7. Verify MCP local transport cannot be reached from a non-loopback interface and the HTTP token is mandatory if HTTP is selected.

These checks are proposed acceptance steps; they have not been run by BATMAN. The upstream CI coverage is strong evidence for the tested fixture path, not a substitute for this integration spike or owner-device acceptance.
