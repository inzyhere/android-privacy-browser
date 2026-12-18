from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from tools import browser


class BrowserTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)

    def test_new_tab_search_controls_require_labels_privacy_and_no_second_input(self):
        layout = self.path / browser.NEW_TAB_LAYOUT
        layout.parent.mkdir(parents=True)
        resources = self.path / "chrome/android/chrome_java_resources.gni"
        resources.write_text("")
        buttons = "".join(f'<Button android:id="@+id/inzy_{key}" android:text="{key}"/>'
                          for key in ("ai_mode", "voice", "chat", "lens"))
        xml = ('<View xmlns:android="http://schemas.android.com/apk/res/android">'
               '<LinearLayout android:id="@+id/inzy_search_actions" android:visibility="gone">'
               f'{buttons}</LinearLayout></View>')
        layout.write_text(xml)
        browser.validate_search_actions(self.path)
        for broken, error in [
            (xml.replace("gone", "visible"), "hidden"),
            (xml.replace("inzy_chat", "inzy_voice"), "duplicate"),
            (xml.replace('android:text="voice"', ''), "label"),
            (xml.replace("</LinearLayout>", "<EditText/></LinearLayout>"), "input"),
            (xml.replace("<Button ", '<Button android:src="@drawable/inzy_missing" '), "Unpackaged"),
        ]:
            layout.write_text(broken)
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                browser.validate_search_actions(self.path)

    def test_filter_integrity_checked_on_every_use(self):
        parts = {"easylist": b"||ad.example^", "easyprivacy": b"||tracker.example^"}
        digests = {name: browser.sha(data) for name, data in parts.items()}
        for name, digest in digests.items():
            (self.path / digest).write_bytes(parts[name])
        with patch.dict(browser.LOCK, filters={**browser.LOCK["filters"], "sha256": digests}):
            rules = browser.filters(self.path)
            self.assertTrue(rules.startswith(b"||ad.example^\n||tracker.example^\n"))
            self.assertIn(b"||ad.doubleclick.net^$third-party\n", rules)
            (self.path / digests["easyprivacy"]).write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "easyprivacy"):
                browser.filters(self.path)

    def test_rejects_bad_download_before_caching(self):
        with patch("urllib.request.urlopen") as download:
            download.return_value.__enter__.return_value.read.return_value = b"server error"
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                browser.filters(self.path)
        self.assertEqual(list(self.path.iterdir()), [])

    def test_preserves_existing_build_directory(self):
        with self.assertRaisesRegex(ValueError, "new build directory"):
            browser.build(self.path, 1)

    def test_rejects_build_in_repository(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            browser.build(browser.ROOT / "build", 1)

    def test_apk_requires_uncompressed_nonempty_filter_and_arm64(self):
        apk = self.path / "sample.apk"
        for payload, compression, arch, error in [
            (b"", ZIP_STORED, "arm64-v8a", "filter"),
            (b"data", ZIP_DEFLATED, "arm64-v8a", "filter"),
            (b"data", ZIP_STORED, "x86", "ARM64"),
            (b"data", ZIP_STORED, "arm64-v8a", None),
        ]:
            with self.subTest(payload=payload, compression=compression, arch=arch):
                with ZipFile(apk, "w") as archive:
                    archive.writestr("assets/unindexed_ruleset", payload, compression)
                    archive.writestr(f"lib/{arch}/libchrome.so", b"sample")
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        browser.verify_apk(apk)
                else:
                    browser.verify_apk(apk)

    def test_rejects_missing_rules_or_bundled_crx(self):
        apk = self.path / "sample.apk"
        with ZipFile(apk, "w") as archive:
            archive.writestr("lib/arm64-v8a/libchrome.so", b"sample")
        with self.assertRaisesRegex(ValueError, "Missing filter"):
            browser.verify_apk(apk)
        with ZipFile(apk, "a") as archive:
            archive.writestr("assets/unindexed_ruleset", b"data")
            archive.writestr("assets/extra.crx", b"")
        with self.assertRaisesRegex(ValueError, "bundled CRX"):
            browser.verify_apk(apk)

    def test_abi_validation_rejects_mixed_and_wrong_targets(self):
        apk = self.path / "test.apk"
        for abi in ("armeabi-v7a", "arm64-v8a", "x86_64"):
            with ZipFile(apk, "w") as archive:
                archive.writestr("assets/unindexed_ruleset", b"rules")
                archive.writestr(f"lib/{abi}/libtest.so", b"test")
            browser.verify_apk(apk, abi)
            with ZipFile(apk, "a") as archive:
                archive.writestr("lib/x86/libother.so", b"other")
            with self.assertRaisesRegex(ValueError, "Expected only"):
                browser.verify_apk(apk, abi)
