"""Real tabs in a browser on this machine: open them, switch between them, close them.

Ahmed corrected this on 31 Dec, in his own words: when he asks for something the assistant should
open *pages* - "a Chrome tab on Wikipedia, another Chrome tab on its picture" - not a results screen
drawn inside the program. The corner screen (gui/corner_companion.py) stays as it is, but it is not
this: the tabs have to be real tabs in a real browser, and the character stays small in the corner
as the frame that drives them.

HOW A TAB IS OPENED AND DRIVEN
    Chrome and Edge answer a small HTTP API when they are started with --remote-debugging-port:
    PUT /json/new?url=… opens a tab, GET /json/list says what is open, GET /json/activate/<id>
    brings one to the front, GET /json/close/<id> closes it. That is the whole mechanism, and it is
    deliberately plain HTTP: no websocket, no driver binary, nothing to install.

    So `connect()` looks for a browser already answering on the port (the one this module started
    last time), and if there is none it starts one on its own profile and waits for it. The profile
    is separate on purpose - Chrome refuses the debugging port on the person's normal profile, and
    taking over his signed-in profile would be a much bigger thing than opening a tab.

WHAT IT WILL NOT DO
    * It will not open a page that is not http or https. A search answer is text from the internet;
      a `javascript:` or `file:` URL arriving from there and being opened is the kind of thing that
      turns a search result into code on the machine.
    * It will not claim control it does not have. When no Chrome or Edge is found, it opens the
      first address with the system browser and says so in the result (`mode` is "system"), because
      "opened but cannot switch or close" is a true answer and a pretend tab list is not.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

# 9222 is the port everybody else uses for this, which makes it the port most likely to be already
# taken by somebody's own debugging session. A tab manager that attaches to a stranger's browser is
# worse than one that starts its own, so this picks a number of its own.
DEFAULT_PORT = 9333
DEFAULT_LIMIT = 5
_START_TIMEOUT = 12.0


class TabError(RuntimeError):
    """A tab could not be opened, found, switched to or closed."""


@dataclass(frozen=True)
class Tab:
    """One open tab: what it is showing, and the id the browser knows it by."""

    id: str
    url: str
    title: str = ""

    def as_dict(self) -> dict:
        return {"id": self.id, "url": self.url, "title": self.title}


class HttpTransport:
    """The browser's own HTTP API, as the only thing `Tabs` talks to.

    Kept this thin so the tab logic can be tested without a browser: the tests hand `Tabs` a fake
    with the same two methods and every open/switch/close decision is exercised for real.
    """

    def __init__(self, port: int = DEFAULT_PORT, timeout: float = 5.0):
        if not isinstance(port, int) or not 1 <= port <= 65535:
            raise TabError("a browser port is a number between 1 and 65535")
        self.port = port
        self.timeout = timeout

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def request(self, method: str, path: str):
        url = f"{self.base}{path}"
        request = urllib.request.Request(url, method=method.upper())
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as answer:
                body = answer.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:                      # a real answer, just not a happy one
            raise TabError(f"the browser answered {exc.code} for {path}") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise TabError(f"no browser is answering on port {self.port}") from exc
        body = body.strip()
        if not body:
            return None
        try:
            return json.loads(body)
        except ValueError:
            return body


def checked_url(url: str) -> str:
    """The address if it is one a browser may be pointed at, or TabError."""
    text = str(url or "").strip()
    if not text:
        raise TabError("a tab needs an address")
    parsed = urllib.parse.urlsplit(text)
    if parsed.scheme.lower() not in ("http", "https"):
        raise TabError(f"{parsed.scheme or 'that'} is not something a tab opens")
    if not parsed.netloc:
        raise TabError("that address has no site in it")
    return text


class Tabs:
    """The tabs of one browser, driven through `transport`."""

    def __init__(self, transport, *, limit: int = DEFAULT_LIMIT):
        self.transport = transport
        self.limit = int(limit)
        if self.limit < 1:
            raise TabError("a tab limit is at least one")

    def list(self) -> list:
        """The tabs that are really open, in the browser's own order."""
        answer = self.transport.request("GET", "/json/list")
        if not isinstance(answer, list):
            raise TabError("the browser did not say what is open")
        tabs = []
        for item in answer:
            if not isinstance(item, dict) or item.get("type") != "page":
                continue
            tabs.append(Tab(id=str(item.get("id") or ""),
                            url=str(item.get("url") or ""),
                            title=str(item.get("title") or "")))
        return [tab for tab in tabs if tab.id]

    def open(self, url: str) -> Tab:
        address = checked_url(url)
        answer = self.transport.request("PUT", "/json/new?" + urllib.parse.urlencode({"url": address}))
        if not isinstance(answer, dict) or not answer.get("id"):
            raise TabError("the browser did not open a tab")
        return Tab(id=str(answer["id"]), url=str(answer.get("url") or address),
                   title=str(answer.get("title") or ""))

    def switch(self, tab_id: str) -> None:
        if not str(tab_id or "").strip():
            raise TabError("switching to a tab needs its id")
        self.transport.request("GET", f"/json/activate/{urllib.parse.quote(str(tab_id), safe='')}")

    def close(self, tab_id: str) -> None:
        if not str(tab_id or "").strip():
            raise TabError("closing a tab needs its id")
        self.transport.request("GET", f"/json/close/{urllib.parse.quote(str(tab_id), safe='')}")

    def open_many(self, urls) -> list:
        """Open up to `limit` addresses, in order, and stop quietly at the limit."""
        opened = []
        for url in urls or ():
            if len(opened) >= self.limit:
                break
            try:
                opened.append(self.open(url))
            except TabError:
                continue        # one bad address does not take the rest of the answer with it
        return opened

    def close_all(self, keep=()) -> int:
        """Close the tabs this manager opened, or every tab when nothing is kept."""
        keep_ids = {str(item) for item in keep or ()}
        closed = 0
        for tab in self.list():
            if tab.id in keep_ids:
                continue
            try:
                self.close(tab.id)
                closed += 1
            except TabError:
                continue
        return closed

    def switch_to_index(self, index: int) -> Tab:
        """Bring the tab at `index` (counting from one, as a person says it) to the front."""
        tabs = self.list()
        if not tabs:
            raise TabError("there is no tab to switch to")
        if not isinstance(index, int) or not 1 <= index <= len(tabs):
            raise TabError(f"there is no tab number {index}")
        self.switch(tabs[index - 1].id)
        return tabs[index - 1]


