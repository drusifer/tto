"""tag-validator client against a local stub HTTP server."""

import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar

from tto.validator import TagValidatorClient


class _Stub(BaseHTTPRequestHandler):
    status = 200
    body: bytes = b"{}"
    delay = 0.0
    last_request: ClassVar[dict] = {}

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        _Stub.last_request = {"path": self.path, "json": json.loads(self.rfile.read(length) or b"{}")}
        time.sleep(_Stub.delay)
        self.send_response(_Stub.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(_Stub.body)

    def do_GET(self) -> None:
        _Stub.last_request = {"path": self.path, "json": None}
        time.sleep(_Stub.delay)
        self.send_response(_Stub.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(_Stub.body)

    def log_message(self, *args) -> None:
        pass


class TestTagValidatorClient(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self) -> None:
        _Stub.status, _Stub.body, _Stub.delay = 200, b"{}", 0.0
        self.client = TagValidatorClient(self.url, timeout=0.5)

    def _respond(self, status: int, payload) -> None:
        _Stub.status = status
        _Stub.body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()

    def test_valid(self) -> None:
        self._respond(200, {"valid": True, "consumed": True, "uid": "04AABBCCDDEEFF", "counter": 5})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "valid")
        self.assertEqual(_Stub.last_request["path"], "/api/v1/validate")
        self.assertEqual(
            _Stub.last_request["json"],
            {"uid": "04AABBCCDDEEFF", "counter": 5, "cmac": "0011223344556677", "consume": True},
        )

    def test_valid_without_consumed_is_unavailable_so_an_old_validator_cannot_disable_replay_protection(
        self,
    ) -> None:
        for body in ({"valid": True}, {"valid": True, "consumed": False}, {"valid": True, "consumed": "yes"}):
            self._respond(200, body)
            self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "unavailable")

    def test_replayed_counter(self) -> None:
        self._respond(200, {"valid": False, "reason": "replayed", "consumed": False})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "replayed")

    def test_counter_store_trouble_is_unavailable(self) -> None:
        self._respond(503, {"valid": False, "error": "Counter store unavailable"})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "unavailable")

    def test_cmac_mismatch_is_invalid(self) -> None:
        self._respond(200, {"valid": False, "error": "CMAC mismatch"})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "invalid")

    def test_unknown_tag_is_invalid(self) -> None:
        self._respond(404, {"valid": False, "error": "not found"})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "invalid")

    def test_bare_404_is_unavailable(self) -> None:
        self._respond(404, b"<html>Not Found</html>")
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "unavailable")

    def test_bad_request_is_invalid(self) -> None:
        self._respond(400, {"valid": False})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "invalid")

    def test_server_error_is_unavailable(self) -> None:
        self._respond(500, {"error": "boom"})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "unavailable")

    def test_non_json_is_unavailable(self) -> None:
        self._respond(200, b"<html>")
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "unavailable")

    def test_valid_must_be_literal_true(self) -> None:
        self._respond(200, {"valid": "yes"})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "unavailable")

    def test_ready_needs_the_consume_feature(self) -> None:
        self._respond(200, {"status": "ok", "features": ["consume"]})
        self.assertTrue(self.client.ready())
        self.assertEqual(_Stub.last_request["path"], "/healthz")

    def test_not_ready_when_the_validator_predates_consume_or_is_odd(self) -> None:
        for status, body in (
            (200, {"status": "ok"}),
            (200, {"status": "ok", "features": []}),
            (200, {"status": "ok", "features": "consume"}),
            (200, {"status": "ok", "features": [["consume"]]}),
            (200, [1]),
            (200, b"<html>"),
            (500, {"features": ["consume"]}),
        ):
            self._respond(status, body)
            self.assertFalse(self.client.ready(), (status, body))

    def test_not_ready_when_unreachable_or_slow(self) -> None:
        self.assertFalse(TagValidatorClient("http://127.0.0.1:9", timeout=0.5).ready())
        _Stub.delay = 1.0
        self._respond(200, {"features": ["consume"]})
        self.assertFalse(self.client.ready())

    def test_timeout_is_unavailable(self) -> None:
        _Stub.delay = 1.0
        self._respond(200, {"valid": True})
        self.assertEqual(self.client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "unavailable")

    def test_unreachable_is_unavailable(self) -> None:
        client = TagValidatorClient("http://127.0.0.1:9", timeout=0.5)
        self.assertEqual(client.validate("04AABBCCDDEEFF", 5, "0011223344556677"), "unavailable")


if __name__ == "__main__":
    unittest.main()
