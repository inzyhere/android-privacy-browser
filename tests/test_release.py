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

    def test_publish_requires_reviewed_draft_with_notices_and_only_one_apk(self):
        from tools.release import reviewed_assets
        tag, digest = "v1.0.0", "a" * 64
        files = ["Inzy-arm64.apk", "SHA256SUMS", "THIRD_PARTY_NOTICES.md", "Inzy-source.tar.xz"]
        assets = [dict(id=i, name=n, state="uploaded", size=100) for i, n in enumerate(files)]
        draft = dict(draft=True, prerelease=False, tag_name=tag, body="Reviewed changes", assets=assets)
        self.assertEqual(len(reviewed_assets(draft, tag, digest)), 4)
        for change in [dict(draft=False), dict(prerelease=True), dict(tag_name="v1.0.1"),
                       dict(body=""), dict(assets=assets[:2]), dict(assets=assets + [assets[0]]),
                       dict(assets=assets + [dict(assets[0], id=10, name="unknown.apk")]),
                       dict(assets=[dict(assets[0], state="new")] + assets[1:])]:
            with self.assertRaises(ValueError):
                reviewed_assets(dict(draft, **change), tag, digest)
