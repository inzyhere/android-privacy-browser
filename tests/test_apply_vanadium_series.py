from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.apply_vanadium_series import apply


class ApplySeriesTest(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.repo), "-c", "user.name=Test",
             "-c", "user.email=test@localhost", "-c", "commit.gpgSign=false", *args],
            stderr=subprocess.PIPE,
        )

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.repo = root / "src"
        self.repo.mkdir()
        self.inputs = root / "inputs"
        (self.inputs / "vanadium-series").mkdir(parents=True)
        self.file = self.repo / "browser.txt"
        self.git("init", "-q")
        self.file.write_text("original\n")
        self.git("add", "browser.txt")
        self.git("commit", "-qm", "Baseline")
        self.rev = self.git("rev-parse", "HEAD").decode().strip()
        self.file.write_text("updated\n")
        self.git("commit", "-qam", "Browser change")
        self.data = self.git("format-patch", "--stdout", "-1")
        self.name = "vanadium-series/001-browser.patch"
        (self.inputs / self.name).write_bytes(self.data)
        self.git("checkout", "-q", "--detach", self.rev)

    def test_applies_on_exact_clean_detached_base(self):
        apply(self.repo, self.inputs, self.rev, {self.name: self.data})
        self.assertEqual(self.file.read_text(), "updated\n")
        self.assertEqual(self.git("rev-parse", "HEAD^").decode().strip(), self.rev)

    def test_tampering_fails_before_git_am(self):
        (self.inputs / self.name).write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "does not match"):
            apply(self.repo, self.inputs, self.rev, {self.name: self.data})
        self.assertEqual(self.file.read_text(), "original\n")

    def test_refuses_dirty_checkout(self):
        self.file.write_text("local changes")
        with self.assertRaisesRegex(ValueError, "must be clean"):
            apply(self.repo, self.inputs, self.rev, {self.name: self.data})
        self.assertEqual(self.file.read_text(), "local changes")

    def test_conflict_restores_clean_base(self):
        name = "vanadium-series/002-conflict.patch"
        data = self.data.replace(b"-original\n", b"-nonexistent\n")
        (self.inputs / name).write_bytes(data)
        with self.assertRaises(subprocess.CalledProcessError):
            apply(self.repo, self.inputs, self.rev, {self.name: self.data, name: data})
        self.assertEqual(self.git("rev-parse", "HEAD").decode().strip(), self.rev)
        self.assertEqual(self.git("status", "--porcelain"), b"")
