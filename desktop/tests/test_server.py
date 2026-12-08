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
from airtrack.input.keys import VK
from airtrack.server.app import AirTrackServer

DEV = "testdevice12345"


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        web = Path(self.tmp.name) / "web"
        (web / "icons").mkdir(parents=True)
        (web / "index.html").write_text("<html>airtrack</html>")
        (web / "icons" / "icon-192.png").write_bytes(b"png")
        (Path(self.tmp.name) / "secret.txt").write_text("secret")
        self.settings = Settings(port=0, token="T" * 40)
        self.backend = RecordingInput()
        self.logs = []
        self.server = AirTrackServer(
            self.settings, self.backend, web, on_event=lambda k, d: self.logs.append((k, d)),
            battery_fn=lambda: {"pct": 55, "charging": False}, persist=lambda s: None, host="127.0.0.1")
        await self.server.start()
        self.base = f"http://127.0.0.1:{self.server.port}"
        self.http = aiohttp.ClientSession()

    async def asyncTearDown(self):
        await self.http.close()
        await self.server.stop()
        self.tmp.cleanup()

    async def connect(self, token=None, dev=DEV):
        ws = await self.http.ws_connect(f"{self.base}/ws")
        await ws.send_json({"t": "hello", "v": 1, "token": token or self.settings.token, "id": dev, "name": "Test iPhone"})
        return ws

    async def flush(self, ws):
        await ws.send_json({"t": "ping", "ts": 1})
        while True:
            m = await asyncio.wait_for(ws.receive(), 2)
            if m.type == aiohttp.WSMsgType.TEXT and json.loads(m.data)["t"] == "pong":
                return
            if m.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSING):
                return

    async def test_closing_the_app_tells_the_phone(self):
        ws = await self.connect()
        await self.flush(ws)
        stopper = asyncio.ensure_future(self.server.stop())
        m = await asyncio.wait_for(ws.receive(), 3)
        while m.type == aiohttp.WSMsgType.TEXT:
            m = await asyncio.wait_for(ws.receive(), 3)
        await stopper
        self.assertEqual(ws.close_code, 4411)

    async def test_serves_app_and_blocks_traversal(self):
        async with self.http.get(self.base + "/") as r:
            self.assertEqual(r.status, 200)
            self.assertIn("airtrack", await r.text())
            self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        async with self.http.get(self.base + "/icons/icon-192.png") as r:
            self.assertEqual(r.status, 200)
        for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt"):
            async with self.http.get(self.base + path) as r:
                self.assertEqual(r.status, 404, path)

    async def test_manifest_embeds_token_only_when_valid(self):
        async with self.http.get(self.base + "/manifest.webmanifest?t=" + self.settings.token) as r:
            self.assertEqual((await r.json(content_type=None))["start_url"], "/?t=" + self.settings.token)
        async with self.http.get(self.base + "/manifest.webmanifest?t=wrong") as r:
            data = await r.json(content_type=None)
            self.assertEqual(data["start_url"], "/")
            self.assertEqual(data["display"], "standalone")

    async def test_unauthenticated_cannot_control(self):
        ws = await self.http.ws_connect(f"{self.base}/ws")
        await ws.send_json({"t": "mv", "dx": 50, "dy": 50})  # not a hello
        m = await ws.receive()
        self.assertIn(m.type, (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED))
        self.assertEqual(self.backend.events, [])

    async def test_wrong_token_rejected_and_never_logged(self):
        ws = await self.connect(token="W" * 40)
        m = await ws.receive()
        self.assertEqual(json.loads(m.data)["code"], "auth")
        m = await ws.receive()
        self.assertEqual(ws.close_code, 4401)
        blob = json.dumps(self.logs)
        self.assertNotIn("W" * 40, blob)
        self.assertNotIn(self.settings.token, blob)
        self.assertEqual(self.backend.events, [])

    async def test_auth_lockout(self):
        for _ in range(5):
            ws = await self.connect(token="bad" * 12)
            await ws.receive()
            await ws.receive()
        async with self.http.get(f"{self.base}/ws") as r:
            self.assertEqual(r.status, 429)

    async def test_authenticated_input_flow(self):
        ws = await self.connect()
        hello = json.loads((await ws.receive()).data)
        self.assertEqual(hello["t"], "hello_ok")
        self.assertEqual(hello["battery"]["pct"], 55)
        await ws.send_json({"t": "cfg", "sens": 1, "accel": 0})
        await ws.send_json({"t": "mv", "dx": 10, "dy": -4, "dt": 16})
        await ws.send_json({"t": "bt", "b": "l", "a": "click"})
        await ws.send_json({"t": "sc", "dx": 0, "dy": 40})
        await ws.send_json({"t": "combo", "keys": ["win", "d"]})
        await ws.send_json({"t": "txt", "s": "hi"})
        await ws.send_json({"t": "media", "k": "mute"})
        await self.flush(ws)
        ev = self.backend.events
        self.assertIn(("move", 10, -4), ev)
        self.assertIn(("button", "l", True), ev)
        self.assertIn(("wheel", 120, 0), ev)
        self.assertIn(("key", VK["win"], True), ev)
        self.assertEqual(len([e for e in ev if e[0] == "uni"]), 4)
        self.assertIn(("key", 0xAD, True), ev)
        await ws.close()

    async def test_pinch_zoom_is_ctrl_wheel(self):
        ws = await self.connect()
        await ws.receive()
        await ws.send_json({"t": "zoom", "d": 30})
        await self.flush(ws)
        ev = self.backend.events
        i_dn = ev.index(("key", VK["ctrl"], True))
        i_wh = next(i for i, e in enumerate(ev) if e[0] == "wheel" and e[1] > 0)
        i_up = ev.index(("key", VK["ctrl"], False))
        self.assertTrue(i_dn < i_wh < i_up)
        await ws.close()

    async def test_pinch_screen_mode_uses_magnifier(self):
        calls = []

        class FakeZoom:
            active = False
            def available(self): return True
            def zoom(self, d): calls.append(("zoom", d)); self.active = True
            def follow(self): calls.append(("follow",))
            def reset(self): calls.append(("reset",))

        self.server.screen_zoom = FakeZoom()
        FakeZoom.level = 2.0
        FakeZoom.pan = lambda self, dx, dy: calls.append(("pan", dx, dy))
        ws = await self.connect()
        await ws.receive()
        await ws.send_json({"t": "zoom", "d": 20, "m": "screen"})
        await ws.send_json({"t": "mv", "dx": 5, "dy": 0, "dt": 16})
        await ws.send_json({"t": "zoom", "d": -10, "m": "app"})
        await self.flush(ws)
        self.assertIn(("zoom", 20), calls)
        self.assertIn(("follow",), calls)
        self.assertNotIn(("zoom", -10), calls)
        self.assertIn(("reset",), calls)   # switching to app mode leaves screen magnification
        self.assertIn(("key", VK["ctrl"], True), self.backend.events)  # app mode = Ctrl+wheel
        await ws.close()

    async def test_two_finger_drag_pans_when_magnified(self):
        calls = []

        class FakeZoom:
            active = True
            level = 2.0
            def available(self): return True
            def zoom(self, d): pass
            def follow(self): pass
            def pan(self, dx, dy): calls.append((dx, dy))
            def reset(self): pass

        self.server.screen_zoom = FakeZoom()
        ws = await self.connect()
        await ws.receive()
        # natural scroll, two fingers dragged up: dy < 0 -> the magnified view moves down (content follows fingers)
        await ws.send_json({"t": "sc", "dx": 0, "dy": -40})
        await self.flush(ws)
        self.assertEqual(len(calls), 1)
        self.assertGreater(calls[0][1], 0)
        self.assertFalse([e for e in self.backend.events if e[0] == "wheel"])
        await ws.close()

    async def test_screen_zoom_survives_drop_but_not_manual_disconnect(self):
        calls = []

        class FakeZoom:
            active = True
            level = 2.0
            def available(self): return True
            def zoom(self, d): pass
            def follow(self): pass
            def pan(self, dx, dy): pass
            def reset(self): calls.append("reset")

        self.server.screen_zoom = FakeZoom()
        ws = await self.connect()
        await ws.receive()
        await ws.close()                      # connection just drops (phone locked): keep the zoom
        await asyncio.sleep(0.3)
        self.assertEqual(calls, [])
        ws = await self.connect()
        await ws.receive()
        await ws.send_json({"t": "bye"})      # pressed Disconnect: back to a normal screen
        for _ in range(40):
            if calls:
                break
            await asyncio.sleep(0.1)
        self.assertEqual(calls, ["reset"])

    async def test_pinch_burst_keeps_connection(self):
        ws = await self.connect()
        await ws.receive()
        for i in range(120):
            await ws.send_json({"t": "zoom", "d": 3.5 if i % 2 else -2.25})
        await self.flush(ws)
        self.assertFalse(ws.closed)
        await ws.send_json({"t": "ping", "ts": 1})
        m = await ws.receive(timeout=2)
        self.assertEqual(json.loads(m.data)["t"], "pong")
        await ws.close()

    async def test_invalid_messages_are_ignored(self):
        ws = await self.connect()
        await ws.receive()
        await ws.send_str("not json")
        await ws.send_json({"t": "mv", "dx": 1e12, "dy": 0})
        await ws.send_json({"t": "combo", "keys": ["ctrl", "nuke"]})
        await self.flush(ws)
        self.assertEqual(self.backend.events, [])

    async def test_disconnect_releases_held_buttons(self):
        ws = await self.connect()
        await ws.receive()
        await ws.send_json({"t": "bt", "b": "l", "a": "down"})
        await ws.send_json({"t": "key", "k": "shift", "a": "down"})
        await self.flush(ws)
        self.assertEqual(self.server.mouse.held_buttons(), ["l"])
        await ws.close()
        for _ in range(50):
            if not self.server.sessions:
                break
            await asyncio.sleep(0.02)
        self.assertEqual(self.server.mouse.held_buttons(), [])
        self.assertIn(("button", "l", False), self.backend.events)
        self.assertIn(("key", VK["shift"], False), self.backend.events)

    async def test_silent_phone_holding_a_button_is_released_quickly(self):
        import airtrack.server.app as appmod
        old = appmod.HELD_TIMEOUT
        appmod.HELD_TIMEOUT = 0.3
        try:
            ws = await self.connect()
            await ws.receive()
            await ws.send_json({"t": "bt", "b": "l", "a": "down"})
            await self.flush(ws)
            self.assertEqual(self.server.mouse.held_buttons(), ["l"])
            for _ in range(100):  # phone goes silent (Wi-Fi drop / screen lock)
                if not self.server.mouse.held_buttons():
                    break
                await asyncio.sleep(0.05)
            self.assertEqual(self.server.mouse.held_buttons(), [])
            self.assertIn(("button", "l", False), self.backend.events)
        finally:
            appmod.HELD_TIMEOUT = old

    async def test_host_disconnect_and_shutdown_release_buttons(self):
        ws = await self.connect()
        await ws.receive()
        await ws.send_json({"t": "bt", "b": "r", "a": "down"})
        await self.flush(ws)
        await self.server.disconnect_all()
        for _ in range(50):
            if not self.server.sessions:
                break
            await asyncio.sleep(0.02)
        self.assertEqual(self.server.mouse.held_buttons(), [])

    async def test_unpair_blocks_device_until_token_rotates(self):
        ws = await self.connect()
        await ws.receive()
        await ws.send_json({"t": "unpair", "id": DEV})
        for _ in range(50):
            if ws.closed:
                break
            await asyncio.sleep(0.02)
        ws2 = await self.connect()
        self.assertEqual(json.loads((await ws2.receive()).data)["code"], "auth")
        await self.server.rotate_token()
        ws3 = await self.connect(token=self.settings.token)
        self.assertEqual(json.loads((await ws3.receive()).data)["t"], "hello_ok")

    async def test_same_device_replaces_old_connection(self):
        a = await self.connect()
        await a.receive()
        b = await self.connect()
        await b.receive()
        while True:  # a real client keeps reading; it then sees the server's close frame
            m = await asyncio.wait_for(a.receive(), 3)
            if m.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSING):
                break
        self.assertEqual(a.close_code, 4409)
        self.assertEqual(len(self.server.sessions), 1)

    async def test_rate_limit_drops_flood(self):
        ws = await self.connect()
        await ws.receive()
        for _ in range(3000):
            await ws.send_json({"t": "mv", "dx": 1, "dy": 0, "dt": 16})
        await self.flush(ws)  # returns when the server has cut the flooding client off
        moved = sum(e[1] for e in self.backend.events if e[0] == "move")
        self.assertLess(moved, 3000)
        self.assertEqual(ws.close_code, 4429)


if __name__ == "__main__":
    unittest.main()
