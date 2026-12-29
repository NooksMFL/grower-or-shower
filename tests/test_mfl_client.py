import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mfl import MFLClient, MFLError, unwrap_list, unwrap_object


class Resp:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code = status; self._body = body; self.headers = headers or {"content-type": "application/json"}
        self.ok = 200 <= status < 300; self.content = b"x" if body is not None else b""
    def json(self):
        if isinstance(self._body, Exception): raise self._body
        return self._body


class Session:
    def __init__(self, *responses): self.responses = list(responses); self.calls = []
    def request(self, method, url, **kw):
        self.calls.append((method, url, kw)); return self.responses.pop(0)


def client(*responses, token="refresh-secret"):
    return MFLClient(token, session=Session(*responses), min_interval=0, sleep=lambda s: None)


class ClientTests(unittest.TestCase):
    def test_public_request_has_no_credentials(self):
        c = client(Resp(body={"data": {"player": {"id": 5}}}))
        self.assertEqual(c.player(5), {"id": 5})
        self.assertNotIn("Authorization", c.session.calls[0][2]["headers"])

    def test_401_refreshes_once_then_retries(self):
        c = client(Resp(401, {}), Resp(body={"access": {"token": "acc"}, "refresh": "new"}), Resp(body=[1]))
        self.assertEqual(c.get("/players"), [1])
        self.assertEqual(c.session.calls[1][2]["json"], {"refreshToken": "refresh-secret"})
        self.assertEqual(c.session.calls[2][2]["headers"]["Authorization"], "Bearer acc")
        self.assertEqual(c.rotated_refresh_token, "new")

    def test_second_401_stops_without_looping(self):
        c = client(Resp(401, {}), Resp(body={"access": "acc"}), Resp(401, {}))
        with self.assertRaises(MFLError) as e: c.get("/x")
        self.assertTrue(e.exception.stop); self.assertEqual(len(c.session.calls), 3)

    def test_rate_limit_stops_with_retry_after(self):
        c = client(Resp(429, {}, {"Retry-After": "90"}))
        with self.assertRaises(MFLError) as e: c.get("/x")
        self.assertTrue(e.exception.stop); self.assertEqual(e.exception.retry_after, 90)

    def test_security_block_stops(self):
        c = client(Resp(403, "", {"content-type": "text/html"}))
        with self.assertRaises(MFLError) as e: c.get("/x")
        self.assertTrue(e.exception.stop)

    def test_errors_never_include_token(self):
        c = client(Resp(500, {"refreshToken": "refresh-secret"}))
        with self.assertRaises(MFLError) as e: c.get("/x")
        self.assertNotIn("refresh-secret", str(e.exception))

    def test_no_token_means_401_is_reported(self):
        c = client(Resp(401, {}), token=None)
        with self.assertRaises(MFLError) as e: c.get("/x")
        self.assertEqual(e.exception.status, 401)

    def test_pacing(self):
        waits = []; t = iter([0.0, 0.1, 0.1])
        c = MFLClient(None, session=Session(Resp(body=1), Resp(body=2)), min_interval=0.6,
                      sleep=waits.append, clock=lambda: next(t))
        c.get("/a"); c.get("/b")
        self.assertAlmostEqual(waits[0], 0.5)

    def test_unwrap_helpers(self):
        self.assertEqual(unwrap_list({"data": {"items": [1, 2]}}), [1, 2])
        self.assertEqual(unwrap_list({"nothing": 1}), [])
        self.assertEqual(unwrap_object({"data": {"club": {"id": 7}}}), {"id": 7})

    def test_none_params_are_dropped(self):
        c = client(Resp(body=[]))
        c.clubs_for_wallet("0xabc")
        self.assertEqual(c.session.calls[0][2]["params"], {"walletAddress": "0xabc"})


if __name__ == "__main__":
    unittest.main()
