"""Stage verified ARM64 build inputs without executing upstream scripts."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from tools.configure_arm64 import TEST_PACKAGE, configure
from tools.prepare_extension_policy import git_blob_id, reviewed_script
from tools.prepare_upstream import ROOT, git, load_pin, verify_gitlink
from tools.vanadium_series import render


# Review again on an upstream change; this is intentionally not a generic
# parser or executor for arbitrary .gclient files.
REVIEWED_GCLIENT = "ecabddc7b68c92eca2f6aed9dcf55d70e9c9b26a"


def reviewed_gclient(data):
    if git_blob_id(data) != REVIEWED_GCLIENT:
        raise ValueError("Unreviewed .gclient; review the new upstream before changing the pin")
    lines = data.splitlines(keepends=True)
    # Remove mutable filter downloads and the companion CRX hook. Keep
    # Chromium dependency settings and Vanadium subproject patching.
    return b"".join(lines[:15] + lines[27:37] + lines[46:])


def git_bytes(path, object_name):
    return subprocess.check_output(
        ["git", "-C", str(path), "show", object_name],
    )


def stage(checkout, destination, lock, *, filter_data=None, include_series=False):
    _, titanium = load_pin(lock, "titanium")
    _, vanadium = load_pin(lock, "vanadium")
    depot_url, depot_commit = load_pin(lock, "depot_tools")
    chromium_url, chromium_commit = load_pin(lock, "chromium")
    chromium_version = lock["chromium"]["version"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){3}", chromium_version):
        raise ValueError("Invalid Chromium version")
    if lock["target"] != "android-arm64":
        raise ValueError("Expected an Android ARM64 lock")
    if git(checkout, "rev-parse", "HEAD") != titanium:
        raise ValueError("Checkout does not match the Titanium pin")
    verify_gitlink(checkout, vanadium)
    child = checkout / "vanadium"
    # Check the worktree root: Git can otherwise resolve an empty
    # submodule directory to the parent repository.
    if Path(git(child, "rev-parse", "--show-toplevel")).resolve() != child.resolve():
        raise ValueError("Vanadium submodule checkout is missing")
    if git(child, "rev-parse", "HEAD") != vanadium:
        raise ValueError("Checkout does not match the Vanadium pin")
    inputs = {
        ".gclient": reviewed_gclient(git_bytes(checkout, f"{titanium}:.gclient")),
        "args.gn": configure(git_bytes(checkout, f"{titanium}:args.gn").decode()).encode(),
        "reviewed-patch.sh": reviewed_script(git_bytes(checkout, f"{titanium}:patch.sh")),
    }
    if filter_data is not None:
        inputs["filter_lists_easylist.txt"] = filter_data
    if include_series:
        inputs.update(render(child, vanadium))
    subprocess.run(["bash", "-n"], input=inputs["reviewed-patch.sh"], check=True)
    manifest = {
        "target": lock["target"],
        "test_package": TEST_PACKAGE,
        "titanium": titanium,
        "vanadium": vanadium,
        "chromium": {"url": chromium_url, "commit": chromium_commit, "version": chromium_version},
        "depot_tools": {"url": depot_url, "commit": depot_commit},
        "sha256": {name: hashlib.sha256(data).hexdigest() for name, data in inputs.items()},
    }
    if destination.resolve().is_relative_to(checkout.resolve()):
        raise ValueError("Choose a destination outside the upstream checkout")
    destination.mkdir(exist_ok=False)
    for name, data in inputs.items():
        output = destination / name
        output.parent.mkdir(exist_ok=True)
        output.write_bytes(data)
    # A bundle is ready for review only if its manifest is present.
    (destination / "build-inputs.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("titanium_checkout", type=Path)
    parser.add_argument("destination", type=Path, help="new directory outside the upstream checkout")
    args = parser.parse_args()
    try:
        stage(args.titanium_checkout, args.destination,
              json.loads((ROOT / "upstream.lock.json").read_text()))
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, TypeError) as error:
        print(f"ARM64 inputs not staged: {error}", file=sys.stderr)
        return 1
    print("ARM64 inputs staged. No upstream script was executed and no APK was built.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
