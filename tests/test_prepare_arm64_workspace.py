from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import prepare_arm64_workspace as tool


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.dest = self.path / "build"
        self.snapshots = self.path / "snapshots"
        self.lock = {"depot_tools": {
            "url": "https://chromium.googlesource.com/chromium/tools/depot_tools.git",
            "commit": "e" * 40,
        }}

    def test_bad_filters_fail_before_creating_workspace(self):
        with patch.object(tool, "assemble", side_effect=ValueError("bad digest")), \
             patch.object(tool, "checkout_patch_sources") as checkout:
            with self.assertRaisesRegex(ValueError, "bad digest"):
                tool.prepare(self.dest, self.snapshots, {}, self.lock)
            checkout.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_stages_verified_data_and_fetches_pinned_sources(self):
        with patch.object(tool, "assemble", return_value=b"verified"), \
             patch.object(tool, "checkout_patch_sources") as patches, \
             patch.object(tool, "checkout") as checkout, \
             patch.object(tool, "stage") as stage:
            tool.prepare(self.dest, self.snapshots, {}, self.lock)
            patches.assert_called_once_with(self.dest / "titanium", self.lock)
            checkout.assert_called_once_with(self.dest / "depot_tools",
                                             self.lock["depot_tools"]["url"], "e" * 40)
            stage.assert_called_once_with(self.dest / "titanium", self.dest / "inputs",
                                          self.lock, filter_data=b"verified", include_series=True)
