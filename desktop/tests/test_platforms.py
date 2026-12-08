"""Cross-platform pieces that can be verified without a Mac or a Linux desktop."""
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from airtrack.config import autostart
from airtrack.input import linuxuinput as lu
from airtrack.input import macos as mac
from airtrack.input.keys import KEY_NAMES, MEDIA_NAMES, MEDIA_VK, VK
from airtrack.input.shortcuts import to_mac
from airtrack.input.system import _linux, parse_pmset
from airtrack.server.netinfo import parse_addr_output

# Every shortcut the phone app can send by default / from its presets.
APP_COMBOS = [
    ["win", "tab"], ["win", "d"], ["ctrl", "win", "right"], ["ctrl", "win", "left"], ["alt", "tab"],
    ["win", "up"], ["win", "down"], ["win", "left"], ["win", "right"], ["win", "s"], ["win", "a"], ["win", "n"],
    ["win", "e"], ["win"], ["escape"], ["alt", "left"], ["alt", "right"], ["ctrl", "tab"], ["ctrl", "shift", "tab"],
    ["ctrl", "c"], ["ctrl", "v"], ["ctrl", "x"], ["ctrl", "z"], ["ctrl", "y"], ["ctrl", "a"], ["ctrl", "s"],
    ["ctrl", "f"], ["ctrl", "w"],
]


class TestKeyMaps(unittest.TestCase):
    def test_linux_covers_every_key_and_media(self):
        for name in KEY_NAMES:
            self.assertIn(VK[name], lu.VK_TO_KEY, name)
        for name in MEDIA_NAMES:
            self.assertIn(MEDIA_VK[name], lu.VK_TO_KEY, name)

    def test_mac_covers_every_key_and_media(self):
        for name in KEY_NAMES:
            self.assertIn(VK[name], mac.VK_TO_MAC, name)
        for name in MEDIA_NAMES:
            self.assertIn(MEDIA_VK[name], mac.MEDIA_VK_TO_NX, name)

    def test_linux_codes_unique_per_key(self):
        codes = [lu.VK_TO_KEY[VK[n]] for n in KEY_NAMES]
        self.assertEqual(len(codes), len(set(codes)))

    def test_mac_codes_unique_per_key(self):
        codes = [mac.VK_TO_MAC[VK[n]] for n in KEY_NAMES]
        self.assertEqual(len(codes), len(set(codes)))

    def test_known_codes(self):
        self.assertEqual(lu.VK_TO_KEY[VK["a"]], 30)
        self.assertEqual(lu.VK_TO_KEY[VK["enter"]], 28)
        self.assertEqual(mac.VK_TO_MAC[VK["a"]], 0)
        self.assertEqual(mac.VK_TO_MAC[VK["enter"]], 36)
        self.assertEqual(mac.VK_TO_MAC[VK["ctrl"]], 55)  # Ctrl acts as Command

    def test_mac_shortcut_translation_is_valid(self):
        for combo in APP_COMBOS:
            out = to_mac(combo)
            self.assertTrue(out)
            for n in out:
                self.assertIn(n, mac.MAC_KEY, f"{combo} -> {out}")

    def test_mac_shortcuts(self):
        self.assertEqual(to_mac(["ctrl", "c"]), ["cmd", "c"])
        self.assertEqual(to_mac(["win", "tab"]), ["control", "up"])
        self.assertEqual(to_mac(["ctrl", "tab"]), ["control", "tab"])
        self.assertEqual(to_mac(["ctrl", "shift", "tab"]), ["control", "shift", "tab"])
        self.assertEqual(to_mac(["alt", "tab"]), ["cmd", "tab"])
        self.assertEqual(to_mac(["ctrl", "y"]), ["cmd", "shift", "z"])


