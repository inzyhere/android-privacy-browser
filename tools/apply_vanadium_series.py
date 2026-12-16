"""Apply the reviewed Vanadium patch series to a disposable pinned Chromium checkout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from tools.prepare_upstream import ROOT, git, load_pin
from tools.vanadium_series import render


def verify_checkout(path, commit):
    if Path(git(path, "rev-parse", "--show-toplevel")).resolve() != path.resolve():
        raise ValueError(f"Expected a checked-out repository at {path}")
    if git(path, "rev-parse", "HEAD") != commit:
        raise ValueError(f"Unexpected base commit in {path}")


def apply(src, inputs, commit, series):
    verify_checkout(src, commit)
    if git(src, "status", "--porcelain=v1", "--untracked-files=all"):
        raise ValueError("Chromium checkout must be clean")
    if git(src, "rev-parse", "--abbrev-ref", "HEAD") != "HEAD":
        raise ValueError("Use a disposable detached Chromium checkout")
    for marker in ("rebase-apply", "rebase-merge", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD"):
        git_path = Path(git(src, "rev-parse", "--path-format=absolute", "--git-path", marker))
        if git_path.exists():
            raise ValueError("Finish the existing Git operation before applying patches")
    if not series:
        raise ValueError("Patch series is empty")
    # Compare prepared files to the pinned Git objects; apply only the
    # verified bytes copied to a private temporary directory.
    with tempfile.TemporaryDirectory(prefix="vanadium-series-") as directory:
        files = []
        for name, data in sorted(series.items()):
            if (inputs / name).read_bytes() != data:
                raise ValueError(f"Staged patch does not match pinned upstream: {name}")
            patch_file = Path(directory) / Path(name).name
            patch_file.write_bytes(data)
            files.append(str(patch_file))
        command = ["git", "-C", str(src), "-c", "core.hooksPath=/dev/null",
                   "-c", "commit.gpgSign=false", "-c", "user.name=Browser Build",
                   "-c", "user.email=build@localhost", "am"]
        try:
            subprocess.run(command + ["--whitespace=nowarn", "--keep-non-patch",
                                     "--no-3way", "--", *files], check=True)
        except subprocess.CalledProcessError:
            if Path(git(src, "rev-parse", "--path-format=absolute",
                        "--git-path", "rebase-apply")).exists():
                subprocess.run(command + ["--abort"], check=True)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    try:
        lock = json.loads((ROOT / "upstream.lock.json").read_text())
        _, chromium = load_pin(lock, "chromium")
        _, vanadium = load_pin(lock, "vanadium")
        upstream = args.workspace / "titanium" / "vanadium"
        verify_checkout(upstream, vanadium)
        src = args.workspace / "chromium" / "src"
        inputs = args.workspace / "inputs"
        apply(src, inputs, chromium, render(upstream, vanadium))
    except (OSError, TypeError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"Vanadium series not applied: {error}", file=sys.stderr)
        return 1
    print("Vanadium patch series applied. No dependencies synced and no APK built.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
