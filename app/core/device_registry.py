"""The devices this assistant actually knows about, and the honest count when that is one.

The status board had a `devices` section with no source, so it said "unknown - no source for this
section" while the app knew two true things: which machine it is running on, and whether a server
was ever paired. A section that says "unknown" about something the app knows is as misleading as a
zero, so this is the source.

What it does not do is invent devices. There is no phone pairing yet, so a machine that has never
been paired reports exactly one device - this one - and says the list is what it knows, not what
exists. The pairing code is never printed: it carries a secret and a fingerprint, so only the
address it points at comes out.
"""
from __future__ import annotations

import platform
import socket

#: The plugin config the cloud link is saved under.
LINK_NAMESPACE = "cloud_agent"


def this_machine() -> dict:
    """The machine this is running on, measured rather than assumed."""
    return {"name": socket.gethostname(), "kind": "this machine",
            "platform": platform.system() or "unknown"}


def link_address(code: str) -> str:
    """The address a pairing code points at, without the secret or the fingerprint."""
    from core import cloud
    parsed = cloud.parse_pair_code(code)
    return f"{parsed['host']}:{parsed['port']}"


def cloud_link(get_config=None) -> dict:
    """Whether the assistant has a server of its own, and where it is."""
    if get_config is None:
        def get_config():
            from memory.config_manager import get_plugin_config
            return get_plugin_config(LINK_NAMESPACE) or {}

    try:
        saved = get_config() or {}
    except Exception as exc:                              # noqa: BLE001 — the board says why
        return {"paired": False, "reason": f"the cloud settings could not be read: {exc}"}

    code = str(saved.get("pair_code") or "").strip()
    if not code:
        return {"paired": False, "reason": "no server has been paired"}
    try:
        return {"paired": True, "address": link_address(code)}
    except ValueError:
        # A saved code that does not parse is still a saved link, but its address is unknown.
        return {"paired": True, "address": "", "reason": "the saved pairing code cannot be read"}


def report(get_config=None) -> dict:
    """Every device the app knows about, and a line saying what the list means."""
    devices = [this_machine()]
    link = cloud_link(get_config)
    if link.get("paired"):
        devices.append({"name": link.get("address") or "a paired server", "kind": "server"})
    body = {"count": len(devices), "devices": devices, "link": link,
            "note": "this is every device the app knows about, not every device that exists"}
    return body
