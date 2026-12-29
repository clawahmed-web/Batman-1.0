"""Least privilege per tool: what each one is allowed to touch, said out loud.

Every bundled tool in ``app/actions`` runs with whatever the app itself can do. That
means a tool that only reads a file can also delete one, and nothing anywhere says
otherwise. The matrix asks for least privilege per assistant, tool and device, and the
first half of it is writing down what each tool actually needs.

The rules:

* a tool is declared here with the capabilities it needs, and nothing else is implied;
* a capability name that is not in the vocabulary is refused, so a typo cannot quietly
  invent a permission;
* an undeclared tool is refused, not allowed by default - the answer to "what may this
  do" is never "everything";
* deleting, running commands and sending messages always need an explicit approval,
  whatever else a tool is allowed;
* the vocabulary is small on purpose: a permission nobody can explain is a permission
  nobody can review.
"""
from __future__ import annotations

READ_FILES = "read_files"
WRITE_FILES = "write_files"
DELETE_FILES = "delete_files"
RUN_COMMANDS = "run_commands"
NETWORK = "network"
SCREEN_CAPTURE = "screen_capture"
INPUT_CONTROL = "input_control"
AUDIO = "audio"
NOTIFICATIONS = "notifications"
APP_CONTROL = "app_control"
MESSAGES = "messages"

CAPABILITIES = frozenset({
    READ_FILES, WRITE_FILES, DELETE_FILES, RUN_COMMANDS, NETWORK, SCREEN_CAPTURE,
    INPUT_CONTROL, AUDIO, NOTIFICATIONS, APP_CONTROL, MESSAGES,
})

#: Whatever else a tool may do, these three are never done without a person saying yes.
DANGEROUS = frozenset({DELETE_FILES, RUN_COMMANDS, MESSAGES})

#: Tool name -> the capabilities it needs. One entry per tool in app/actions.
TOOLS = {
    "background_tasks": frozenset({NETWORK, READ_FILES, WRITE_FILES, RUN_COMMANDS}),
    "browser_control": frozenset({NETWORK, INPUT_CONTROL, SCREEN_CAPTURE}),
    "code_helper": frozenset({READ_FILES, WRITE_FILES, RUN_COMMANDS}),
    "computer_control": frozenset({INPUT_CONTROL, SCREEN_CAPTURE, APP_CONTROL}),
    "computer_settings": frozenset({INPUT_CONTROL, AUDIO, APP_CONTROL}),
    "desktop_control": frozenset({WRITE_FILES, NETWORK, APP_CONTROL}),
    "dev_agent": frozenset({READ_FILES, WRITE_FILES, RUN_COMMANDS, NETWORK}),
    "file_controller": frozenset({READ_FILES, WRITE_FILES, DELETE_FILES}),
    "file_processor": frozenset({READ_FILES, WRITE_FILES}),
    "flight_finder": frozenset({NETWORK}),
    "game_updater": frozenset({NETWORK, RUN_COMMANDS, APP_CONTROL}),
    "open_app": frozenset({APP_CONTROL}),
    "reminder": frozenset({RUN_COMMANDS, NOTIFICATIONS}),
    "routines": frozenset({NOTIFICATIONS, MESSAGES, RUN_COMMANDS}),
    "send_message": frozenset({MESSAGES, NETWORK}),
    "video_player": frozenset({AUDIO, APP_CONTROL, READ_FILES}),
    "weather_report": frozenset({NETWORK}),
    "web_search": frozenset({NETWORK}),
    "window_control": frozenset({APP_CONTROL, INPUT_CONTROL}),
    "youtube_video": frozenset({NETWORK, AUDIO, APP_CONTROL}),
}

#: Modules in app/actions that are helpers and declare no TOOL, so no capabilities.
HELPERS = frozenset({"background_monitor.py", "proactive.py", "screen_processor.py",
                     "system_monitor.py"})


class CapabilityError(RuntimeError):
    """A tool is unknown, or a capability is not in the vocabulary."""


def declared(tool: str) -> frozenset:
    """What one tool needs. An unknown tool is an error, never a blank cheque."""
    try:
        needs = TOOLS[tool]
    except KeyError as exc:
        raise CapabilityError(f"no capabilities are declared for {tool!r}") from exc
    unknown = set(needs) - CAPABILITIES
    if unknown:
        raise CapabilityError(f"{tool} is declared with unknown capabilities: "
                              + ", ".join(sorted(unknown)))
    return needs


def needs_approval(tool: str) -> bool:
    """True when the tool does anything in the dangerous set."""
    return bool(declared(tool) & DANGEROUS)


def allows(tool: str, granted) -> dict:
    """Whether a caller holding ``granted`` may run this tool, and what it is missing."""
    needs = declared(tool)
    held = {str(item) for item in (granted or ())}
    missing = sorted(needs - held)
    return {
        "tool": tool,
        "allowed": not missing,
        "needs": sorted(needs),
        "missing": missing,
        "needs_approval": bool(needs & DANGEROUS),
    }


def report() -> dict:
    """The whole policy in one place: how many tools, which are dangerous, what is unused."""
    dangerous = sorted(tool for tool in TOOLS if TOOLS[tool] & DANGEROUS)
    unused = sorted(CAPABILITIES - set().union(*TOOLS.values()) if TOOLS else set())
    return {
        "tools": len(TOOLS),
        "capabilities": len(CAPABILITIES),
        "dangerous_tools": dangerous,
        "unused_capabilities": unused,
    }
