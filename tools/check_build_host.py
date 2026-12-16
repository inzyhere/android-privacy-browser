"""Fail early when an Android Chromium build host misses documented requirements."""
import argparse
from pathlib import Path
import platform
import shutil

# https://chromium.googlesource.com/chromium/src/+/main/docs/android_build_instructions.md
MIN_DISK = 100_000_000_000
MIN_RAM = 8_000_000_000


def failures(os_name, arch, free_bytes, ram_bytes):
    problems = []
    if os_name != "Linux" or arch not in {"x86_64", "AMD64"}:
        problems.append("Use x86-64 Linux as the build host.")
    if free_bytes < MIN_DISK:
        problems.append(f"Need 100 GB free in the build workspace; found {free_bytes / 1e9:.1f} GB.")
    if ram_bytes is None:
        problems.append("Could not determine host RAM.")
    elif ram_bytes < MIN_RAM:
        problems.append(f"Need at least 8 GB RAM; found {ram_bytes / 1e9:.1f} GB.")
    return problems


def physical_ram():
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError):
        pass
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("workspace must be an existing directory")
    problems = failures(
        platform.system(), platform.machine(),
        shutil.disk_usage(args.workspace).free, physical_ram(),
    )
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print("Documented host minimum met; Chromium build still unverified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
