"""Loopback-only static server for the optional local avatar creator."""
from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


class _LocalAvatarHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass

    def list_directory(self, _path):
        self.send_error(404)
        return None


class AvatarCreatorServer:
    """Serve only the installed editor web root on an ephemeral loopback port."""

    def __init__(self, installer):
        self.installer = installer
        self._server = None
        self._thread = None

    @property
    def url(self) -> str | None:
        if self._server is None:
            return None
        return f"http://127.0.0.1:{self._server.server_port}/editor/"

    def start(self) -> str:
        if self._server is not None:
            return self.url
        entrypoint = self.installer.editor_entrypoint()
        if entrypoint is None or not entrypoint.is_file():
            raise RuntimeError("Install the optional avatar creator pack first.")
        web_root = entrypoint.parent.parent
        if not (web_root / "assets" / "index.json").is_file():
            raise RuntimeError("Avatar creator assets are incomplete.")
        handler = partial(_LocalAvatarHandler, directory=str(web_root))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        server.daemon_threads = True
        self._server = server
        self._thread = Thread(target=server.serve_forever, name="BatmanAvatarCreator", daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        server, thread = self._server, self._thread
        self._server = None
        self._thread = None
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)

    close = stop
