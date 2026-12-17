"""Exercise the Buildkite wrapper with a fixture compiler and local artifact recorder."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools.prepare_upstream import ROOT


class BuildkiteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.script = self.work / ".buildkite/build-android.sh"
        self.script.parent.mkdir()
        shutil.copy(ROOT / ".buildkite/build-android.sh", self.script)
        self.revision = "a" * 40
        self.env = dict(os.environ, BUILDKITE="true", BUILDKITE_COMMIT=self.revision,
                        INZY_BUILD_ROOT=str(self.work), INZY_JOBS="2",
                        PATH=f"{self.work}:{os.defpath}")
        self.stub("git", f'echo {self.revision}')
        self.stub("python3", """
if [[ "$*" == "-m unittest discover -s tests -q" || "$1" == tools/check_build_host.py ]]; then
    exit 0
fi
[[ "$1 $2 $3" == "-m tools.browser build" && ! -e "$4" ]]
if [[ "${INZY_INSTALL_DEPS:-0}" == 1 ]]; then
    [[ "$5 $6" == "--jobs 2" && "$#" == 6 && "$DEBIAN_FRONTEND" == noninteractive ]]
else
    [[ "$5 $6 $7" == "--deps-installed --jobs 2" && "$#" == 7 ]]
fi
if [[ "${FAIL_COMPILE:-}" == yes ]]; then exit 3; fi
mkdir -p "$4/src/out/Inzy/apks"
printf test > "$4/src/out/Inzy/apks/ChromePublic.apk"
""")
        self.stub("buildkite-agent", """
[[ "$1 $2" == "artifact upload" ]]
tr ';' '\\n' <<< "$3" > uploaded
""")

    def stub(self, name, body):
        path = self.work / name
        path.write_text("#!/bin/bash\nset -eu\n" + body)
        path.chmod(0o755)

    def invoke(self, **overrides):
        return subprocess.run(["bash", str(self.script)], cwd=self.work,
                              env={**self.env, **overrides}, capture_output=True, text=True)

    def test_verified_build_stages_test_artifact_hash_and_revision(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        files = [self.work / line for line in (self.work / "uploaded").read_text().splitlines()]
        self.assertEqual([p.name for p in files], ["Inzy-arm64-test.apk", "SHA256SUMS", "SOURCE_COMMIT"])
        self.assertEqual(files[2].read_text().strip(), self.revision)
        subprocess.run(["sha256sum", "--check", "SHA256SUMS"], cwd=files[0].parent,
                       check=True, capture_output=True)

    def test_ephemeral_worker_can_opt_in_to_pinned_dependency_installer(self):
        result = self.invoke(INZY_INSTALL_DEPS="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.work / "uploaded").exists())

    def test_no_artifacts_for_wrong_commit_invalid_jobs_or_failed_build(self):
        for args in ({"BUILDKITE_COMMIT": "b" * 40}, {"INZY_JOBS": "0"}, {"INZY_INSTALL_DEPS": "yes"},
                     {"FAIL_COMPILE": "yes"}):
            with self.subTest(args=args):
                self.assertNotEqual(self.invoke(**args).returncode, 0)
                self.assertFalse((self.work / "uploaded").exists())
