from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools import build_site, export_source


class PublicSourceTests(unittest.TestCase):
    def test_public_manifest_has_safe_paths_and_mandatory_notices(self):
        names = export_source.REQUIRED
        for invalid in [".git/config", "foo/../../bar", "/tmp/data", "artifacts/file"]:
            with self.assertRaises(ValueError):
                export_source.reviewed_names("\n".join(sorted(names | {invalid})).encode())
        with self.assertRaises(ValueError):
            export_source.reviewed_names("\n".join(sorted(names - {"LICENSE"})).encode())

    def test_only_committed_allowlisted_blobs_export(self):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp) / "src"
            (repo / "tools").mkdir(parents=True)
            for file in export_source.REQUIRED:
                (repo / file).write_text("reviewed")
            (repo / export_source.MANIFEST).write_text("\n".join(sorted(export_source.REQUIRED)))
            (repo / "notes.txt").write_text("private history")
            def git(*args):
                subprocess.run(["git", *args], cwd=repo, check=True)
            git("init", "-q")
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "private history")
            (repo / "LICENSE").write_text("unreviewed")
            bundle = Path(tmp) / "out.zip"
            export_source.export(bundle, repo)
            with ZipFile(bundle) as archive:
                self.assertEqual(archive.comment, b"")
                self.assertEqual(set(archive.namelist()),
                                 {"inzy-browser/" + f for f in export_source.REQUIRED})
                self.assertEqual(archive.read("inzy-browser/LICENSE"), b"reviewed")

    def test_local_privacy_links(self):
        self.assertEqual(build_site.link("docs/index.md", "../PRIVACY.md"), "privacy.html")
        self.assertEqual(build_site.link("PRIVACY.md", "docs/features.md"), "features.html")
        with self.assertRaises(ValueError):
            build_site.link("docs/index.md", "../private.md")

    @unittest.skipUnless(shutil.which("pandoc"), "Pandoc needed for HTML rendering")
    def test_static_site(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            build_site.build(site)
            self.assertEqual({p.name for p in site.iterdir()}, set(build_site.PAGES.values()))
            self.assertIn('href="privacy.html"', (site / "index.html").read_text())
            self.assertIn("Google", (site / "privacy.html").read_text())
