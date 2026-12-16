"""Assemble Vanadium's built-in filter input from checksum-locked local snapshots."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

# This is the original Vanadium downloader's sorted source order.
SNAPSHOTS = ("antiadblockfilters.txt", "easylist.txt", "easyprivacy.txt")
MAX_BYTES = 32 * 1024 * 1024


def assemble(directory, lock):
    if set(lock) != set(SNAPSHOTS):
        raise ValueError("The filter lock must identify exactly the three expected snapshots")
    verified = []
    for name in SNAPSHOTS:
        expected = lock[name]
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError(f"Invalid SHA-256 in filter lock: {name}")
        with (directory / name).open("rb") as snapshot:
            data = snapshot.read(MAX_BYTES + 1)
        if not data or len(data) > MAX_BYTES:
            raise ValueError(f"Snapshot is empty or too large: {name}")
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Snapshot checksum mismatch: {name}")
        data.decode("utf-8")
        if b"\0" in data:
            raise ValueError(f"Snapshot must be UTF-8 text: {name}")
        # A source can omit its final newline; keep the next list separate.
        verified.append(data if data.endswith(b"\n") else data + b"\n")
    return b"".join(verified)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", type=Path)
    parser.add_argument("lock", type=Path, help="reviewed JSON mapping snapshot filenames to SHA-256 digests")
    parser.add_argument("output", type=Path, help="new output file; will not overwrite")
    args = parser.parse_args()
    try:
        data = assemble(args.snapshots, json.loads(args.lock.read_text()))
        with args.output.open("xb") as output:
            output.write(data)
    except (OSError, TypeError, ValueError) as error:
        print(f"Filter input not generated: {error}", file=sys.stderr)
        return 1
    print(f"Verified filter input SHA-256: {hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
