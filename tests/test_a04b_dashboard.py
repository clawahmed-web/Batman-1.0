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

    def _wait_for_status(self, **expected):
        headers = {"Authorization": f"Bearer {self.token}"}
        latest = None
        for _ in range(30):
            response = self.client.get("/api/phone-audio/status", headers=headers)
            self.assertEqual(response.status_code, 200)
            latest = response.json()
            if all(latest.get(key) == value for key, value in expected.items()):
                return latest
            time.sleep(0.01)
        self.fail(f"Phone audio status did not reach {expected}; latest={latest}")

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
            self._wait_for_status(frames_received=1)
            item = self.server._phone_audio_queue.get_nowait()
            self.assertEqual(item, {"data": payload, "mime_type": "audio/pcm"})
        self.assertIsNone(self.server._phone_audio_queue.get_nowait())
        self.assertEqual(self.server._phone_audio_stats["received"], 1)
        self.assertFalse(self.server._phone_audio_owner)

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
                self.assertIsNone(self.server._phone_audio_queue.get_nowait())
                self.assertTrue(self.server._phone_audio_queue.empty())
        self.assertEqual(self.server._phone_audio_stats["invalid"], 3)



    def test_phone_audio_status_requires_auth_and_reports_active_owner(self):
        self.assertEqual(self.client.get("/api/phone-audio/status").status_code, 401)
        headers = {"Authorization": f"Bearer {self.token}"}
        with self.client.websocket_connect(f"/ws/phone-audio?token={self.token}"):
            response = self.client.get("/api/phone-audio/status", headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["active"])
            self.assertTrue(response.json()["owned_by_current"])
        response = self.client.get("/api/phone-audio/status", headers=headers)
        self.assertFalse(response.json()["active"])
        self.assertFalse(response.json()["owned_by_current"])

    def test_expired_token_closes_live_audio_and_clears_buffer(self):
        from starlette.websockets import WebSocketDisconnect
        with self.client.websocket_connect(f"/ws/phone-audio?token={self.token}") as ws:
            self.server._tokens[self.token] = time.time() - 999999
            ws.send_bytes(b"\\x01\\x00" * 16)
            with self.assertRaises(WebSocketDisconnect) as caught:
                ws.receive_bytes()
            self.assertEqual(caught.exception.code, 4001)
        self.assertIsNone(self.server._phone_audio_queue.get_nowait())
        self.assertEqual(self.server._phone_audio_stats["received"], 0)
        self.assertIsNone(self.server._phone_audio_owner)

    def test_only_one_phone_microphone_stream_is_allowed(self):
        from starlette.websockets import WebSocketDisconnect
        second = "second-phone-token"
        self.server._tokens[second] = time.time()
        self.server._token_keys[second] = "ABCDEFGH"
        with self.client.websocket_connect(f"/ws/phone-audio?token={self.token}"):
            with self.assertRaises(WebSocketDisconnect) as caught:
                with self.client.websocket_connect(f"/ws/phone-audio?token={second}"):
                    pass
            self.assertEqual(caught.exception.code, 4002)
        self.assertIsNone(self.server._phone_audio_queue.get_nowait())
        self.assertIsNone(self.server._phone_audio_owner)

    def test_status_reports_queue_drops(self):
        headers = {"Authorization": f"Bearer {self.token}"}
        for _ in range(self.server._phone_audio_queue.maxsize):
            self.server._phone_audio_queue.put_nowait({"data": b"\\x00\\x00", "mime_type": "audio/pcm"})
        with self.client.websocket_connect(f"/ws/phone-audio?token={self.token}") as ws:
            ws.send_bytes(b"\\x01\\x00")
            state = self._wait_for_status(frames_dropped=1)
            self.assertEqual(state["frames_dropped"], 1)
        self.assertIsNone(self.server._phone_audio_queue.get_nowait())
        self.assertEqual(self.server._phone_audio_stats["dropped"], 1)


    def test_phone_audio_status_reports_pcm_level_without_storing_audio(self):
        payload = bytes([255, 127]) * 256
        headers = {"Authorization": f"Bearer {self.token}"}
        with self.client.websocket_connect(f"/ws/phone-audio?token={self.token}") as ws:
            ws.send_bytes(payload)
            state = self._wait_for_status(frames_received=1)
            self.assertEqual(state["audio_level"], 100.0)
            self.assertEqual(state["peak_level"], 100.0)
            self.assertIsNotNone(state["last_frame_age_ms"])
            queued = self.server._phone_audio_queue.get_nowait()
            self.assertEqual(queued["data"], payload)
        self.assertIsNone(self.server._phone_audio_queue.get_nowait())
        self.assertEqual(self.server._phone_audio_stats["rms"], 0.0)
        self.assertIsNone(self.server._phone_audio_stats["last_frame_at"])

    def test_phone_audio_silence_reports_zero_input_level(self):
        headers = {"Authorization": f"Bearer {self.token}"}
        with self.client.websocket_connect(f"/ws/phone-audio?token={self.token}") as ws:
            ws.send_bytes(bytes(512))
            state = self._wait_for_status(frames_received=1)
            self.assertEqual(state["audio_level"], 0.0)
            self.assertEqual(state["peak_level"], 0.0)
            self.server._phone_audio_queue.get_nowait()

if __name__ == "__main__":
    unittest.main()
