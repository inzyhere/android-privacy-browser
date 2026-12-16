"""Check out exact browser patch sources without running upstream build scripts."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ORIGINS = {
    "depot_tools": "https://chromium.googlesource.com/chromium/tools/depot_tools.git",
    "chromium": "https://chromium.googlesource.com/chromium/src.git",
    "titanium": "https://github.com/jqssun/android-titanium-browser.git",
    "vanadium": "https://github.com/GrapheneOS/Vanadium.git",
}


def load_pin(lock, name):
    pin = lock[name]
    if pin["url"] != ORIGINS[name] or not re.fullmatch(r"[0-9a-f]{40}", pin["commit"]):
        raise ValueError(f"Invalid {name} upstream pin")
    return pin["url"], pin["commit"]


def git(path, *args):
    return subprocess.check_output(
        ["git", "-C", str(path), *args], text=True,
    ).strip()


def checkout(path, url, commit):
    path.mkdir(exist_ok=False)
    git(path, "init", "--quiet")
    git(path, "fetch", "--quiet", "--depth=1", "--no-tags", url, commit)
    git(path, "checkout", "--quiet", "--detach", "FETCH_HEAD")
    if git(path, "rev-parse", "HEAD") != commit:
        raise ValueError(f"Revision mismatch: {path}")


def verify_gitlink(parent, expected):
    entry = git(parent, "ls-tree", "HEAD", "--", "vanadium")
    if entry != f"160000 commit {expected}\tvanadium":
        raise ValueError("Vanadium pin does not match Titanium's tracked submodule")


def checkout_patch_sources(destination, lock):
    titanium = load_pin(lock, "titanium")
    vanadium = load_pin(lock, "vanadium")
    checkout(destination, *titanium)
    verify_gitlink(destination, vanadium[1])
    # Git can create an empty placeholder for the submodule.
    child = destination / "vanadium"
    if child.is_dir():
        child.rmdir()
    checkout(child, *vanadium)
    return titanium, vanadium


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new checkout directory; must not exist")
    parser.add_argument("--depot-tools-only", action="store_true",
                        help="fetch the pinned depot_tools checkout instead of the patch sources")
    args = parser.parse_args()
    try:
        lock = json.loads((ROOT / "upstream.lock.json").read_text())
        if args.depot_tools_only:
            depot_tools = load_pin(lock, "depot_tools")
            checkout(args.destination, *depot_tools)
            print(f"depot_tools {depot_tools[1]} verified; no tools were run.")
            return 0
        titanium, vanadium = checkout_patch_sources(args.destination, lock)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print(f"Checkout failed: {error}", file=sys.stderr)
        return 1
    print(f"Titanium {titanium[1]} and Vanadium {vanadium[1]} verified.")
    print("Sources only; no Chromium compile or APK build was performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
