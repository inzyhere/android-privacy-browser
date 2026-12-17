"""Render a test-build GN profile from the pinned upstream Git object."""
import argparse
from pathlib import Path
import re
import sys

from tools.prepare_upstream import ROOT, git, load_pin
import json
import subprocess

RELEASE_PACKAGE = "com.inzyhere.privacybrowser"
TEST_PACKAGE = RELEASE_PACKAGE + ".testbuild"


def configure(source, package=TEST_PACKAGE):
    if package not in (TEST_PACKAGE, RELEASE_PACKAGE):
        raise ValueError("Unexpected package")
    lines = source.splitlines(keepends=True)
    settings = {}
    for i, line in enumerate(lines):
        match = re.match(r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=", line)
        if match:
            key = match[1]
            if key in settings:
                raise ValueError(f"Duplicate GN setting: {key}")
            settings[key] = i

    # Refuse drift instead of silently switching to a different engine profile.
    for key, expected in {
        "target_os": '"android"',
        "is_desktop_android": "true",
        "target_cpu": '"arm"',
        "chrome_public_manifest_package": '"io.github.jqssun.helium"',
    }.items():
        index = settings.get(key)
        if index is None or lines[index].split("=", 1)[1].strip() != expected:
            raise ValueError(f"Unexpected upstream GN setting: {key}")

    for key, value in {
        "target_cpu": '"arm64"',
        "chrome_public_manifest_package": f'"{package}"',
    }.items():
        lines[settings[key]] = f"{key} = {value}\n"
    return "".join(lines).rstrip("\n") + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("titanium_checkout", type=Path)
    args = parser.parse_args()
    try:
        _, sha = load_pin(json.loads((ROOT / "upstream.lock.json").read_text()), "titanium")
        if git(args.titanium_checkout, "rev-parse", "HEAD") != sha:
            raise ValueError("Checkout does not match the Titanium pin")
        profile = configure(git(args.titanium_checkout, "show", f"{sha}:args.gn"))
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, TypeError) as error:
        print(f"ARM64 profile not generated: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(profile)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
