"""Loopback-only static server for the local avatar creator and VRM preview."""
from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import unquote, urlsplit

from core.avatar_model_store import AvatarModelStore
from core.avatar_profiles import AvatarProfileStore
from core.paths import config_dir


class _LocalAvatarHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, preview_file=None, model_store=None, appearance_store=None, **kwargs):
        self.preview_file = Path(preview_file)
        self.model_store = model_store
        self.appearance_store = appearance_store
        super().__init__(*args, **kwargs)

    def log_message(self, _format, *_args):
        pass

    def list_directory(self, _path):
        self.send_error(404)
        return None

    def _send_bytes(self, payload: bytes, content_type: str):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path == "/preview/":
            if not self.preview_file.is_file():
                self.send_error(404)
                return
            self._send_bytes(self.preview_file.read_bytes(), "text/html; charset=utf-8")
            return
        if parsed.path.startswith("/models/") and parsed.path.endswith(".vrm"):
            profile_id = unquote(parsed.path[len("/models/"):-len(".vrm")])
            try:
                payload = self.model_store.load(profile_id)
            except (ValueError, OSError):
                payload = None
            if payload is None:
                self.send_error(404)
                return
            self._send_bytes(payload, "model/gltf-binary")
            return
        if parsed.path.startswith("/appearance/") and parsed.path.endswith(".json"):
            profile_id = unquote(parsed.path[len("/appearance/"):-len(".json")])
            try:
                appearance = self.appearance_store.load(profile_id)
                payload = __import__("json").dumps(
                    appearance.to_dict(), ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8")
            except (ValueError, OSError, TypeError):
                self.send_error(404)
                return
            self._send_bytes(payload, "application/json; charset=utf-8")
            return
        super().do_GET()


class AvatarCreatorServer:
    """Serve the installed editor and selected VRM preview on an ephemeral loopback port."""

    def __init__(self, installer, model_store=None, appearance_store=None):
        self.installer = installer
        self.model_store = model_store or AvatarModelStore()
        self.appearance_store = appearance_store or AvatarProfileStore(config_dir())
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
        preview_file = Path(__file__).resolve().parents[1] / "dashboard" / "static" / "avatar_preview.html"
        if not preview_file.is_file():
            raise RuntimeError("The local VRM preview page is missing.")
        handler = partial(
            _LocalAvatarHandler,
            directory=str(web_root),
            preview_file=preview_file,
            model_store=self.model_store,
            appearance_store=self.appearance_store,
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        server.daemon_threads = True
        self._server = server
        self._thread = Thread(target=server.serve_forever, name="BatmanAvatarCreator", daemon=True)
        self._thread.start()
        return self.url

    def preview_url(self, profile_id: str) -> str:
        if self._server is None:
            raise RuntimeError("Start the local avatar server before opening a preview.")
        if not self.model_store.has_model(profile_id):
            raise RuntimeError("Import a VRM model for this assistant first.")
        return f"http://127.0.0.1:{self._server.server_port}/preview/?profile={profile_id}"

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
