import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from airtrack.config.settings import Settings, load_settings, save_settings
from airtrack.pairing.qr import ascii_qr, build_pairing_url, make_qr_image
from airtrack.protocol import ProtocolError, validate
from airtrack.security.tokens import AuthThrottle, TokenBucket, generate_token, is_local_address, verify_token

DEV = "abcdefgh12345678"


class ProtocolTests(unittest.TestCase):
    def bad(self, m):
        with self.assertRaises(ProtocolError):
            validate(m)

    def test_valid_messages(self):
        self.assertEqual(validate({"t": "mv", "dx": 1, "dy": -2.5})["dt"], 16.0)
        validate({"t": "bt", "b": "l", "a": "down"})
        validate({"t": "combo", "keys": ["ctrl", "c"]})
        validate({"t": "media", "k": "volup"})
        validate({"t": "hello", "v": 1, "token": "x", "id": DEV, "name": "iPhone"})

    def test_rejects_garbage(self):
        self.bad("string")
        self.bad({})
        self.bad({"t": "nope"})
        self.bad({"t": "mv", "dx": "1", "dy": 2})
        self.bad({"t": "mv", "dx": float("nan"), "dy": 0})
        self.bad({"t": "mv", "dx": 1e9, "dy": 0})
        self.bad({"t": "mv", "dx": True, "dy": 0})
        self.bad({"t": "bt", "b": "x", "a": "down"})
        self.bad({"t": "key", "k": "printscreen"})
        self.bad({"t": "combo", "keys": []})
        self.bad({"t": "combo", "keys": ["ctrl"] * 6})
        self.bad({"t": "txt", "s": ""})
        self.bad({"t": "txt", "s": "x" * 257})
        self.bad({"t": "media", "k": "explode"})
        self.bad({"t": "hello", "v": 99, "token": "x", "id": DEV, "name": "a"})
        self.bad({"t": "hello", "v": 1, "token": "x", "id": "bad id!", "name": "a"})
        self.bad({"t": "cfg", "sens": 1000})


class SecurityTests(unittest.TestCase):
    def test_token_strength_and_compare(self):
        a, b = generate_token(), generate_token()
        self.assertNotEqual(a, b)
        self.assertGreaterEqual(len(a), 40)
        self.assertTrue(verify_token(a, a))
        self.assertFalse(verify_token(a, b))
        self.assertFalse(verify_token(a, None))
        self.assertFalse(verify_token("", ""))

    def test_local_only(self):
        for ok in ("192.168.1.5", "10.0.0.2", "172.16.4.4", "127.0.0.1", "::1", "169.254.1.1", "::ffff:192.168.1.9"):
            self.assertTrue(is_local_address(ok), ok)
        for bad in ("8.8.8.8", "1.1.1.1", "2001:4860:4860::8888", "", None, "garbage"):
            self.assertFalse(is_local_address(bad), bad)

    def test_bucket(self):
        now = [0.0]
        b = TokenBucket(10, 5, clock=lambda: now[0])
        self.assertEqual(sum(b.allow() for _ in range(10)), 5)
        now[0] += 0.5
        self.assertEqual(sum(b.allow() for _ in range(10)), 5)

    def test_throttle_lockout(self):
        now = [0.0]
        t = AuthThrottle(3, 60, 30, clock=lambda: now[0])
        for _ in range(3):
            t.failure("1.2.3.4")
        self.assertTrue(t.blocked("1.2.3.4"))
        self.assertFalse(t.blocked("1.2.3.5"))
        now[0] += 31
        self.assertFalse(t.blocked("1.2.3.4"))


class ConfigPairingTests(unittest.TestCase):
    def test_roundtrip_and_revoke(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            s = Settings()
            s.touch_device(DEV, "My iPhone")
            s.revoke_device("otherdevice01")
            save_settings(s, p)
            s2 = load_settings(p)
            self.assertEqual(s2.token, s.token)
            self.assertIn(DEV, s2.paired)
            self.assertIn("otherdevice01", s2.revoked)
            s2.regenerate_token()
            self.assertNotEqual(s2.token, s.token)
            self.assertEqual(s2.revoked, [])

    def test_corrupt_config_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            p.write_text("{not json")
            self.assertEqual(load_settings(p).port, 8765)

    def test_qr_and_url(self):
        url = build_pairing_url("192.168.1.20", 8765, "tok_en-1")
        self.assertEqual(url, "http://192.168.1.20:8765/?t=tok_en-1")
        self.assertEqual(make_qr_image(url).size[0] > 50, True)
        self.assertIn("█", ascii_qr(url) + "█")


if __name__ == "__main__":
    unittest.main()
