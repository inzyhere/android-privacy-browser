"""Sync dependencies and build the ARM64 test APK from a prepared Chromium workspace."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from tools import (
    apply_android_history_tiles,
    apply_android_ntp_logo_policy,
    apply_browser_labels,
    apply_top_omnibox,
)
from tools.apply_vanadium_series import verify_checkout
from tools.configure_arm64 import configure
from tools.prepare_extension_policy import reviewed_script
from tools.prepare_upstream import ROOT, git, load_pin
from tools.stage_arm64_inputs import git_bytes, reviewed_gclient

OUTPUT = "out/PrivacyArm64"
FILTER = "filter_lists_easylist.txt"
# The upstream entry point defines this helper before sourcing patch.sh.
VERSION_HELPER = b"version_lt() {\n  [ \"$1\" != \"$2\" ] && [ \"$(printf '%s\\n%s\\n' \"$1\" \"$2\" | sort -V | head -n1)\" = \"$1\" ]\n}\n"


def build(workspace, lock):
    workspace = workspace.resolve()
    root = workspace / "chromium"
    src = root / "src"
    inputs = workspace / "inputs"
    titanium = workspace / "titanium"
    depot = workspace / "depot_tools"
    _, base = load_pin(lock, "chromium")
    _, titanium_pin = load_pin(lock, "titanium")
    _, depot_pin = load_pin(lock, "depot_tools")
    _, vanadium_pin = load_pin(lock, "vanadium")
    provenance = json.loads((root / "bootstrap.json").read_text())
    if provenance["chromium_base"] != base:
        raise ValueError("Chromium bootstrap base does not match the lock")
    patched = provenance["patched_head"]
    verify_checkout(src, patched)
    git(src, "merge-base", "--is-ancestor", base, "HEAD")
    if git(src, "status", "--porcelain=v1", "--untracked-files=all"):
        raise ValueError("Use a fresh bootstrapped Chromium checkout")
    verify_checkout(titanium, titanium_pin)
    verify_checkout(titanium / "vanadium", vanadium_pin)
    verify_checkout(depot, depot_pin)
    if (workspace / "vanadium").resolve() != (titanium / "vanadium").resolve():
        raise ValueError("Vanadium hook path does not point to the pinned checkout")
    for path in (titanium, titanium / "vanadium", depot):
        if git(path, "status", "--porcelain=v1", "--untracked-files=all"):
            raise ValueError(f"Pinned tool or patch checkout is dirty: {path}")

    reviewed = {
        ".gclient": reviewed_gclient(git_bytes(titanium, f"{titanium_pin}:.gclient")),
        "reviewed-patch.sh": reviewed_script(git_bytes(titanium, f"{titanium_pin}:patch.sh")),
        "args.gn": configure(git_bytes(titanium, f"{titanium_pin}:args.gn").decode()).encode(),
    }
    for name, data in reviewed.items():
        if (inputs / name).read_bytes() != data:
            raise ValueError(f"Staged build input does not match pinned upstream: {name}")
    if (root / ".gclient").read_bytes() != reviewed[".gclient"]:
        raise ValueError("Chromium dependency config changed")
    manifest = json.loads((inputs / "build-inputs.json").read_text())
    filters = (inputs / FILTER).read_bytes()
    if hashlib.sha256(filters).hexdigest() != manifest["sha256"][FILTER]:
        raise ValueError("Staged native filter checksum mismatch")

    out = src / OUTPUT
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, DEPOT_TOOLS_UPDATE="0", SCRIPT_DIR=str(titanium),
               VERSION=lock["chromium"]["version"])
    env.setdefault("GIT_COMMITTER_NAME", "Indster Build")
    env.setdefault("GIT_COMMITTER_EMAIL", "build@localhost")
    env.pop("GCLIENT_FILE", None)
    env["PATH"] = str(depot) + os.pathsep + os.environ.get("PATH", os.defpath)
    subprocess.run([str(depot / "ensure_bootstrap")], cwd=root, env=env, check=True)
    verify_checkout(depot, depot_pin)
    subprocess.run([str(depot / "gclient"), "sync", "--no-history", "--nohooks"],
                   cwd=root, env=env, check=True)
    verify_checkout(src, patched)
    verified_filter = src / "titanium" / "android_config" / "filter_lists" / FILTER
    with verified_filter.open("xb") as output:
        output.write(filters)
    subprocess.run([str(depot / "gclient"), "runhooks"], cwd=root, env=env, check=True)
    subprocess.run(["bash", "-e", "-s"], input=VERSION_HELPER + reviewed["reviewed-patch.sh"],
                   cwd=src, env=env, check=True)
    apply_browser_labels.apply(src)
    apply_android_history_tiles.apply(src)
    apply_top_omnibox.apply(src)
    apply_android_ntp_logo_policy.apply(src)
    (out / "args.gn").write_bytes(reviewed["args.gn"])
    subprocess.run([str(depot / "gn"), "gen", OUTPUT], cwd=src, env=env, check=True)
    subprocess.run([str(depot / "autoninja"), "-C", OUTPUT, "chrome_public_apk"],
                   cwd=src, env=env, check=True)
    apks = sorted((out / "apks").glob("Chrome*.apk"))
    if len(apks) != 1 or not apks[0].is_file() or not apks[0].stat().st_size:
        raise ValueError("Build did not produce exactly one nonempty Chrome APK")
    return apks[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    try:
        lock = json.loads((ROOT / "upstream.lock.json").read_text())
        apk = build(args.workspace, lock)
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as error:
        print(f"ARM64 APK build did not complete: {error}", file=sys.stderr)
        return 1
    print(f"Build output: {apk}")
    print("No release signing, device validation or publishing was performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
