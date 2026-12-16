from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import apply_top_omnibox as tool


class TopOmniboxOverlayTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.controller = self.root / tool.CONTROLLER
        self.main = self.root / tool.MAIN_SETTINGS
        self.appearance = self.root / tool.APPEARANCE_SETTINGS
        for path, source in (
            (self.controller, "".join(tool.ELIGIBILITY_IMPORTS) + tool.CONTROLLER_BEFORE),
            (self.main, tool.PREFERENCE_IMPORT + tool.MAIN_SETTINGS_BEFORE),
            (self.appearance, tool.PREFERENCE_IMPORT + tool.APPEARANCE_SETTINGS_BEFORE),
        ):
            path.parent.mkdir(parents=True)
            path.write_text(source)

    def test_disables_moves_and_uses_same_gate_for_both_settings_locations(self):
        tool.apply(self.root)
        self.assertEqual(self.controller.read_text(), tool.CONTROLLER_AFTER)
        for path in (self.main, self.appearance):
            output = path.read_text()
            self.assertEqual(output.count(tool.CONTROLLER_IMPORT), 1)
            self.assertIn("return ToolbarPositionController.isToolbarPositionCustomizationEnabled(", output)

    def test_rejects_upstream_drift_before_modifying_other_files(self):
        before = self.controller.read_text()
        self.appearance.write_text(tool.APPEARANCE_SETTINGS_BEFORE * 2)
        with self.assertRaisesRegex(ValueError, "AppearanceSettingsFragment.java"):
            tool.apply(self.root)
        self.assertEqual(self.controller.read_text(), before)
