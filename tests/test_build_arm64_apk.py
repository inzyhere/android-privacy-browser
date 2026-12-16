import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import build_arm64_apk as tool
from tools.prepare_upstream import ORIGINS


class ApkDriverTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "chromium" / "src"
        self.labels = self.src / tool.apply_browser_labels.CHANNEL_LABELS
        self.labels.parent.mkdir(parents=True)
        labels = ["<resources>"] + [
            f'<string name="{key}" translatable="false">Titanium{suffix}</string>'
            for key, suffix in tool.apply_browser_labels.LABELS.items()
        ] + ["</resources>"]
        self.labels.write_text("\n".join(labels))
        self.bridge = self.src / tool.apply_android_history_tiles.BRIDGE
        self.bridge.parent.mkdir(parents=True)
        self.bridge.write_text(tool.apply_android_history_tiles.ANCHOR)
        overlay = tool.apply_android_history_tiles
        for relative_path, anchor in (
            (overlay.TOP_SITES, overlay.TOP_SITES_ANCHOR),
            (overlay.NTP_UTILS, overlay.NTP_UTILS_ANCHOR),
        ):
            target = self.src / relative_path
            target.parent.mkdir(parents=True)
            target.write_text(anchor)
        position_overlay = tool.apply_top_omnibox
        for path, snippet in (
            (position_overlay.CONTROLLER,
             "".join(position_overlay.ELIGIBILITY_IMPORTS) + position_overlay.CONTROLLER_BEFORE),
            (position_overlay.MAIN_SETTINGS,
             position_overlay.PREFERENCE_IMPORT + position_overlay.MAIN_SETTINGS_BEFORE),
            (position_overlay.APPEARANCE_SETTINGS,
             position_overlay.PREFERENCE_IMPORT + position_overlay.APPEARANCE_SETTINGS_BEFORE),
        ):
            target = self.src / path
            target.parent.mkdir(parents=True)
            target.write_text(snippet)
        logo_overlay = tool.apply_android_ntp_logo_policy
        for path, snippet in logo_overlay.ANCHORS:
            target = self.src / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(snippet)
        self.filter_dir = self.src / "titanium" / "android_config" / "filter_lists"
        self.filter_dir.mkdir(parents=True)
        self.input = self.root / "inputs"
        self.input.mkdir()
        (self.root / "vanadium").symlink_to("titanium/vanadium")
        self.lock = {n: {"url": ORIGINS[n], "commit": c * 40} for n, c in
                     zip(("chromium", "vanadium", "titanium", "depot_tools"), "abcd")}
        self.lock["chromium"]["version"] = "159.0.8154.58"
        (self.src.parent / "bootstrap.json").write_text(json.dumps(
            {"chromium_base": "a" * 40, "patched_head": "e" * 40}))
        self.data = {".gclient": b"config", "reviewed-patch.sh": b"patch",
                     "args.gn": b"gn", tool.FILTER: b"filters"}
        for name, data in self.data.items():
            (self.input / name).write_bytes(data)
        (self.src.parent / ".gclient").write_bytes(self.data[".gclient"])
        (self.input / "build-inputs.json").write_text(json.dumps(
            {"sha256": {tool.FILTER: hashlib.sha256(b"filters").hexdigest()}}))

    def invoke(self, runner):
        with patch.object(tool, "verify_checkout"), patch.object(tool, "git", return_value=""), \
             patch.object(tool, "git_bytes"), patch.object(tool, "reviewed_gclient", return_value=b"config"), \
             patch.object(tool, "reviewed_script", return_value=b"patch"), \
             patch.object(tool, "configure", return_value="gn"), \
             patch.object(tool.subprocess, "run", side_effect=runner):
            return tool.build(self.root, self.lock)

    def test_runs_only_reviewed_sequence_and_arm64_target(self):
        calls = []

        def runner(args, **kwargs):
            self.assertEqual(kwargs["env"]["DEPOT_TOOLS_UPDATE"], "0")
            calls.append(Path(args[0]).name)
            if "runhooks" in args:
                self.assertEqual((self.filter_dir / tool.FILTER).read_bytes(), b"filters")
            if args[0] == "bash":
                self.assertEqual(kwargs["input"], tool.VERSION_HELPER + b"patch")
            if Path(args[0]).name == "gn":
                self.assertIn('>Inzy</string>', self.labels.read_text())
                self.assertIn("suggestions.size() >= 8u", self.bridge.read_text())
            if args[-1] == "chrome_public_apk":
                output = self.src / tool.OUTPUT / "apks"
                output.mkdir()
                (output / "ChromePublic.apk").write_bytes(b"fixture apk")
        apk = self.invoke(runner)
        self.assertEqual(apk.name, "ChromePublic.apk")
        self.assertEqual(calls, ["ensure_bootstrap", "gclient", "gclient", "bash", "gn", "autoninja"])

    def test_modified_filters_fail_before_running_any_tools(self):
        (self.input / tool.FILTER).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            self.invoke(lambda *_, **__: self.fail("unexpected subprocess"))
