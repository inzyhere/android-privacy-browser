from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import apply_android_ntp_logo_policy as tool


class AndroidNtpLogoPolicyTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / tool.NTP).mkdir(parents=True)

    def test_skips_logo_initialization_without_changing_provider_identity(self):
        provider_identity = "        mIsDefaultSearchEngineGoogle = service.isGoogle();\n"
        search_box = "        initializeSearchBoxTextView();\n"
        (self.root / tool.PAGE).write_text(tool.PROVIDER_REPORTED + provider_identity)
        (self.root / tool.COORDINATOR).write_text(tool.LOGO_INIT + search_box)
        tool.apply(self.root)
        self.assertEqual((self.root / tool.PAGE).read_text(), tool.PROVIDER_HIDDEN + provider_identity)
        self.assertEqual((self.root / tool.COORDINATOR).read_text(), tool.LOGO_SKIPPED + search_box)

    def test_drift_does_not_partially_apply(self):
        (self.root / tool.PAGE).write_text(tool.PROVIDER_REPORTED)
        (self.root / tool.COORDINATOR).write_text(tool.LOGO_INIT * 2)
        with self.assertRaisesRegex(ValueError, "NewTabPageCoordinator.java"):
            tool.apply(self.root)
        self.assertEqual((self.root / tool.PAGE).read_text(), tool.PROVIDER_REPORTED)