# ---------------------------------------------------------------- the browser itself

_WINDOWS_CANDIDATES = (
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
    r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
)
_MAC_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)
_LINUX_NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")


def find_browser() -> str:
    """The path to a browser that can be driven, or "" when this machine has none."""
    override = os.environ.get("BATMAN_BROWSER", "").strip()
    if override:
        return override if Path(override).exists() or shutil.which(override) else ""
    if sys.platform.startswith("win"):
        for candidate in _WINDOWS_CANDIDATES:
            path = os.path.expandvars(candidate)
            if Path(path).exists():
                return path
        for name in ("chrome", "msedge"):
            found = shutil.which(name)
            if found:
                return found
        return ""
    if sys.platform == "darwin":
        for path in _MAC_CANDIDATES:
            if Path(path).exists():
                return path
        return ""
    for name in _LINUX_NAMES:
        found = shutil.which(name)
        if found:
            return found
    return ""


def profile_dir(port: int = DEFAULT_PORT) -> Path:
    """Where the driven browser keeps its own profile. Never the person's own."""
    root = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or temp_root()
    return Path(root) / "Batman" / f"browser-tabs-{port}"


def temp_root() -> str:
    import tempfile

    return tempfile.gettempdir()


def launch(port: int = DEFAULT_PORT, *, browser: str = "", wait: float = _START_TIMEOUT):
    """Start a browser this module can drive, and wait until it answers."""
    executable = browser or find_browser()
    if not executable:
        raise TabError("no Chrome or Edge on this machine to open tabs in")
    profile = profile_dir(port)
    profile.mkdir(parents=True, exist_ok=True)
    args = [
        executable,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "--new-window",
    ]
    kwargs = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = 0x00000008 | 0x00000200      # DETACHED_PROCESS | NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen(args, **kwargs)
    except OSError as exc:
        raise TabError(f"the browser would not start: {exc}") from exc
    deadline = time.monotonic() + max(1.0, float(wait))
    transport = HttpTransport(port)
    while time.monotonic() < deadline:
        try:
            transport.request("GET", "/json/version")
            return transport
        except TabError:
            time.sleep(0.2)
    raise TabError("the browser started but is not answering yet")


