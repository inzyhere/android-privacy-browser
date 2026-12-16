import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import stage_arm64_inputs as staging
from tools.prepare_upstream import ORIGINS


class StageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.checkout = self.root / "upstream"
        self.destination = self.root / "inputs"
        self.titanium = "a" * 40
        self.vanadium = "b" * 40
        self.lock = {
            "target": "android-arm64",
            "titanium": {"url": ORIGINS["titanium"], "commit": self.titanium},
            "depot_tools": {"url": ORIGINS["depot_tools"], "commit": "e" * 40},
            "chromium": {"url": ORIGINS["chromium"], "version": "159.0.8154.58", "commit": "d" * 40},
            "vanadium": {"url": ORIGINS["vanadium"], "commit": self.vanadium},
        }
        self.gn = b'target_os = "android"\nis_desktop_android = true\ntarget_cpu = "arm"\nchrome_public_manifest_package = "io.github.jqssun.helium"\n'

    def stage(self, *, vanadium=None, script=b"echo never-run\n"):
        git = [
            self.titanium, f"160000 commit {self.vanadium}\tvanadium",
            str(self.checkout / "vanadium"), vanadium or self.vanadium,
        ]
        with patch.object(staging, "git", side_effect=git) as read_git, \
             patch("tools.prepare_upstream.git", read_git), \
             patch.object(staging, "git_bytes", side_effect=[b"config", self.gn, script]) as read, \
             patch.object(staging, "reviewed_gclient", return_value=b"reviewed-config"), \
             patch.object(staging, "reviewed_script", side_effect=lambda data: data):
            staging.stage(self.checkout, self.destination, self.lock)
            read.assert_any_call(self.checkout, f"{self.titanium}:patch.sh")

    def test_writes_arm64_profile_and_manifest(self):
        self.stage()
        manifest = json.loads((self.destination / "build-inputs.json").read_text())
        profile = (self.destination / "args.gn").read_text()
        self.assertIn('target_cpu = "arm64"', profile)
        self.assertIn(staging.TEST_PACKAGE, profile)
        self.assertEqual(manifest["chromium"], self.lock["chromium"])
        self.assertEqual((self.destination / ".gclient").read_bytes(), b"reviewed-config")
        self.assertEqual(manifest["depot_tools"], self.lock["depot_tools"])
        for filename, expected in manifest["sha256"].items():
            self.assertEqual(hashlib.sha256((self.destination / filename).read_bytes()).hexdigest(), expected)

    def test_rejects_mismatched_vanadium_without_outputs(self):
        with self.assertRaisesRegex(ValueError, "Vanadium pin"):
            self.stage(vanadium="c" * 40)
        self.assertFalse(self.destination.exists())

    def test_refuses_to_overwrite_existing_bundle(self):
        self.destination.mkdir()
        sentinel = self.destination / "args.gn"
        sentinel.write_text("keep")
        with self.assertRaises(FileExistsError):
            self.stage()
        self.assertEqual(sentinel.read_text(), "keep")

    def test_rejects_unreviewed_gclient(self):
        with self.assertRaisesRegex(ValueError, "Unreviewed .gclient"):
            staging.reviewed_gclient(b"hooks = []\n")
