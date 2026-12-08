import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import aiohttp

from airtrack.config.settings import Settings
from airtrack.input.backend import RecordingInput
from airtrack.server.app import AirTrackServer

OWNER, GUEST = "ownerdevice1234", "otherdevice1234"


class AuthRoleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        web = Path(self.tmp.name) / "web"
        web.mkdir()
        (web / "index.html").write_text("<html>airtrack</html>")
        self.settings = Settings(port=0, token="T" * 40)
        self.server = AirTrackServer(self.settings, RecordingInput(), web, persist=lambda s: None,
                                     battery_fn=lambda: None, host="127.0.0.1")
        await self.server.start()
        self.base = f"http://127.0.0.1:{self.server.port}"
        self.http = aiohttp.ClientSession()

    async def asyncTearDown(self):
        await self.http.close()
        await self.server.stop()
        self.tmp.cleanup()

    async def hello(self, dev, **creds):
        ws = await self.http.ws_connect(f"{self.base}/ws")
        await ws.send_json({"t": "hello", "v": 1, "id": dev, "name": "Phone", **creds})
        m = await asyncio.wait_for(ws.receive(), 2)
        data = json.loads(m.data) if m.type == aiohttp.WSMsgType.TEXT else None
        return ws, data

    async def closed_soon(self, ws):
        try:
            while True:
                m = await asyncio.wait_for(ws.receive(), 2)
                if m.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSING):
                    return True
        except asyncio.TimeoutError:
            return False

    async def wait_for(self, cond):
        for _ in range(60):
            if cond():
                return True
            await asyncio.sleep(0.05)
        return cond()

    async def test_credential_issued_once_and_only_hash_stored(self):
        ws, ok = await self.hello(OWNER, token=self.settings.token)
        self.assertEqual(ok["t"], "hello_ok")
        cred = ok["cred"]
        self.assertEqual(ok["role"], "owner")
        stored = json.dumps(self.settings.paired)
        self.assertNotIn(cred, stored)
        await ws.close()
        ws2, ok2 = await self.hello(OWNER, cred=cred)  # no pairing token needed any more
        self.assertEqual(ok2["t"], "hello_ok")
        self.assertNotIn("cred", ok2)
        await ws2.close()

    async def test_wrong_or_other_devices_credential_rejected(self):
        ws, ok = await self.hello(OWNER, token=self.settings.token)
        cred = ok["cred"]
        await ws.close()
        _, bad = await self.hello(GUEST, cred=cred)
        self.assertEqual(bad["code"], "auth")
        _, bad2 = await self.hello(OWNER, cred="x" * 40)
        self.assertEqual(bad2["code"], "auth")

    async def test_only_owner_can_kick_or_unpair(self):
        ows, o = await self.hello(OWNER, token=self.settings.token)
        gws, g = await self.hello(GUEST, token=self.settings.token)
        self.assertEqual(g["role"], "trusted")
        await gws.send_json({"t": "unpair", "id": OWNER})
        await gws.send_json({"t": "kick", "id": OWNER})
        await gws.send_json({"t": "ping", "ts": 1})
        await asyncio.sleep(0.3)
        self.assertIn(OWNER, self.settings.paired)
        self.assertFalse(ows.closed)
        await ows.send_json({"t": "kick", "id": GUEST})
        self.assertTrue(await self.closed_soon(gws))

    async def test_unpaired_phone_cannot_return_with_new_id_or_old_qr(self):
        old_token = self.settings.token
        ows, o = await self.hello(OWNER, token=old_token)
        gws, g = await self.hello(GUEST, token=old_token)
        await ows.send_json({"t": "unpair", "id": GUEST})
        self.assertTrue(await self.closed_soon(gws))
        self.assertNotEqual(self.settings.token, old_token)
        _, again = await self.hello("brandnewid1234", token=old_token)
        self.assertEqual(again["code"], "auth")
        _, same = await self.hello(GUEST, cred=g["cred"])
        self.assertEqual(same["code"], "auth")
        ows2, still = await self.hello(OWNER, cred=o["cred"])  # the owner is not logged out
        self.assertEqual(still["t"], "hello_ok")

    async def test_cross_origin_websocket_rejected(self):
        with self.assertRaises(aiohttp.WSServerHandshakeError):
            await self.http.ws_connect(f"{self.base}/ws", headers={"Origin": "http://evil.example"})
        ws = await self.http.ws_connect(f"{self.base}/ws", headers={"Origin": self.base})
        await ws.close()

    async def test_security_headers(self):
        async with self.http.get(self.base + "/") as r:
            self.assertIn("frame-ancestors 'none'", r.headers["Content-Security-Policy"])
            self.assertEqual(r.headers["X-Frame-Options"], "DENY")

    async def test_regenerate_token_drops_all_credentials(self):
        ws, ok = await self.hello(OWNER, token=self.settings.token)
        await self.server.rotate_token()
        _, bad = await self.hello(OWNER, cred=ok["cred"])
        self.assertEqual(bad["code"], "auth")

    def typed(self, ch):
        return ("uni", ord(ch), True) in self.server.backend.events

    # ---- one controller at a time ------------------------------------------------
    async def test_only_one_controller_and_safe_transfer(self):
        ows, o = await self.hello(OWNER, token=self.settings.token)
        gws, g = await self.hello(GUEST, token=self.settings.token)
        self.assertTrue(o["control"])
        self.assertFalse(g["control"])
        await gws.send_json({"t": "txt", "s": "B"})  # a viewer's input is ignored
        await gws.send_json({"t": "ping", "ts": 1})
        await asyncio.sleep(0.2)
        self.assertFalse(self.typed("B"))
        await ows.send_json({"t": "bt", "b": "l", "a": "down"})
        await asyncio.sleep(0.2)
        owner_conn = self.server._controller
        self.assertTrue(self.server.mouse.holds(owner_conn))
        await gws.send_json({"t": "take"})  # the owner's held button must be released
        await asyncio.sleep(0.3)
        self.assertFalse(self.server.mouse.holds(owner_conn))
        await gws.send_json({"t": "txt", "s": "K"})
        await asyncio.sleep(0.2)
        self.assertTrue(self.typed("K"))
        await ows.send_json({"t": "txt", "s": "N"})  # the old controller is now blocked
        await ows.send_json({"t": "ping", "ts": 1})
        await asyncio.sleep(0.2)
        self.assertFalse(self.typed("N"))

    async def test_same_phone_reconnect_keeps_control(self):
        ws1, a = await self.hello(OWNER, token=self.settings.token)
        ws2, b = await self.hello(OWNER, cred=a["cred"])
        self.assertTrue(b["control"])

    # ---- approval of new phones ------------------------------------------------------
    async def test_new_phone_needs_approval_when_enabled(self):
        self.server.require_approval = True
        decisions = []
        self.server._emit = lambda k, d: k == "approve" and decisions.append(d)

        async def attempt():
            ws = await self.http.ws_connect(f"{self.base}/ws")
            await ws.send_json({"t": "hello", "v": 1, "id": OWNER, "name": "Phone", "token": self.settings.token})
            self.assertEqual(json.loads((await asyncio.wait_for(ws.receive(), 2)).data)["t"], "pending")
            return ws

        ws = await attempt()
        await self.wait_for(lambda: len(decisions) == 1)
        decisions[0]["decide"](False)
        self.assertEqual(json.loads((await asyncio.wait_for(ws.receive(), 2)).data)["code"], "denied")
        self.assertNotIn(OWNER, self.settings.paired)
        ws2 = await attempt()
        await self.wait_for(lambda: len(decisions) == 2)
        decisions[1]["decide"](True)
        self.assertEqual(json.loads((await asyncio.wait_for(ws2.receive(), 2)).data)["t"], "hello_ok")


if __name__ == "__main__":
    unittest.main()
