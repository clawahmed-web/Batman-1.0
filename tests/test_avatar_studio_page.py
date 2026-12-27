"""The studio page and the files it asks for have to stay in step.

The page is a static file served by the loopback server, so nothing checks its
paths at build time: rename an asset or drop a function and the page simply
shows an empty frame. These checks read the page and assert that every path it
asks for exists, that the server routes each of those paths, and that the camera
API the dialog calls is still defined.

Failures report the file and what was missing, never the page itself: the page
is 650 lines and an assertion that prints it buries the reason.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "app" / "dashboard" / "static" / "avatar_studio.html"
SERVER = ROOT / "app" / "core" / "avatar_creator_server.py"
DIALOG = ROOT / "app" / "gui" / "avatar_creator.py"
ASSETS = ROOT / "app" / "dashboard" / "static" / "avatar"


class AvatarStudioPageTests(unittest.TestCase):
    def setUp(self):
        self.page = PAGE.read_text(encoding="utf-8")
        self.server = SERVER.read_text(encoding="utf-8")

    def test_the_body_it_asks_for_is_in_the_repository(self):
        self.assertTrue('const BODY_URL = "/studio/body/avatar_real.glb"' in self.page,
                        "the page no longer asks for the committed body")
        body = ASSETS / "avatar_real.glb"
        self.assertTrue(body.is_file(), "app/dashboard/static/avatar/avatar_real.glb is missing")
        self.assertGreater(body.stat().st_size, 1_000_000)

    def test_every_skin_it_can_load_exists(self):
        skins = sorted(ASSETS.glob("skins/*.jpg"))
        self.assertGreaterEqual(len(skins), 4)
        for skin in skins:
            with self.subTest(skin=skin.name):
                self.assertTrue(skin.name in self.page, f"{skin.name} is not referenced")

    def test_the_draco_decoder_is_shipped_beside_the_body(self):
        for name in ("DRACOLoader.js", "draco_decoder.js", "draco_decoder.wasm",
                     "draco_wasm_wrapper.js"):
            with self.subTest(file=name):
                self.assertTrue((ASSETS / "draco" / name).is_file(), f"{name} is missing")
        self.assertTrue('const DRACO_DECODER = "/studio/body/draco/"' in self.page,
                        "the page no longer points at the shipped decoder")

    def test_the_server_routes_what_the_page_asks_for(self):
        for route in ('"/studio/body/avatar_real.glb"', '"/studio/body/skins/"',
                      '"/studio/body/draco/"', '"/studio/"'):
            with self.subTest(route=route):
                self.assertTrue(route in self.server, f"the server does not route {route}")

    def test_the_camera_api_the_dialog_calls_still_exists(self):
        self.assertTrue("window.studio = {" in self.page, "window.studio is not defined")
        self.assertRegex(self.page, r"view\(where\)")
        for target in ("face", "upper", "full"):
            with self.subTest(target=target):
                quoted = f'"{target}"' in self.page or f"'{target}'" in self.page
                self.assertTrue(quoted, f"the page no longer knows the {target} view")
        dialog = DIALOG.read_text(encoding="utf-8")
        self.assertTrue("window.studio && window.studio.view(" in dialog,
                        "the dialog no longer calls the camera API")

    def test_the_page_never_reaches_for_a_third_party_origin(self):
        hosts = set(re.findall(r"https?://([^/\"'\s]+)", self.page))
        external = {host for host in hosts
                    if "127.0.0.1" not in host and "localhost" not in host}
        self.assertEqual(external, set(), "the studio must load only from the loopback server")


if __name__ == "__main__":
    unittest.main()
