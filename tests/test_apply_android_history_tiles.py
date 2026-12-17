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
        self.top_sites = self.root / tool.TOP_SITES
        self.ntp_utils = self.root / tool.NTP_UTILS
        for path, anchor in (
            (self.top_sites, tool.TOP_SITES_ANCHOR), (self.ntp_utils, tool.NTP_UTILS_ANCHOR)
        ):
            path.parent.mkdir(parents=True)
            path.write_text(anchor + "\n")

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

    def test_repeat_queries_are_disabled_only_on_android(self):
        self.bridge.write_text(tool.ANCHOR)
        tool.apply(self.root)
        result = self.top_sites.read_text()
        android, desktop = result.split("#else\n")
        self.assertIn("#if BUILDFLAG(IS_ANDROID)", android)
        self.assertIn("request->queries = KeywordSearchTermVisitList();", android)
        self.assertNotIn("QueryMostRepeatedQueriesForKeyword", android)
        self.assertEqual(desktop, tool.TOP_SITES_ANCHOR + "\n#endif\n")

    def test_android_uses_neither_aurora_ai_shortcut_layout(self):
        self.bridge.write_text(tool.ANCHOR)
        tool.apply(self.root)
        self.assertEqual(self.ntp_utils.read_text(), tool.NTP_UTILS_REPLACEMENT + "\n")

    def test_java_anchor_drift_leaves_native_sources_untouched(self):
        self.bridge.write_text(tool.ANCHOR)
        self.ntp_utils.write_text("changed upstream")
        with self.assertRaisesRegex(ValueError, "NewTabPageUtils.java"):
            tool.apply(self.root)
        self.assertEqual(self.bridge.read_text(), tool.ANCHOR)
        self.assertEqual(self.top_sites.read_text(), tool.TOP_SITES_ANCHOR + "\n")
