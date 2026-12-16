from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import apply_android_history_tiles as tool


class HistoryTilesOverlayTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bridge = self.root / tool.BRIDGE
        self.bridge.parent.mkdir(parents=True)

    def test_restricts_the_native_callback_and_keeps_surrounding_code(self):
        self.bridge.write_text("/* upstream notice */\n" + tool.ANCHOR + "// JNI output\n")
        tool.apply(self.root)
        result = self.bridge.read_text()
        self.assertEqual(result, "/* upstream notice */\n" + tool.REPLACEMENT + "// JNI output\n")
        self.assertIn("suggestions.size() >= 8u", result)
        self.assertIn("tile.source != TileSource::TOP_SITES", result)
        self.assertIn("tile.visit_count <= 0", result)
        self.assertIn("!tile.url.SchemeIsHTTPOrHTTPS()", result)

    def test_rejects_missing_and_duplicate_anchors_without_writing(self):
        for fixture in ("new upstream code", tool.ANCHOR * 2):
            with self.subTest(fixture=fixture):
                self.bridge.write_text(fixture)
                with self.assertRaisesRegex(ValueError, "review the upstream rebase"):
                    tool.apply(self.root)
                self.assertEqual(self.bridge.read_text(), fixture)
