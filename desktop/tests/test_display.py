import asyncio
import json
import sys
import tempfile
import unittest
from ctypes import sizeof
from pathlib import Path

import aiohttp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from airtrack.config.settings import Settings
from airtrack.input import display as dsp
from airtrack.input.backend import RecordingInput
from airtrack.protocol import ProtocolError, validate
from airtrack.server.app import AirTrackServer

DEV = "a" * 24


class FakeDisplay:
    def __init__(self, ok=True, why=None):
        self.cur = "landscape"
        self.ok, self.why = ok, why
        self.calls = []

    def available(self):
        return self.ok, self.why

    def get(self):
        return self.cur

    def set(self, o):
        if o == "portrait-flipped":
            raise dsp.DisplayError("not supported by this monitor")
        self.calls.append(o)
        self.cur = o


class TestDisplayUnits(unittest.TestCase):
    def test_devmode_size_matches_windows(self):
        self.assertEqual(sizeof(dsp.DEVMODEW), 220)

    def test_orientation_names_match_windows_order(self):
        self.assertEqual(dsp.ORIENTATIONS, ("landscape", "portrait", "landscape-flipped", "portrait-flipped"))

    def test_xrandr_parse(self):
        out = ("Screen 0: minimum 320 x 200\nHDMI-1 disconnected (normal left inverted right x axis y axis)\n"
               "eDP-1 connected primary 1080x1920+0+0 left (normal left inverted right x axis y axis) 340mm x 190mm\n"
               "   1920x1080     60.00 +\n")
        self.assertEqual(dsp.parse_xrandr(out), ("eDP-1", "left"))
        self.assertEqual(dsp._XRANDR_BACK["left"], "portrait")
        out2 = "DP-1 connected 1920x1080+0+0 (normal left inverted right x axis y axis) 1mm x 1mm\n"
        self.assertEqual(dsp.parse_xrandr(out2), ("DP-1", "normal"))
        self.assertIsNone(dsp.parse_xrandr("HDMI-1 disconnected"))

    def test_protocol_validation(self):
        self.assertEqual(validate({"t": "display", "a": "get"}), {"t": "display", "a": "get"})
        self.assertEqual(validate({"t": "display", "a": "set", "o": "portrait"})["o"], "portrait")
        for bad in ({"t": "display", "a": "set"}, {"t": "display", "a": "set", "o": "diagonal"},
                    {"t": "display", "a": "nuke"}, {"t": "display"}):
            with self.assertRaises(ProtocolError):
                validate(bad)


class TestDisplayServer(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        web = Path(self.tmp.name) / "web"
        web.mkdir()
        (web / "index.html").write_text("x")
        self.settings = Settings(port=0, token="T" * 40)
        self.fake = FakeDisplay()
        self.server = AirTrackServer(self.settings, RecordingInput(), web, persist=lambda s: None,
                                     battery_fn=lambda: None, host="127.0.0.1", display=self.fake)
        self.server.display_revert_seconds = 0.4
        await self.server.start()
        self.http = aiohttp.ClientSession()
        self.ws = await self.http.ws_connect(f"http://127.0.0.1:{self.server.port}/ws")
        await self.ws.send_json({"t": "hello", "v": 1, "token": self.settings.token, "id": DEV, "name": "p"})

    async def asyncTearDown(self):
        await self.http.close()
        await self.server.stop()
        self.tmp.cleanup()

    async def ask(self, **msg):
        await self.ws.send_json({"t": "display", **msg})
        while True:
            m = json.loads((await asyncio.wait_for(self.ws.receive(), 3)).data)
            if m["t"] == "display":
                return m

    async def test_get(self):
        r = await self.ask(a="get")
        self.assertEqual((r["o"], r["supported"]), ("landscape", True))

    async def test_set_then_keep(self):
        r = await self.ask(a="set", o="portrait")
        self.assertTrue(r["ok"])
        self.assertEqual(r["o"], "portrait")
        self.assertEqual(r["revert"], 0.4)
        k = await self.ask(a="keep")
        self.assertTrue(k["kept"])
        await asyncio.sleep(0.7)
        self.assertEqual(self.fake.cur, "portrait")  # kept: no auto revert

    async def test_unconfirmed_change_reverts(self):
        await self.ask(a="set", o="landscape-flipped")
        r = await asyncio.wait_for(self._next_display(), 3)
        self.assertTrue(r.get("reverted"))
        self.assertEqual(self.fake.cur, "landscape")

    async def _next_display(self):
        while True:
            m = json.loads((await self.ws.receive()).data)
            if m["t"] == "display":
                return m

    async def test_manual_revert_restores_original_after_two_changes(self):
        await self.ask(a="set", o="portrait")
        await self.ask(a="set", o="landscape-flipped")
        r = await self.ask(a="revert")
        self.assertEqual(r["o"], "landscape")
        self.assertEqual(self.fake.cur, "landscape")

    async def test_driver_error_reported(self):
        r = await self.ask(a="set", o="portrait-flipped")
        self.assertFalse(r["ok"])
        self.assertIn("monitor", r["err"])
        self.assertEqual(r["o"], "landscape")

    async def test_unsupported_system(self):
        self.fake.ok, self.fake.why = False, "nope"
        r = await self.ask(a="set", o="portrait")
        self.assertEqual((r["supported"], r["why"]), (False, "nope"))
        self.assertEqual(self.fake.calls, [])

    async def test_shutdown_restores_unconfirmed_rotation(self):
        await self.ask(a="set", o="portrait")
        self.server.display_revert_seconds = 99
        self.server._revert_display_now()
        self.assertEqual(self.fake.cur, "landscape")


if __name__ == "__main__":
    unittest.main()


class FakeWinUser32Test(unittest.TestCase):
    """The DEVMODE must reach Windows by pointer, or EnumDisplaySettingsW fills a throw-away copy."""

    def test_windows_display_uses_pointers_and_rotates(self):
        import ctypes
        import types

        calls = []

        class Fn:
            def __init__(self, impl):
                self.impl = impl
                self.argtypes = None
                self.restype = None

            def __call__(self, *a):
                return self.impl(*a)

        state = {"w": 1920, "h": 1080, "o": 0}

        def enum(dev, mode, dm):
            assert not isinstance(dm, dsp.DEVMODEW), "passed by value"
            d = dm._obj
            d.dmPelsWidth, d.dmPelsHeight, d.dmDisplayOrientation = state["w"], state["h"], state["o"]
            return 1

        def change(dev, dm, hwnd, flags, param):
            assert not isinstance(dm, dsp.DEVMODEW), "passed by value"
            d = dm._obj
            calls.append((flags, d.dmDisplayOrientation, d.dmPelsWidth, d.dmPelsHeight))
            if flags == dsp.CDS_UPDATEREGISTRY:
                state.update(w=d.dmPelsWidth, h=d.dmPelsHeight, o=d.dmDisplayOrientation)
            return 0

        fake_user32 = types.SimpleNamespace(EnumDisplaySettingsW=Fn(enum), ChangeDisplaySettingsExW=Fn(change))
        ctypes.windll = types.SimpleNamespace(user32=fake_user32)  # type: ignore[attr-defined]
        try:
            w = dsp.WindowsDisplay()
            self.assertEqual(w.get(), "landscape")
            w.set("portrait")
            self.assertEqual(w.get(), "portrait")
            self.assertEqual(calls[-1][2:], (1080, 1920))  # width and height swapped
            self.assertEqual([c[0] for c in calls], [dsp.CDS_TEST, dsp.CDS_UPDATEREGISTRY])
        finally:
            del ctypes.windll  # type: ignore[attr-defined]
