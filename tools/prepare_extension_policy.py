"""Prepare, but do not run, the reviewed upstream Android patch script."""
import argparse
import hashlib
from pathlib import Path
import sys

# Only this exact upstream blob has been reviewed for these line numbers.
REVIEWED_BLOB = "7f86bd6f78a32047b0be29d333687ba3754f0d89"
# Remove companion assets and auto-install, their safety exception, legacy and
# off-store policy relaxations, and incognito and install-dialog overrides.
OMIT = frozenset({11, 12, 13, 15, 16, 17, 96, 97, 100, 134, 151})


def git_blob_id(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def reviewed_script(data):
    if git_blob_id(data) != REVIEWED_BLOB:
        raise ValueError("Unreviewed patch.sh; review the new upstream before changing the pin")
    lines = data.splitlines(keepends=True)
    return b"".join(line for number, line in enumerate(lines, 1) if number not in OMIT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream_patch", type=Path)
    args = parser.parse_args()
    try:
        result = reviewed_script(args.upstream_patch.read_bytes())
    except (OSError, ValueError) as error:
        print(f"Patch script not generated: {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