class TestLinuxInput(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False)
        self.fd = os.open(self.tmp.name, os.O_RDWR)
        self.dev = lu.LinuxInput(fd=self.fd)

    def tearDown(self):
        os.close(self.fd)
        os.unlink(self.tmp.name)

    def events(self):
        data = Path(self.tmp.name).read_bytes()
        size = struct.calcsize("llHHi")
        return [struct.unpack("llHHi", data[i:i + size])[2:] for i in range(0, len(data), size)
                if struct.unpack("llHHi", data[i:i + size])[2] != lu.EV_SYN]

    def test_move_and_buttons(self):
        self.dev.move_relative(5, -3)
        self.dev.mouse_button("l", True)
        self.dev.mouse_button("l", False)
        self.assertEqual(self.events(), [
            (lu.EV_REL, lu.REL_X, 5), (lu.EV_REL, lu.REL_Y, -3),
            (lu.EV_KEY, lu.BTN_LEFT, 1), (lu.EV_KEY, lu.BTN_LEFT, 0)])

    def test_wheel_notches_and_hires(self):
        self.dev.wheel(60, 0)
        self.assertEqual(self.events(), [(lu.EV_REL, lu.REL_WHEEL_HI_RES, 60)])
        self.dev.wheel(60, 0)  # accumulates to one full notch
        ev = self.events()
        self.assertIn((lu.EV_REL, lu.REL_WHEEL, 1), ev)

    def test_wheel_direction_matches_windows(self):
        self.dev.wheel(-120, 120)
        ev = self.events()
        self.assertIn((lu.EV_REL, lu.REL_WHEEL, -1), ev)
        self.assertIn((lu.EV_REL, lu.REL_HWHEEL, 1), ev)

    def test_ascii_text(self):
        for ch in "aA":
            u = ord(ch)
            self.dev.unicode_unit(u, True)
            self.dev.unicode_unit(u, False)
        ev = self.events()
        self.assertEqual(ev[:2], [(lu.EV_KEY, 30, 1), (lu.EV_KEY, 30, 0)])
        self.assertEqual(ev[2:6], [(lu.EV_KEY, 42, 1), (lu.EV_KEY, 30, 1), (lu.EV_KEY, 30, 0), (lu.EV_KEY, 42, 0)])

    def test_unicode_text_uses_ctrl_shift_u(self):
        self.dev.unicode_unit(0xE9, True)  # e-acute
        self.dev.unicode_unit(0xE9, False)
        ev = self.events()
        self.assertEqual(ev[0], (lu.EV_KEY, lu.KEY_LCTRL, 1))
        self.assertIn((lu.EV_KEY, lu.KEY_U, 1), ev)
        # hex digits "e9" then space
        keys = [e[1] for e in ev if e[2] == 1]
        self.assertEqual(keys[-3:], [lu._HEXKEY["e"], lu._HEXKEY["9"], lu.KEY_SPACE])

    def test_surrogate_pair_types_once(self):
        hi, lo = 0xD83D, 0xDE00  # U+1F600
        for u in (hi, lo):
            self.dev.unicode_unit(u, True)
            self.dev.unicode_unit(u, False)
        keys = [e[1] for e in self.events() if e[2] == 1]
        digits = [lu._HEXKEY[c] for c in "1f600"]
        self.assertEqual(keys[-6:], digits + [lu.KEY_SPACE])


class TestAutostart(unittest.TestCase):
    def test_mac_plist(self):
        text = autostart.mac_plist_text()
        self.assertIn(autostart.MAC_LABEL, text)
        self.assertIn("<string>-m</string>", text)
        self.assertIn("RunAtLoad", text)

    def test_linux_desktop(self):
        text = autostart.linux_desktop_text()
        self.assertIn("[Desktop Entry]", text)
        self.assertIn("-m", text)
        self.assertIn("--minimized", text)

    def test_roundtrip_linux_file(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["XDG_CONFIG_HOME"] = d
            try:
                p = autostart.linux_desktop_path()
                p.parent.mkdir(parents=True)
                p.write_text(autostart.linux_desktop_text())
                if sys.platform.startswith("linux"):
                    self.assertTrue(autostart.is_enabled())
                    autostart.set_enabled(False)
                    self.assertFalse(autostart.is_enabled())
                    autostart.set_enabled(True)
                    self.assertTrue(autostart.is_enabled())
            finally:
                os.environ.pop("XDG_CONFIG_HOME", None)


class TestSystemInfo(unittest.TestCase):
    def test_pmset(self):
        out = "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t83%; discharging; 4:10 remaining present: true"
        self.assertEqual(parse_pmset(out), {"pct": 83, "charging": False})
        out = " -InternalBattery-0 (id=1)\t100%; charged; 0:00 remaining present: true"
        self.assertEqual(parse_pmset(out), {"pct": 100, "charging": True})
        self.assertIsNone(parse_pmset("Now drawing from 'AC Power'"))

    def test_linux_battery(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "AC").mkdir()
            (root / "AC" / "type").write_text("Mains\n")
            (root / "BAT0").mkdir()
            (root / "BAT0" / "type").write_text("Battery\n")
            (root / "BAT0" / "capacity").write_text("57\n")
            (root / "BAT0" / "status").write_text("Charging\n")
            self.assertEqual(_linux(root), {"pct": 57, "charging": True})
            self.assertIsNone(_linux(root / "missing"))

    def test_parse_addresses(self):
        linux = "2: wlan0    inet 192.168.43.12/24 brd 192.168.43.255 scope global\n3: usb0 inet 192.168.42.129/24 scope global"
        self.assertEqual(parse_addr_output(linux), ["192.168.43.12", "192.168.42.129"])
        macos = "en0: flags=8863<UP>\n\tinet 172.20.10.2 netmask 0xfffffff0 broadcast 172.20.10.15\n\tinet6 fe80::1 prefixlen 64"
        self.assertEqual(parse_addr_output(macos), ["172.20.10.2"])


if __name__ == "__main__":
    unittest.main()
