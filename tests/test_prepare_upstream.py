from pathlib import Path
import unittest
from unittest.mock import patch

from tools.prepare_upstream import ORIGINS, load_pin, verify_gitlink

PIN = "a" * 40


class PrepareUpstreamTests(unittest.TestCase):
    def test_accepts_exact_pinned_origin_and_sha(self):
        url = ORIGINS["titanium"]
        self.assertEqual(load_pin({"titanium": {"url": url, "commit": PIN}}, "titanium"), (url, PIN))

    def test_rejects_moving_ref(self):
        with self.assertRaises(ValueError):
            load_pin({"titanium": {"url": ORIGINS["titanium"], "commit": "main"}}, "titanium")

    def test_rejects_mismatched_origin(self):
        with self.assertRaises(ValueError):
            load_pin({"titanium": {"url": "https://example.test/repo", "commit": PIN}}, "titanium")

    def test_gitlink_is_checked(self):
        with patch("tools.prepare_upstream.git", return_value=f"160000 commit {PIN}\tvanadium"):
            verify_gitlink(Path("."), PIN)
            with self.assertRaises(ValueError):
                verify_gitlink(Path("."), "b" * 40)
