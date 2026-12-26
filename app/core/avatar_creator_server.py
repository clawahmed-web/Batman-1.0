"""Loopback-only static server for the local avatar creator and VRM preview."""
from __future__ import annotations

from functools import partial
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import unquote, urlsplit

from core.avatar_model_store import AvatarModelStore
from core.avatar_asset_catalog import AvatarAssetCatalog
from core.avatar_profiles import AvatarProfileStore
from core.paths import config_dir


class _LocalAvatarHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, preview_file=None, studio_file=None, model_store=None, appearance_store=None, asset_catalog=None, **kwargs):
        self.preview_file = Path(preview_file)
        self.studio_file = Path(studio_file) if studio_file else None
        self.model_store = model_store
        self.appearance_store = appearance_store
        self.asset_catalog = asset_catalog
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

        if parsed.path.startswith("/accessories/") and parsed.path.endswith(".json"):
            profile_id = unquote(parsed.path[len("/accessories/"):-len(".json")])
            try:
                metadata = self.model_store.metadata(profile_id)
                if not metadata or not metadata.get("sha256"):
                    raise ValueError("No active VRM model for this profile")
                records = self.asset_catalog.list_assets(profile_id)
                model_hash = metadata.get("sha256")
                eligible = [record for record in records
                            if record.get("compatible_model_sha256") == model_hash and model_hash]
                payload = json.dumps(eligible, separators=(",", ":")).encode("utf-8")
            except (ValueError, OSError, TypeError):
                self.send_error(404)
                return
            self._send_bytes(payload, "application/json; charset=utf-8")
            return
        if parsed.path.startswith("/accessories/") and parsed.path.endswith(".glb"):
            parts = parsed.path[len("/accessories/"):].split("/")
            if len(parts) != 2:
                self.send_error(404)
                return
            profile_id, asset_file = unquote(parts[0]), unquote(parts[1])
            if not asset_file.endswith(".glb"):
                self.send_error(404)
                return
            asset_id = asset_file[:-4]
            try:
                records = self.asset_catalog.list_assets(profile_id)
                record = next((item for item in records if item.get("asset_id") == asset_id), None)
                metadata = self.model_store.metadata(profile_id)
                if not record or not metadata or record.get("compatible_model_sha256") != metadata.get("sha256"):
                    raise ValueError("Accessory is not compatible with the active VRM")
                payload = (self.asset_catalog.root / profile_id / asset_file).read_bytes()
            except (ValueError, OSError, StopIteration):
                self.send_error(404)
                return
            self._send_bytes(payload, "model/gltf-binary")
            return
        if parsed.path == "/studio/body/avatar_real.glb":
            body_file = Path(__file__).resolve().parents[1] / "dashboard" / "static" / "avatar" / "avatar_real.glb"
            if not body_file.is_file():
                self.send_error(404)
                return
            self._send_bytes(body_file.read_bytes(), "model/gltf-binary")
            return
        if parsed.path.startswith("/studio/body/skins/") and parsed.path.endswith(".jpg"):
            skins_dir = Path(__file__).resolve().parents[1] / "dashboard" / "static" / "avatar" / "skins"
            skin_file = skins_dir / unquote(parsed.path[len("/studio/body/skins/"):])
            if not skin_file.is_file() or skin_file.parent != skins_dir:
                self.send_error(404)
                return
            self._send_bytes(skin_file.read_bytes(), "image/jpeg")
            return
        if parsed.path.startswith("/studio/body/draco/"):
            draco_dir = Path(__file__).resolve().parents[1] / "dashboard" / "static" / "avatar" / "draco"
            draco_file = draco_dir / unquote(parsed.path[len("/studio/body/draco/"):])
            if not draco_file.is_file() or draco_file.parent != draco_dir:
                self.send_error(404)
                return
            content_type = "application/wasm" if draco_file.suffix == ".wasm" else "text/javascript; charset=utf-8"
            self._send_bytes(draco_file.read_bytes(), content_type)
            return
        if parsed.path in ("/studio/", "/studio/index.html"):
            if self.studio_file is None or not self.studio_file.is_file():
                self.send_error(404)
                return
            self._send_bytes(self.studio_file.read_bytes(), "text/html; charset=utf-8")
            return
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
                payload = json.dumps(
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

    def __init__(self, installer, model_store=None, appearance_store=None, asset_catalog=None):
        self.installer = installer
        self.model_store = model_store or AvatarModelStore()
        self.appearance_store = appearance_store or AvatarProfileStore(config_dir())
        self.asset_catalog = asset_catalog or AvatarAssetCatalog(config_dir() / "avatars" / "accessories", self.appearance_store.allowed_profiles)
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
        studio_file = Path(__file__).resolve().parents[1] / "dashboard" / "static" / "avatar_studio.html"
        if not studio_file.is_file():
            raise RuntimeError("The live avatar studio page is missing.")
        handler = partial(
            _LocalAvatarHandler,
            directory=str(web_root),
            preview_file=preview_file,
            studio_file=studio_file,
            model_store=self.model_store,
            appearance_store=self.appearance_store,
            asset_catalog=self.asset_catalog,
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        server.daemon_threads = True
        self._server = server
        self._thread = Thread(target=server.serve_forever, name="BatmanAvatarCreator", daemon=True)
        self._thread.start()
        return self.url

    def studio_url(self) -> str:
        """The live hologram studio: the bundled body, no VRM needed."""
        if self._server is None:
            raise RuntimeError("Start the local avatar server before opening the studio.")
        return f"http://127.0.0.1:{self._server.server_port}/studio/"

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
