import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools.audit import check_file
from tools.unsigned_apk import SIGNATURE, inventory, unsigned


class ReleaseTests(unittest.TestCase):
    def test_signing_files_and_private_material_blocked(self):
        for name in ["keys/release.jks", "upload.p12", "app.apk", ".env.local"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                check_file(name, b"")
        with self.assertRaises(ValueError):
            check_file("key.txt", b"-----BEGIN " + b"PRIVATE KEY-----")
        check_file("README.md", b"KEYSTORE_BASE64")

    def test_unpinned_actions_blocked(self):
        with self.assertRaises(ValueError):
            check_file(".github/workflows/task.yml", b"    - uses: actions/checkout@main")
        check_file(".github/workflows/task.yml", b"    - uses: actions/checkout@" + b"a" * 40)

    def test_keep_regular_apk_content(self):
        for name in ["META-INF/MANIFEST.MF", "META-INF/CERT.RSA", "META-INF/test.sf"]:
            self.assertIsNotNone(SIGNATURE.fullmatch(name))
        for name in ["resources.arsc", "META-INF/services/file", "assets/file.sf"]:
            self.assertIsNone(SIGNATURE.fullmatch(name))

    def test_duplicate_and_invalid_apk_entries_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "app.apk"
            with ZipFile(apk, "w") as archive:
                archive.writestr("assets/file", "content")
            with self.assertRaisesRegex(ValueError, "manifest"):
                unsigned(apk, Path(tmp) / "unsigned.apk", Path(tmp), {})
            with ZipFile(apk, "a") as archive, self.assertWarns(UserWarning):
                archive.writestr("assets/file", "duplicate")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                inventory(apk)
