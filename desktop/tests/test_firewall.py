import tempfile
import unittest
from pathlib import Path

from airtrack.config import firewall
from airtrack.config.settings import Settings, load_settings, save_settings


class FirewallTests(unittest.TestCase):
    def test_rule_covers_every_profile_but_only_the_local_subnet(self):
        line = firewall.command_line(8765)
        self.assertIn("profile=any", line)
        self.assertIn("remoteip=LocalSubnet", line)
        self.assertIn("localport=8765", line)
        self.assertIn('delete rule name="MagicTracker"', line)  # replaces the old private-only rule

    def test_stale_block_rules_for_the_program_are_removed(self):
        line = firewall.command_line(8765, r"C:\Users\a\MagicTracker.exe")
        self.assertIn(r'delete rule name=all dir=in program="C:\Users\a\MagicTracker.exe"', line)
        self.assertLess(line.index("delete rule name=all"), line.index("add rule"))

    def test_not_windows_means_nothing_to_do(self):
        if not firewall.supported():
            self.assertTrue(firewall.is_open(8765))
            self.assertFalse(firewall.allow(8765))

    def test_asked_flag_is_saved(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            s = Settings()
            self.assertFalse(s.firewall_asked)
            s.firewall_asked = True
            save_settings(s, p)
            self.assertTrue(load_settings(p).firewall_asked)


if __name__ == "__main__":
    unittest.main()
