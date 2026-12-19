import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from core.avatar_creator_server import AvatarCreatorServer


class FakeInstaller:
    def __init__(self, entrypoint):
        self._entrypoint = entrypoint

    def editor_entrypoint(self):
        return self._entrypoint


class AvatarCreatorServerTests(unittest.TestCase):
    def test_server_binds_loopback_and_serves_local_editor_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            web = Path(temporary) / "web"
            (web / "editor").mkdir(parents=True)
            (web / "assets").mkdir()
            (web / "assets" / "index.json").write_text("{}", encoding="utf-8")
            (web / "editor" / "index.html").write_text("local avatar editor", encoding="utf-8")
            server = AvatarCreatorServer(FakeInstaller(web / "editor" / "index.html"))
            try:
                url = server.start()
                self.assertTrue(url.startswith("http://127.0.0.1:"))
                with urlopen(url, timeout=3) as response:
                    self.assertEqual(response.read(), b"local avatar editor")
                with self.assertRaises(HTTPError) as caught:
                    urlopen(url.rsplit("/editor/", 1)[0] + "/", timeout=3)
                self.assertEqual(caught.exception.code, 404)
            finally:
                server.stop()
            self.assertIsNone(server.url)

    def test_server_refuses_missing_creator_install(self):
        server = AvatarCreatorServer(FakeInstaller(None))
        with self.assertRaises(RuntimeError):
            server.start()
        self.assertIsNone(server.url)


if __name__ == "__main__":
    unittest.main()
