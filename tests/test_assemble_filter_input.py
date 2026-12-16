import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import assemble_filter_input as tool


class AssembleFilterInputTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.lock_path = self.path / "filters.json"
        self.output = self.path / "filter_lists_easylist.txt"
        self.parts = {}
        for name in tool.SNAPSHOTS:
            data = f"! fixture {name}\n||{name}.example^\n".encode()
            (self.path / name).write_bytes(data)
            self.parts[name] = data
        self.lock = {name: hashlib.sha256(data).hexdigest() for name, data in self.parts.items()}
        self.lock_path.write_text(json.dumps(self.lock, sort_keys=True))

    def invoke(self):
        return subprocess.run(
            [sys.executable, "-m", "tools.assemble_filter_input", str(self.path),
             str(self.lock_path), str(self.output)],
            capture_output=True, text=True,
        )

    def test_cli_assembles_in_upstream_order(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = b"".join(self.parts.values())
        self.assertEqual(self.output.read_bytes(), expected)
        self.assertIn(hashlib.sha256(expected).hexdigest(), result.stdout)

    def test_cli_rejects_changed_input_without_creating_output(self):
        (self.path / tool.SNAPSHOTS[1]).write_bytes(b"tampered\n")
        result = self.invoke()
        self.assertEqual(result.returncode, 1)
        self.assertIn("checksum mismatch", result.stderr)
        self.assertFalse(self.output.exists())

    def test_cli_does_not_replace_output(self):
        self.output.write_bytes(b"original")
        self.assertEqual(self.invoke().returncode, 1)
        self.assertEqual(self.output.read_bytes(), b"original")

    def test_rejects_extra_snapshot_in_lock(self):
        with self.assertRaisesRegex(ValueError, "exactly the three"):
            tool.assemble(self.path, self.lock | {"other.txt": "0" * 64})

    def test_rejects_non_text_even_if_checksum_matches(self):
        name = tool.SNAPSHOTS[0]
        data = b"one\x00two\n"
        (self.path / name).write_bytes(data)
        self.lock[name] = hashlib.sha256(data).hexdigest()
        with self.assertRaisesRegex(ValueError, "UTF-8 text"):
            tool.assemble(self.path, self.lock)

    def test_preserves_list_boundary_when_final_newline_is_missing(self):
        name = tool.SNAPSHOTS[0]
        data = self.parts[name].rstrip(b"\n")
        (self.path / name).write_bytes(data)
        self.lock[name] = hashlib.sha256(data).hexdigest()
        self.assertEqual(tool.assemble(self.path, self.lock), b"".join(self.parts.values()))
