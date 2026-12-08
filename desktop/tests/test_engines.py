import ctypes
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from airtrack.input import winapi
from airtrack.input.backend import RecordingInput
from airtrack.input.keyboard import KeyboardEngine
from airtrack.input.keys import MEDIA_VK, VK
from airtrack.input.mouse import MouseEngine


class WinStructTests(unittest.TestCase):
    def test_layout_matches_windows_x64(self):
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(ctypes.sizeof(winapi.INPUT), 40)
            self.assertEqual(ctypes.sizeof(winapi.MOUSEINPUT), 32)
            self.assertEqual(ctypes.sizeof(winapi.KEYBDINPUT), 24)
        else:
            self.assertEqual(ctypes.sizeof(winapi.INPUT), 28)

    def test_mouse_input_negative_deltas_and_wheel(self):
        i = winapi.mouse_input(-5, 7, 0, winapi.MOUSEEVENTF_MOVE)
        self.assertEqual((i.mi.dx, i.mi.dy), (-5, 7))
        w = winapi.mouse_input(data=-120, flags=winapi.MOUSEEVENTF_WHEEL)
        self.assertEqual(w.mi.mouseData, 0xFFFFFF88)  # two's complement DWORD

    def test_unicode_key_input(self):
        k = winapi.key_input(0, 0x1F600 & 0xFFFF, winapi.KEYEVENTF_UNICODE)
        self.assertEqual(k.ki.dwFlags, winapi.KEYEVENTF_UNICODE)


class MouseTests(unittest.TestCase):
    def setUp(self):
        self.b = RecordingInput()
        self.m = MouseEngine(self.b)
        self.m.configure(sens=1.0, accel=0.0)

    def moves(self):
        return [e for e in self.b.events if e[0] == "move"]

    def test_linear_motion_with_subpixel_carry(self):
        for _ in range(12):
            self.m.move(0.25, 0.0, 16)
        total = sum(e[1] for e in self.moves())
        self.assertEqual(total, 3)  # 12 * 0.25 px, no drift lost

    def test_negative_motion_truncates_toward_zero(self):
        for _ in range(12):
            self.m.move(-0.25, 0.0, 16)
        self.assertEqual(sum(e[1] for e in self.moves()), -3)

    def test_acceleration_increases_gain_with_speed(self):
        self.m.configure(accel=1.0)
        self.assertGreater(self.m.gain(2.0), self.m.gain(0.1))
        self.assertAlmostEqual(self.m.gain(0.0), 1.0)

    def test_max_speed_cap(self):
        self.m.configure(max_speed=1000)
        self.m.move(4000, 0, 16)  # cap = 1000 px/s * 16ms = 16 px
        self.assertLessEqual(self.moves()[0][1], 16)

    def test_smoothing_conserves_distance(self):
        self.m.configure(smooth=0.6)
        self.m.move(30, 0, 16)
        guard = 0
        while self.m.has_backlog() and guard < 200:
            self.m.tick()
            guard += 1
        self.m.tick()
        self.assertAlmostEqual(sum(e[1] for e in self.moves()), 30, delta=1)

    def test_scroll_direction_and_remainder(self):
        self.m.scroll(0, 40)  # 40 px => one notch up
        self.assertEqual(self.b.events[-1], ("wheel", 120, 0))
        self.m.scroll(-40, 0)
        self.assertEqual(self.b.events[-1], ("wheel", 0, -120))

    def test_button_state_machine(self):
        self.m.button("l", "down", owner=1)
        self.m.button("l", "down", owner=1)  # duplicate ignored
        self.assertEqual([e for e in self.b.events if e[0] == "button"], [("button", "l", True)])
        self.m.release_all(owner=2)  # other owner: untouched
        self.assertEqual(self.m.held_buttons(), ["l"])
        self.m.release_all(owner=1)
        self.assertEqual(self.m.held_buttons(), [])
        self.assertEqual(self.b.events[-1], ("button", "l", False))

    def test_click_is_down_up(self):
        self.m.button("r", "click")
        self.assertEqual(self.b.events, [("button", "r", True), ("button", "r", False)])


class KeyboardTests(unittest.TestCase):
    def setUp(self):
        self.b = RecordingInput()
        self.k = KeyboardEngine(self.b)

    def test_combo_order_and_release(self):
        self.k.combo(["c", "ctrl"])
        self.assertEqual(self.b.events, [
            ("key", VK["ctrl"], True), ("key", VK["c"], True),
            ("key", VK["c"], False), ("key", VK["ctrl"], False)])

    def test_win_d_and_alt_tab(self):
        self.k.combo(["win", "d"])
        self.k.combo(["alt", "tab"])
        downs = [e[1] for e in self.b.events if e[2]]
        self.assertEqual(downs, [VK["win"], VK["d"], VK["alt"], VK["tab"]])

    def test_text_unicode_and_newline(self):
        self.k.text("a\né")
        kinds = [e[0] for e in self.b.events]
        self.assertEqual(kinds.count("uni"), 4)  # a down/up, é down/up
        self.assertIn(("key", VK["enter"], True), self.b.events)

    def test_text_surrogate_pair(self):
        self.k.text("\U0001F600")
        units = [e[1] for e in self.b.events if e[2]]
        self.assertEqual(units, [0xD83D, 0xDE00])

    def test_media_keys(self):
        self.k.media("playpause")
        self.assertEqual(self.b.events[0], ("key", MEDIA_VK["playpause"], True))

    def test_held_modifier_released_on_disconnect(self):
        self.k.key("shift", "down", owner=7)
        self.k.release_all(owner=7)
        self.assertEqual(self.b.events[-1], ("key", VK["shift"], False))


if __name__ == "__main__":
    unittest.main()
