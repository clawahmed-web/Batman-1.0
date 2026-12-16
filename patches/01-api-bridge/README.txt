MARK LVIII - Windows installation helper (unofficial)
Original author: FatihMakes
Original project: https://github.com/FatihMakes/Mark-LVIII
Original license: CC BY-NC 4.0 (personal/noncommercial use).

1. Install Python 3.12 if needed: https://www.python.org/downloads/windows/
2. Extract this ZIP, then double-click Install-Mark.cmd.
3. Internet is required to download the original source and dependencies.
4. After successful installation, use MARK LVIII on the desktop or
   %LOCALAPPDATA%\Mark-LVIII\Launch-Mark.cmd.
5. Select an engine in the app. Gemini needs an API key and internet.
   For offline usage, download and configure local LLM and speech models.

This helper installs the original main branch at download time; it does not
bundle the source, an EXE, Python, or optional Academy plugins. No administrator
rights should be required for the default per-user installation. Existing source
and configuration are preserved on retries. It does not modify other projects.
The Python helper was checked locally, but Windows installation and original
application runtime were not tested in the authoring environment.

External API Bridge v1.0 (independent original plugin)
----------------------------------------------------
New install: Install-Mark.cmd also installs the bridge.
Existing install made with this helper: close MARK and run Add-Bridge.cmd.
Edit %LOCALAPPDATA%\Mark-LVIII\bridge-services.json in Notepad.
Enable only services you trust. All examples are disabled initially.
Use a fixed HTTPS endpoint, GET or explicitly approved read-only POST,
allowed_fields for model inputs, fixed_fields for constants. The plugin
never accepts URLs or API keys from the assistant. Do not configure
write/delete/payment/control endpoints. POST examples are intended only
for read-only or inference APIs. Inference may cost money.
Set the named API key as a Windows user environment variable using Windows
Environment Variables settings (never send the key in chat). Restart MARK
and, if needed, sign out/in to pick up the environment. Secrets are not
included in this ZIP. The key is available to processes under your account.
Say: 'List external API services' or 'Use the weather external API for
latitude 30.04 and longitude 31.24'. Use the correct configured service ID.
The OpenAI example lists available models; it does not replace MARK's
conversation provider. For model selection use MARK's ENGINE & PROVIDERS.
No inbound server or remote computer control is exposed by the bridge.
No OAuth, streaming, or arbitrary request methods in this release.
Bridge responses may contain untrusted content. Only send non-sensitive
information you have explicitly approved for the selected provider.
The bridge is tested with simulated HTTP responses; actual Windows MARK
runtime and live external API calls have not been verified here.
