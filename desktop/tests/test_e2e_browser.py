"""End-to-end: real server + built web app in headless Chromium (touch emulation).

Skipped automatically when Playwright / Chromium are not installed:
    pip install playwright && python -m playwright install chromium
"""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from playwright.sync_api import sync_playwright
    HAVE_PW = True
except Exception:  # pragma: no cover
    HAVE_PW = False

from airtrack.config.settings import Settings
from airtrack.input.backend import RecordingInput
from airtrack.input.keys import MEDIA_VK, VK
from airtrack.server.app import AirTrackServer, ServerThread

WEB = Path(__file__).resolve().parents[1] / "airtrack" / "web"
SHOTS = os.environ.get("AIRTRACK_SHOTS")  # optional screenshot folder


class FakeDisplay:
    """Stands in for the real screen rotation so the test never rotates a monitor."""

    def __init__(self):
        self.cur = "landscape"

    def available(self):
        return True, None

    def get(self):
        return self.cur

    def set(self, o):
        self.cur = o


@unittest.skipUnless(HAVE_PW and (WEB / "index.html").exists(), "playwright or built web app missing")
class BrowserE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = Settings(port=0, token="E2E" * 14)
        cls.backend = RecordingInput()
        cls.fake_display = FakeDisplay()
        cls.server = AirTrackServer(cls.settings, cls.backend, WEB, persist=lambda s: None, display=cls.fake_display,
                                    battery_fn=lambda: {"pct": 73, "charging": True}, host="127.0.0.1")
        cls.thread = ServerThread(cls.server)
        cls.thread.start()
        cls.pw = sync_playwright().start()
        try:
            cls.browser = cls.pw.chromium.launch()
        except Exception as exc:  # no browser binary
            cls.pw.stop()
            cls.thread.stop()
            raise unittest.SkipTest(f"chromium unavailable: {exc}")
        cls.ctx = cls.browser.new_context(viewport={"width": 430, "height": 932}, has_touch=True, is_mobile=True,
                                          device_scale_factor=2)
        cls.page = cls.ctx.new_page()
        cls.errors = []
        cls.page.on("pageerror", lambda e: cls.errors.append(str(e)))
        cls.page.on("console", lambda m: cls.errors.append(m.text) if m.type == "error" else None)
        cls.cdp = cls.ctx.new_cdp_session(cls.page)
        cls.page.goto(f"http://127.0.0.1:{cls.server.port}/?t={cls.settings.token}")
        cls.page.wait_for_selector("text=Connected", timeout=8000)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.thread.stop()

    # -- helpers ---------------------------------------------------------
    def shot(self, name):
        if SHOTS:
            Path(SHOTS).mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(Path(SHOTS) / f"{name}.png"))

    def touch(self, kind, points):
        self.cdp.send("Input.dispatchTouchEvent", {
            "type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(points)]})

    def settle(self, ms=120):
        self.page.wait_for_timeout(ms)

    def clear(self):
        self.settle(100)
        self.backend.events.clear()

    def pad_center(self):
        b = self.page.locator(".pad").bounding_box()
        return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2

    def go(self, tab):
        self.page.click(f"nav button:has-text('{tab}')")
        self.settle(150)

    def ev(self, kind):
        return [e for e in self.backend.events if e[0] == kind]

    # -- tests (named so they run in order) --------------------------------
    def test_01_pairs_and_shows_laptop_battery(self):
        self.assertIn("73%", self.page.inner_text(".top"))
        self.shot("01_trackpad_portrait")

    def test_02_one_finger_move_then_tap_click(self):
        self.go("Trackpad")
        cx, cy = self.pad_center()
        self.clear()
        self.touch("touchStart", [(cx, cy)])
        for i in range(1, 16):
            self.touch("touchMove", [(cx + i * 6, cy + i * 2)])
            self.page.wait_for_timeout(12)
        self.touch("touchEnd", [])
        self.settle(200)
        moved = sum(e[1] for e in self.ev("move"))
        self.assertGreater(moved, 40)
        self.assertEqual(self.ev("button"), [], "no click after a drag-move")
        self.clear()
        self.touch("touchStart", [(cx, cy)])
        self.page.wait_for_timeout(50)
        self.touch("touchEnd", [])
        self.settle(200)
        self.assertEqual(self.ev("button"), [("button", "l", True), ("button", "l", False)])

    def test_03_two_finger_scroll_and_right_click(self):
        cx, cy = self.pad_center()
        self.clear()
        self.touch("touchStart", [(cx - 30, cy), (cx + 30, cy)])
        for i in range(1, 12):
            self.touch("touchMove", [(cx - 30, cy + i * 8), (cx + 30, cy + i * 8)])
            self.page.wait_for_timeout(12)
        self.touch("touchEnd", [])
        self.settle(200)
        self.assertEqual(self.ev("move"), [], "scrolling must not move the cursor")
        wheel = self.ev("wheel")
        self.assertTrue(wheel and all(w[2] == 0 for w in wheel))
        # default is natural scrolling (like the laptop touchpad): content follows the fingers,
        # so fingers moving down => content moves down => positive (up) wheel
        self.assertGreater(sum(w[1] for w in wheel), 0)
        self.clear()
        self.touch("touchStart", [(cx - 30, cy), (cx + 30, cy)])
        self.page.wait_for_timeout(60)
        self.touch("touchEnd", [])
        self.settle(200)
        self.assertEqual(self.ev("button"), [("button", "r", True), ("button", "r", False)])

    def test_04_hold_to_drag_releases_button(self):
        cx, cy = self.pad_center()
        self.clear()
        self.touch("touchStart", [(cx, cy)])
        self.page.wait_for_timeout(550)
        self.assertEqual(self.ev("button"), [("button", "l", True)])
        for i in range(1, 8):
            self.touch("touchMove", [(cx + i * 10, cy)])
            self.page.wait_for_timeout(12)
        self.touch("touchEnd", [])
        self.settle(200)
        self.assertEqual(self.ev("button"), [("button", "l", True), ("button", "l", False)])
        self.assertGreater(sum(e[1] for e in self.ev("move")), 30)

    def test_04b_tap_then_swipe_selects(self):
        cx, cy = self.pad_center()
        self.page.wait_for_timeout(500)  # let any earlier tap expire
        self.clear()
        self.touch("touchStart", [(cx, cy)])
        self.page.wait_for_timeout(50)
        self.touch("touchEnd", [])
        self.page.wait_for_timeout(100)
        self.touch("touchStart", [(cx, cy)])
        for i in range(1, 10):
            self.touch("touchMove", [(cx + i * 12, cy)])
            self.page.wait_for_timeout(12)
        self.touch("touchEnd", [])
        self.settle(200)
        self.assertEqual(self.ev("button"), [("button", "l", True), ("button", "l", False),
                                             ("button", "l", True), ("button", "l", False)])
        self.assertGreater(sum(e[1] for e in self.ev("move")), 60)

    def test_05_three_finger_swipes(self):
        cx, cy = self.pad_center()
        for dx, dy, expect in ((0, -150, ["win", "tab"]), (0, 150, ["win", "d"])):
            self.clear()
            pts = [(cx - 40, cy), (cx, cy), (cx + 40, cy)]
            self.touch("touchStart", pts)
            for i in range(1, 11):
                self.touch("touchMove", [(x + dx * i / 10, y + dy * i / 10) for x, y in pts])
                self.page.wait_for_timeout(10)
            self.touch("touchEnd", [])
            self.settle(200)
            downs = [e[1] for e in self.ev("key") if e[2]]
            self.assertEqual(downs, [VK[k] for k in expect], expect)
            self.assertEqual(self.ev("move"), [])

    def test_05b_three_finger_swipe_switches_apps(self):
        cx, cy = self.pad_center()
        alt, tab, shift = VK["alt"], VK["tab"], VK["shift"]
        for dx, expect in ((-150, [(alt, True), (tab, True), (tab, False)]),
                           (150, [(alt, True), (shift, True), (tab, True), (tab, False), (shift, False)])):
            self.clear()
            pts = [(cx - 40, cy), (cx, cy), (cx + 40, cy)]
            self.touch("touchStart", pts)
            for i in range(1, 11):
                self.touch("touchMove", [(x + dx * i / 10, y) for x, y in pts])
                self.page.wait_for_timeout(10)
            self.touch("touchEnd", [])
            self.settle(150)
            keys = [(e[1], e[2]) for e in self.ev("key")]
            self.assertEqual(keys, expect)
            self.assertEqual(self.ev("move"), [])
            self.page.wait_for_timeout(1200)  # Alt is released shortly after the last swipe
            self.assertEqual([(e[1], e[2]) for e in self.ev("key")][-1], (alt, False))

    def test_06_disconnect_mid_drag_releases_button(self):
        cx, cy = self.pad_center()
        self.clear()
        self.touch("touchStart", [(cx, cy)])
        self.page.wait_for_timeout(550)
        self.assertIn(("button", "l", True), self.backend.events)
        self.thread.submit(self.server.disconnect_all())  # laptop kicks the phone mid-drag
        self.settle(400)
        self.assertEqual(self.server.mouse.held_buttons(), [])
        self.assertIn(("button", "l", False), self.backend.events)
        self.touch("touchEnd", [])
        # phone auto-reconnect is blocked after a host disconnect; reconnect manually
        self.page.reload()
        self.page.wait_for_selector("text=Connected", timeout=8000)

    def test_07_keyboard_text_and_shortcuts(self):
        self.go("Keyboard")
        self.shot("07_keyboard")
        self.clear()
        self.page.click("textarea")
        self.page.keyboard.type("hi")
        self.settle(200)
        units = [e[1] for e in self.ev("uni") if e[2]]
        self.assertEqual(units, [ord("h"), ord("i")])
        self.page.keyboard.press("Backspace")
        self.settle(200)
        self.assertIn(("key", VK["backspace"], True), self.backend.events)
        self.clear()
        self.page.click("button.kb.sc:has-text('Copy')")
        self.settle(150)
        self.assertEqual([e[1] for e in self.ev("key") if e[2]], [VK["ctrl"], VK["c"]])
        self.clear()
        self.page.click("button.kb.mod:has-text('Ctrl')")
        self.page.click("textarea")
        self.page.keyboard.type("a")
        self.settle(200)
        self.assertEqual([e[1] for e in self.ev("key") if e[2]], [VK["ctrl"], VK["a"]])
        self.clear()
        self.page.click("button.kb:has-text('Enter')")
        self.settle(150)
        self.assertIn(("key", VK["enter"], True), self.backend.events)

    def test_08_media_and_mouse_modes(self):
        self.go("Media")
        self.shot("08_media")
        self.clear()
        self.page.click("button.media-btn.primary")
        self.settle(150)
        self.assertIn(("key", MEDIA_VK["playpause"], True), self.backend.events)
        self.go("Mouse")
        self.shot("09_mouse")
        self.clear()
        self.page.click("button.mbtn.right")
        self.settle(150)
        self.assertEqual(self.ev("button"), [("button", "r", True), ("button", "r", False)])
        self.clear()
        self.page.click("button.chip:has-text('Drag lock')")
        self.settle(150)
        self.assertEqual(self.server.mouse.held_buttons(), ["l"])
        self.page.click("button.chip:has-text('Drag lock')")
        self.settle(150)
        self.assertEqual(self.server.mouse.held_buttons(), [])
        self.go("Trackpad")  # leaving the panel must never leave anything pressed
        self.assertEqual(self.server.mouse.held_buttons(), [])

    def test_09_settings_persist_and_sync(self):
        self.page.click("button[aria-label='Settings']")
        self.settle(300)
        self.shot("10_settings")
        self.page.fill("input[aria-label='Device name']", "Hawk iPhone")
        self.page.click("button[aria-label='Close settings']")
        self.page.reload()
        self.page.wait_for_selector("text=Connected", timeout=8000)
        self.page.click("button[aria-label='Settings']")
        self.assertEqual(self.page.input_value("input[aria-label='Device name']"), "Hawk iPhone")

    def test_09b_computer_display_orientation(self):
        if not self.page.locator(".sheet").count():  # the previous test may leave the sheet open
            self.page.click("button[aria-label='Settings']")
        sel = self.page.locator("select[aria-label='Display orientation']")
        sel.wait_for()
        self.page.wait_for_function("document.querySelector(\"select[aria-label='Display orientation']\").value === 'landscape'")
        self.assertEqual(sel.locator("option").all_inner_texts(),
                         ["Landscape", "Portrait", "Landscape (flipped)", "Portrait (flipped)"])
        sel.select_option("portrait")
        self.page.wait_for_selector("text=Keep this display orientation?")
        self.assertEqual(self.fake_display.cur, "portrait")
        self.shot("11_display_keep")
        self.page.click("text=Keep changes")
        self.page.wait_for_selector("text=Keep this display orientation?", state="detached")
        sel.select_option("landscape")
        self.page.wait_for_selector("text=Keep this display orientation?")
        self.page.click("button:has-text('Revert')")
        self.page.wait_for_selector("text=Keep this display orientation?", state="detached")
        self.assertEqual(self.fake_display.cur, "portrait")  # reverted to what was kept
        self.page.click("button[aria-label='Close settings']")

    def test_10_landscape_layout_and_no_errors(self):
        self.page.reload()
        self.page.wait_for_selector("text=Connected", timeout=8000)
        self.page.set_viewport_size({"width": 932, "height": 430})
        self.settle(300)
        self.shot("11_landscape")
        box = self.page.locator(".pad").bounding_box()
        self.assertGreater(box["width"], 500)
        self.page.set_viewport_size({"width": 430, "height": 932})
        self.assertEqual([e for e in self.errors if "favicon" not in e], [])

    def test_11_wrong_token_shows_pairing_screen(self):
        # A brand-new phone (empty storage): a wrong pairing token must not get in.
        # (A phone that already holds a valid device credential stays paired by design.)
        fresh = self.browser.new_context(viewport={"width": 430, "height": 932}, has_touch=True, is_mobile=True)
        page = fresh.new_page()
        page.goto(f"http://127.0.0.1:{self.server.port}/?t=wrongwrongwrongwrongwrong")
        page.wait_for_selector("text=Pairing expired", timeout=8000)
        fresh.close()


if __name__ == "__main__":
    unittest.main()
