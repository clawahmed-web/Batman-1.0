# P133 — owner-device acceptance checklist

Status: pending owner-device execution. This document is a test plan, not evidence that the checks have passed.

## Build under test
- Repository: `clawahmed-web/Batman-1.0`
- Code head tested by CI: `1bb2a831a837b851b9da8a3fffe9b2da84770291`
- PR: [#133](https://github.com/clawahmed-web/Batman-1.0/pull/133)
- Use the latest reviewed build containing this code. Record the exact app commit/build identifier before testing.
- Test both the classic HUD and the full-body VRM preview where available.

## Record the test environment
- Windows edition/build:
- CPU / RAM / GPU:
- Audio output device and driver:
- Input microphone:
- VRM model name and file hash:
- Browser/WebView version:
- BATMAN build/commit:
- Date:

## Test cases

### A. Continuous speech and normal completion
1. Start a normal assistant conversation that produces a response long enough to span multiple audio chunks.
2. Observe the classic HUD and full-body VRM mouth during the complete response.
3. Let the response finish without interrupting.
4. Confirm the mouth schedule drains and the avatar returns to its prior non-speaking state (for example LISTENING), rather than remaining open or dropping to an unrelated state.
5. Repeat with a second response immediately after the first.

Expected:
- Mouth movement follows the current speech without repeatedly restarting at chunk boundaries.
- The mouth closes after the current schedule drains.
- The next utterance starts a fresh timeline; no frames from the previous utterance reappear.

### B. Interrupt and immediate restart
1. Start a long spoken response.
2. Interrupt while the response is actively audible.
3. Immediately send a new request and let the assistant speak again.
4. Repeat at least five times, varying the interruption point (early, middle and near the end).

Expected:
- Old queued mouth frames are not replayed after the interruption.
- The new response controls the mouth from its own beginning.
- A short tail from audio already submitted to the physical output device may still be heard; that is the documented device-buffer limitation, not proof that stale queued chunks were replayed.
- No frozen-open mouth remains after stop.

### C. Rapid stop/start stress
1. Repeat a speak → interrupt → speak cycle with minimal pauses for ten cycles.
2. Include one cycle where the next response begins while the previous output device buffer is still draining.

Expected:
- No previous-generation mouth movement appears during the new response.
- No crash, deadlock, stuck SPEAKING state or permanently closed mouth.
- Any audible overlap is recorded separately from mouth-schedule correctness.

### D. Avatar replacement during speech
1. Start a long spoken response in the full-body VRM preview.
2. While speaking, load a different compatible VRM model.
3. Repeat once with a deliberately invalid or unsupported replacement file, if safe to do so.

Expected:
- The old model does not receive new viseme frames after replacement.
- The replacement begins with a clean mouth schedule.
- A failed replacement leaves the existing avatar usable, where that is the established load behavior.
- No stale callbacks, visible disposed geometry or persistent browser errors appear.

### E. Preview reload and close
1. Open the VRM preview, speak, then reload the preview.
2. Repeat and close the preview while speaking.
3. Reopen the preview and start a new response.

Expected:
- No stale viseme schedule survives reload or close.
- The newly loaded page receives the current generation before accepting new frames.
- No stale model or animation loop continues after page teardown.

### F. Reconnect during/after speech
1. Start speech and trigger a normal connection loss/reconnect using the application's supported controls or test environment.
2. After reconnect, request a new spoken response.

Expected:
- The new session uses a newer generation.
- No old queued speech or viseme schedule is replayed into the new session.
- The assistant returns to a usable state after reconnect.

### G. State transitions and silence
1. Complete speech normally, interrupt speech, and test the application's mute/standby transition.
2. Test a response with no usable viseme frames (for example, very short or silent output) if reproducible.

Expected:
- Every exit from SPEAKING clears the active mouth schedule.
- The avatar's non-speaking state is restored correctly.
- No invalid frame or empty batch causes a crash.

## Result log

| Case | Classic HUD | Full-body VRM | Evidence / notes |
|---|---|---|---|
| A. Continuous speech | Pending | Pending | |
| B. Interrupt/restart | Pending | Pending | |
| C. Rapid stop/start | Pending | Pending | |
| D. Avatar replacement | N/A | Pending | |
| E. Preview reload/close | N/A | Pending | |
| F. Reconnect | Pending | Pending | |
| G. State/silence | Pending | Pending | |

## Acceptance decision
- Mark each case Pass / Fail / Blocked only after executing it on the owner device.
- Attach short screen recordings or logs with secrets, tokens and private conversation content removed.
- Record failures with the case, reproduction steps, expected behavior, actual behavior and app commit.
- Do not mark P133 fully accepted from CI alone. CI validates the automated contract on Ubuntu and Windows; it does not prove physical speaker timing, Arabic lip-sync quality, GPU/WebGL appearance or owner-device behavior.
