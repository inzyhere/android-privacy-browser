from pathlib import Path
import unittest
from unittest.mock import patch

from tools import vanadium_series as tool


def entry(name, meta=b"100644 blob " + b"a" * 40):
    return meta + b"\t" + name


class VanadiumSeriesTest(unittest.TestCase):
    def test_sorted_and_excludes_duplicate_subsystems(self):
        self.assertEqual(tool.select([
            entry(b"003-another.patch"), entry(b"001-remove-PDF.patch"),
            entry(b"002-keep.patch"), entry(b"008-trichrome-apk-build-targets.patch"),
        ]), ["002-keep.patch", "003-another.patch"])

    def test_rejects_symlink(self):
        with self.assertRaisesRegex(ValueError, "Unexpected entry"):
            tool.select([entry(b"bad.patch", b"120000 blob " + b"a" * 40)])

    def test_render_from_git_objects(self):
        rev = "a" * 40
        with patch.object(tool.subprocess, "check_output",
                          side_effect=[entry(b"001-keep.patch") + b"\0",
                                       b"VANADIUM Vanadium vanadium\n"]) as invoke:
            self.assertEqual(tool.render(Path("/example"), rev),
                             {"vanadium-series/001-keep.patch": b"TITANIUM Titanium titanium\n"})
        self.assertEqual(invoke.call_args.args[0][-1], f"{rev}:patches/001-keep.patch")
