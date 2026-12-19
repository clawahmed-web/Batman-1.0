import tempfile
import time
import unittest
from pathlib import Path

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

from dashboard.server import DashboardServer


@unittest.skipIf(TestClient is None, "FastAPI test dependencies are installed by the A04 workflow")
class PhoneDashboardAudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.server = DashboardServer()
        self.server._uploads_dir = Path(self.tmp.name)
        self.client = TestClient(self.server.app)
        self.token = "a04b-test-token"
        self.server._tokens[self.token] = time.time()
        self.server._token_keys[self.token] = "ABCDEFGH"

    def test_command_requires_bearer_token(self):
        response = self.client.post("/api/command", json={"text": "hello"})
        self.assertEqual(response.status_code, 401)
        self.assertTrue(self.server._command_queue.empty())

    def test_phone_audio_rejects_missing_token(self):
        from starlette.websockets import WebSocketDisconnect
        with self.assertRaises(WebSocketDisconnect) as caught:
            with self.client.websocket_connect("/ws/phone-audio?token=invalid"):
                pass
        self.assertEqual(caught.exception.code, 4001)
        self.assertTrue(self.server._phone_audio_queue.empty())

    def test_phone_audio_accepts_valid_pcm16_frame(self):
        payload = b"\x01\x00" * 1024
        with self.client.websocket_connect(
            f"/ws/phone-audio?token={self.token}"
        ) as ws:
            ws.send_bytes(payload)
        item = self.server._phone_audio_queue.get_nowait()
        self.assertEqual(item, {"data": payload, "mime_type": "audio/pcm"})

    def test_phone_audio_rejects_empty_odd_and_oversized_frames(self):
        from starlette.websockets import WebSocketDisconnect
        invalid = (b"", b"\x01", b"\x00" * (64 * 1024 + 2))
        for payload in invalid:
            with self.subTest(size=len(payload)):
                with self.client.websocket_connect(
                    f"/ws/phone-audio?token={self.token}"
                ) as ws:
                    ws.send_bytes(payload)
                    with self.assertRaises(WebSocketDisconnect) as caught:
                        ws.receive_bytes()
                    self.assertEqual(caught.exception.code, 1003)
                self.assertTrue(self.server._phone_audio_queue.empty())


if __name__ == "__main__":
    unittest.main()
