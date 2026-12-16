from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import bootstrap_chromium as tool
from tools.prepare_upstream import ORIGINS


class BootstrapTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        (self.inputs / ".gclient").write_bytes(b"reviewed config")
        (self.inputs / "filter_lists_easylist.txt").write_bytes(b"filters")
        self.lock = {name: {"url": ORIGINS[name], "commit": letter * 40}
                     for name, letter in zip(("chromium", "titanium", "vanadium", "depot_tools"), "abcd")}

    def test_small_host_stops_before_checkout(self):
        with patch.object(tool, "failures", return_value=["Not enough disk"]), \
             patch.object(tool, "checkout") as checkout:
            with self.assertRaisesRegex(ValueError, "Not enough disk"):
                tool.bootstrap(self.root, self.lock)
            checkout.assert_not_called()
        self.assertFalse((self.root / "chromium").exists())

    def test_exact_source_and_reviewed_config(self):
        with patch.object(tool, "failures", return_value=[]), \
             patch.object(tool, "verify_checkout"), patch.object(tool, "verify_gitlink"), \
             patch.object(tool, "git_bytes"), patch.object(tool, "reviewed_gclient", return_value=b"reviewed config"), \
             patch.object(tool, "render", return_value={"001.patch": b"test"}) as render, \
             patch.object(tool, "checkout") as checkout, patch.object(tool, "apply") as apply, \
             patch.object(tool, "git", return_value="patched-head"):
            self.assertEqual(tool.bootstrap(self.root, self.lock), "patched-head")
            src = self.root / "chromium" / "src"
            checkout.assert_called_once_with(src, ORIGINS["chromium"], "a" * 40)
            apply.assert_called_once_with(src, self.inputs, "a" * 40, render.return_value)
        self.assertEqual((self.root / "chromium" / ".gclient").read_bytes(), b"reviewed config")
        self.assertEqual((self.root / "vanadium").readlink(), Path("titanium/vanadium"))

    def test_rejects_changed_gclient_before_fetch(self):
        (self.inputs / ".gclient").write_bytes(b"unreviewed config")
        with patch.object(tool, "failures", return_value=[]), \
             patch.object(tool, "verify_checkout"), patch.object(tool, "verify_gitlink"), \
             patch.object(tool, "git_bytes"), patch.object(tool, "reviewed_gclient", return_value=b"reviewed config"), \
             patch.object(tool, "checkout") as checkout:
            with self.assertRaisesRegex(ValueError, "does not match"):
                tool.bootstrap(self.root, self.lock)
            checkout.assert_not_called()
        self.assertFalse((self.root / "chromium").exists())
