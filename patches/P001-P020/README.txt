MARK LVIII standalone | Patch batch 001–020 | preview 1

Close MARK completely before running Install-Patch.cmd. Extract the entire ZIP first.
The installer uses the existing Python environment. No downloads, administrator access,
GitHub changes or reinstallation are required. It checks the installed GUI anchor before
writing, compiles source, backs up modified code and retains existing bridge services,
Gemini/Ollama settings and avatar files. Restart MARK using its existing launcher.

Type these commands directly in the MARK COMMAND field (not in Windows CMD):
  /mark help
  /mark mkdir "Test Folder"
  /mark list
  /mark create "Test Folder/note.txt" "Hello"
  /mark read "Test Folder/note.txt"
  /mark stat "Test Folder"
  /mark open_url https://example.com
  /mark services
  /mark weather 30.04 31.24

Workspace: %LOCALAPPDATA%\Mark-LVIII\Workspace
For exported messages, place a UTF-8 chat.txt file in Workspace, then use:
  /mark find_message "chat.txt" "Hello"
This searches the exported file, not the live inbox. It is NOT proof of delivery.
The weather service must be enabled in existing bridge-services.json.
Browser acceptance does not prove the page loaded. Direct commands return results in
MARK's activity log, not spoken replies, and work independently of model connectivity.
Do not put passwords, API keys or confidential material into the COMMAND field.

Optional workspace model permission: open mark-tools-policy.json in the MARK root.
The model_read and model_write flags default to false. Only change them if you want the
model to access the workspace. Keep sensitive files outside it. This is a scoped policy
for mark_workspace ONLY, not a global sandbox for the pre-existing MARK tools. Existing
MARK permissions are unchanged. Direct typed commands use the same workspace boundary;
no deletes, overwrite, shell execution, or background message sending were added.
The audit logs action names/statuses only; normal MARK UI history still logs typed text.

Troubleshooting: if the installer reports unsupported GUI revision, do NOT force it.
Send the error and a copy of gui/window.py (no keys). If /mark help works but a natural
language tool call fails, send the exact provider/error. The direct command route bypasses
model tool selection; the original 'Wrong Entry Method' root cause is not confirmed.
Run Undo-Patch.cmd with MARK closed to restore code, leaving user data/config in place.
Undo refuses if later edits have changed a patched code file. Backups live under
patch-backups/MARK-P001-020. Do not delete backups before confirming the update.

Tests: 29 local unit/integration-fixture tests passed; browser and network mocked.
Windows GUI, actual installed revision, native model tool calling and live API execution
were not tested here. No upstream repository or other project was modified.
