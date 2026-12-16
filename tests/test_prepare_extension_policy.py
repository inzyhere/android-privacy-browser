import unittest
from unittest.mock import patch

from tools.prepare_extension_policy import OMIT, git_blob_id, reviewed_script


class ExtensionPolicyTests(unittest.TestCase):
    def test_git_hash_uses_blob_header(self):
        self.assertEqual(git_blob_id(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")

    def test_refuses_unreviewed_script(self):
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            reviewed_script(b"#!/bin/bash\n")

    def test_removes_only_reviewed_lines(self):
        lines = [f"line {n}\n".encode() for n in range(1, 170)]
        data = b"".join(lines)
        with patch("tools.prepare_extension_policy.REVIEWED_BLOB", git_blob_id(data)):
            self.assertEqual(
                reviewed_script(data),
                b"".join(line for n, line in enumerate(lines, 1) if n not in OMIT),
            )
