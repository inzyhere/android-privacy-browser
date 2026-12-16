"""Fetch pinned sources and assemble the complete ARM64 input bundle, without building."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from tools.assemble_filter_input import assemble
from tools.prepare_upstream import ROOT, checkout, checkout_patch_sources, load_pin
from tools.stage_arm64_inputs import stage


def prepare(destination, snapshots, filters, lock):
    # Check filter integrity before creating a workspace or making any Git request.
    data = assemble(snapshots, filters)
    depot = load_pin(lock, "depot_tools")
    destination.mkdir(exist_ok=False)
    titanium = destination / "titanium"
    checkout_patch_sources(titanium, lock)
    checkout(destination / "depot_tools", *depot)
    stage(titanium, destination / "inputs", lock, filter_data=data, include_series=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new workspace directory; must not exist")
    parser.add_argument("snapshots", type=Path)
    parser.add_argument("filter_lock", type=Path)
    args = parser.parse_args()
    try:
        lock = json.loads((ROOT / "upstream.lock.json").read_text())
        filters = json.loads(args.filter_lock.read_text())
        prepare(args.destination, args.snapshots, filters, lock)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print(f"ARM64 workspace incomplete: {error}", file=sys.stderr)
        return 1
    print("Pinned patch sources and toolchain checkout ready. See inputs/build-inputs.json.")
    print("Chromium and its build dependencies were not fetched; no APK was built.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