def connect(port: int = DEFAULT_PORT, *, browser: str = "") -> Tabs:
    """A `Tabs` for the browser on `port`, starting one when nothing answers there."""
    transport = HttpTransport(port)
    try:
        transport.request("GET", "/json/version")
    except TabError:
        transport = launch(port, browser=browser)
    return Tabs(transport)


# ---------------------------------------------------------------- turning an answer into tabs

_LOCAL_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1", "[::1]")


def _points_at_this_machine(address: str) -> bool:
    """Whether an address from an answer aims at a service running on this computer.

    A tab opened on 127.0.0.1 is a request to whatever is listening there, sent with the person's
    own machine behind it. Search answers are text from the internet, so a local address in one is
    not something this opens. An address a person typed is a different matter and is not filtered.
    """
    host = (urllib.parse.urlsplit(address).hostname or "").lower()
    return host in _LOCAL_HOSTS or host.endswith(".localhost")


def urls_in(text: str, *, limit: int = 4) -> list:
    """The web addresses a search answer actually cites, in the order it cites them."""
    found = []
    for word in str(text or "").split():
        candidate = word.strip("()[]<>,.;\"'")
        if not candidate.lower().startswith(("http://", "https://")):
            continue
        try:
            address = checked_url(candidate)
        except TabError:
            continue
        if _points_at_this_machine(address):
            continue
        if address not in found:
            found.append(address)
        if len(found) >= max(1, int(limit)):
            break
    return found


def wikipedia_url(query: str) -> str:
    """The Wikipedia search for a query, in Arabic when the query is Arabic."""
    text = str(query or "").strip()
    if not text:
        raise TabError("a Wikipedia tab needs something to look for")
    arabic = any("\u0600" <= char <= "\u06ff" for char in text)
    host = "ar.wikipedia.org" if arabic else "en.wikipedia.org"
    return f"https://{host}/w/index.php?" + urllib.parse.urlencode({"search": text})


def images_url(query: str) -> str:
    """A picture search for the same query, as a page a browser opens."""
    text = str(query or "").strip()
    if not text:
        raise TabError("a pictures tab needs something to look for")
    return "https://www.google.com/search?" + urllib.parse.urlencode({"tbm": "isch", "q": text})


def tabs_for(query: str, text: str = "", *, limit: int = DEFAULT_LIMIT,
             images: bool = True, wikipedia: bool = True) -> list:
    """The addresses to open for one answer: what it cites, then Wikipedia, then pictures."""
    addresses = list(urls_in(text, limit=max(1, limit - 2)))
    if wikipedia and len(addresses) < limit:
        try:
            page = wikipedia_url(query)
        except TabError:
            page = ""
        if page and not any("wikipedia.org" in address for address in addresses):
            addresses.append(page)
    if images and len(addresses) < limit:
        try:
            addresses.append(images_url(query))
        except TabError:
            pass
    return addresses[:limit]


def open_results(query: str, text: str = "", *, limit: int = DEFAULT_LIMIT,
                 port: int = DEFAULT_PORT, browser: str = "") -> dict:
    """Open the answer as real browser tabs. Says which kind of opening it managed.

    `mode` is "controlled" when the tabs are real and can be switched and closed, "system" when
    only the first address could be handed to the system browser, and "none" when nothing opened.
    """
    addresses = tabs_for(query, text, limit=limit)
    if not addresses:
        return {"mode": "none", "tabs": [], "why": "nothing in the answer to open"}
    try:
        tabs = connect(port, browser=browser)
    except TabError as exc:
        import webbrowser

        try:
            opened = webbrowser.open(addresses[0])
        except Exception:                                        # noqa: BLE001 — a browser that is not there
            opened = False
        return {"mode": "system" if opened else "none", "tabs": [{"url": addresses[0]}],
                "why": str(exc)}
    opened = tabs.open_many(addresses)
    return {"mode": "controlled" if opened else "none", "tabs": [tab.as_dict() for tab in opened]}
