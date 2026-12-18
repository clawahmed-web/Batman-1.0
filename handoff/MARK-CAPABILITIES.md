# What the public MARK code can do

This review covers [FatihMakes/Mark-LVIII at 87ae1c6](https://github.com/FatihMakes/Mark-LVIII/tree/87ae1c6c50acbbee19020fe646b0f04512a70635). The last column describes possible BATMAN work. These ideas do not change the approved Alpha sequence.

## Phone and PC power

| Area | Evidence in the public tree | What BATMAN still needs |
| --- | --- | --- |
| Phone remote | The desktop serves a [browser dashboard](../app/dashboard/static/app.html) with QR pairing, text commands, session status, file sharing and a microphone path into Gemini Live. [The server](../app/dashboard/server.py) and a desktop session have to be available. | Verify pairing and revocation across two real devices. Use a trusted secure connection for microphone access. No native Android client was present in the reviewed tree. |
| With the laptop off | [The cloud module](../app/core/cloud.py) defines a separate server, scheduled tasks, Telegram handover and a desktop connection. Its deployment manifest requires plugins/_telegram_ops.py and plugins/telegram_remote.py. Both are absent. The desktop cloud_agent plugin is absent too. [Phone approvals](../app/core/phonegate.py) are stubbed. | Give the Android app its own local model and memory, with an optional online provider for heavier requests. Synchronize approved state later. Keep PC commands unavailable until that PC is awake and authenticated. |
| Wake | The dashboard wake action targets an existing assistant process. The separate cloud module can construct a Wake-on-LAN packet or ask a relay to send one and wait for the desktop to check in. | Pair one home relay with the phone privately. Confirm device identity and report power-on success only on a fresh check-in. Require a separate user login or approval for access to protected data. |

The phone dashboard was reviewed in code. There was no phone or router test. The server packet builder was checked three times with a synthetic address and networking mocked out. It produced the expected 102-byte payload and rejected invalid input. This proves only packet formatting.

### Check a Windows laptop without changing settings

In Windows PowerShell use the following read-only commands. The first line gives the laptop model without the serial number. Read only the model name on the router label. Keep credentials and full label photos private.

```powershell
Get-CimInstance -ClassName Win32_ComputerSystem | Select-Object Manufacturer, Model
powercfg.exe /a
powercfg.exe /devicequery wake_programmable
powercfg.exe /devicequery wake_armed
Get-NetAdapterPowerManagement -ErrorAction SilentlyContinue | Select-Object Name, WakeOnMagicPacket
```

1. Check the laptop manual for Wake on LAN, the supported sleep states and whether an Ethernet dock works while asleep. Keep the charger and Ethernet connected for the first test.
2. Enable supported Wake on LAN settings in firmware and Wake on Magic Packet on the Windows Ethernet adapter. Test a local wake from sleep first. Test explicit hibernation separately when supported. Sleep capability alone cannot establish wake from full shutdown.
3. For remote use, connect the phone over a private VPN to a compatible router or an always-on device on the same home network. Have that device send the local wake request. A VPN installed only on the sleeping PC cannot do this. Keep the dashboard and wake ports off the public internet.
4. Test from mobile data and check the actual Windows login screen or a fresh authorized service heartbeat. Record sleep, hibernate and shutdown separately. Power-on alone cannot start an interactive user session on a locked PC. Leave login protection enabled.

References include [Windows power states](https://learn.microsoft.com/en-us/windows/win32/power/system-power-states), [powercfg](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/powercfg-command-line-options), [a private home relay](https://tailscale.com/blog/wake-on-lan-tailscale-upsnap) and [browser microphone requirements](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia).

## Appearance, identity and camera

| Request | Starting point | Proposed proof |
| --- | --- | --- |
| Full-body humanoid | [LOOK](../app/gui/look.py) offers Arc Core, Reactor and Face. Face uses an animated head. | Import a rigged avatar, adjust its face, clothes and pose, test lip movement and return to the existing low-power interface. |
| Change the interface while running | The existing appearance panel controls colour, panels, glow, panel glass, backdrop, motion and module visibility. | Add drag and resize, per-assistant layouts, undo, reset and persistence after restart. |
| Personalities | [Six profile records](../app/core/assistant_profiles.py) store names and personas. The current desktop still uses the inherited identity. | Verify each selected name, voice, persona, avatar and memory in live conversations. Switch repeatedly with no unintended context sharing. |
| Air gestures | The tree includes camera selection and [hand models](../app/models/hands/NOTICE.md). The upstream [README](../app/readme.md) identifies Gesture Control and Holo Desk as separate plugins. | Build independent opt-in camera controls. Pinch to select, use two hands to scale, rotate with the wrist and cancel with an open palm. Test low light, false triggers and recovery. |
| Wake by sound | [The detector](../app/core/wake_word.py) references an optional Hey Jarvis model. | Add a configurable phrase, double clap or snap pattern. Check false activations against TV, music and other speakers. A running listener and microphone permission are necessary. |
| Recognize the owner | A wake event alone gives no proof of identity. | Use optional on-device speaker matching to filter speech, with a phone biometric or Windows Hello confirmation for sensitive requests. Test recordings, imitations, noise and rejected legitimate requests. |
| Hologram | The current screen can render a holographic-style head. | A phone can display an augmented-reality avatar on a real desk. A physical image outside a screen needs suitable optical hardware. |
| Scan with a camera | Camera access alone supplies frames. | Combine overlapping views into a textured model. Flag hidden or uncertain surfaces and calibrate scale before measurements. |
| Build with hands | Tracking can provide hand positions but the editor is separate. | Place, move, rotate, resize and undo changes to virtual parts with visible tracking feedback. |
| Guide a physical build | No verified step-by-step camera workflow. | Show one instruction at a time, let the owner point to a part and pause when the view is unclear. Require confirmation before moving to the next step. |

Relevant references include [Android hand tracking](https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer), [Android microphone restrictions](https://developer.android.com/about/versions/14/changes/fgs-types-required), [NIST authentication guidance](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/), [ARCore depth](https://developers.google.com/ar/develop/c/depth/developer-guide) and [multi-view photogrammetry](https://developer.apple.com/documentation/realitykit/capturing-photographs-for-realitykit-object-capture).
