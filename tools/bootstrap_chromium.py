"""Fetch and patch the exact Chromium source before any dependency sync or build."""
import argparse
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from tools.apply_vanadium_series import apply, verify_checkout
from tools.check_build_host import failures, physical_ram
from tools.prepare_upstream import ROOT, checkout, git, load_pin, verify_gitlink
from tools.stage_arm64_inputs import git_bytes, reviewed_gclient
from tools.vanadium_series import render


def bootstrap(workspace, lock):
    workspace = workspace.resolve()
    problems = failures(platform.system(), platform.machine(),
                        shutil.disk_usage(workspace).free, physical_ram())
    if problems:
        raise ValueError(" ".join(problems))
    chromium_url, chromium = load_pin(lock, "chromium")
    _, titanium = load_pin(lock, "titanium")
    _, vanadium = load_pin(lock, "vanadium")
    _, depot = load_pin(lock, "depot_tools")
    patch_root = workspace / "titanium"
    vanadium_checkout = patch_root / "vanadium"
    verify_checkout(patch_root, titanium)
    verify_checkout(vanadium_checkout, vanadium)
    verify_gitlink(patch_root, vanadium)
    verify_checkout(workspace / "depot_tools", depot)
    inputs = workspace / "inputs"
    config = reviewed_gclient(git_bytes(patch_root, f"{titanium}:.gclient"))
    if (inputs / ".gclient").read_bytes() != config:
        raise ValueError("Staged gclient configuration does not match pinned upstream")
    filter_name = "filter_lists_easylist.txt"
    if not (inputs / filter_name).is_file():
        raise ValueError("Prepare the staged native filter input before bootstrapping")
    link = workspace / "vanadium"
    if link.exists() or link.is_symlink():
        raise ValueError("Use a fresh workspace without a Vanadium hook link")
    series = render(vanadium_checkout, vanadium)
    build_root = workspace / "chromium"
    build_root.mkdir(exist_ok=False)
    src = build_root / "src"
    checkout(src, chromium_url, chromium)
    git(src, "remote", "add", "origin", chromium_url)
    apply(src, inputs, chromium, series)
    link.symlink_to("titanium/vanadium", target_is_directory=True)
    (build_root / ".gclient").write_bytes(config)
    patched = git(src, "rev-parse", "HEAD")
    (build_root / "bootstrap.json").write_text(json.dumps({
        "chromium_base": chromium, "patched_head": patched,
    }, indent=2) + "\n")
    return patched


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    try:
        lock = json.loads((ROOT / "upstream.lock.json").read_text())
        revision = bootstrap(args.workspace, lock)
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as error:
        print(f"Chromium source not ready: {error}", file=sys.stderr)
        return 1
    print(f"Patched Chromium source at {revision}. No dependency sync or APK build performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
