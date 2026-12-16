from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

from tools import apply_indster_labels as tool


class TestLabels(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / tool.CHANNEL_LABELS
        self.path.parent.mkdir(parents=True)
        self.data = (
            "<!-- Copyright The Titanium Authors -->\n"
            "<resources>\n"
            + "".join(f'<string name="{key}" translatable="false">Titanium{suffix}</string>\n'
                      for key, suffix in tool.LABELS.items())
            + "</resources>\n"
        ).encode()
        self.path.write_bytes(self.data)

    def test_changes_visible_labels_only(self):
        tool.apply(self.root)
        result = self.path.read_bytes()
        self.assertIn(b"<!-- Copyright The Titanium Authors -->", result)
        self.assertEqual(
            {node.attrib["name"]: node.text for node in ElementTree.fromstring(result)},
            {key: "Indster" + suffix for key, suffix in tool.LABELS.items()},
        )

    def test_aborts_without_writing_on_drift(self):
        wrong = self.data.replace(b"Titanium quick action search", b"Upstream quick action search")
        self.path.write_bytes(wrong)
        with self.assertRaisesRegex(ValueError, "quick_action_search_widget_title"):
            tool.apply(self.root)
        self.assertEqual(self.path.read_bytes(), wrong)
