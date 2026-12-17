"""Check pinned upstream notices and prevent common credential or action-pin mistakes."""
from pathlib import Path
import re
import subprocess

from tools.prepare_upstream import ROOT

NOTICES = {
    "Chromium.txt": "chromium/LICENSE",
    "Titanium.txt": "titanium/LICENSE",
    "Vanadium.txt": "vanadium/LICENSE",
    "GPL-2.0.txt": "vanadium/LICENSE.GPL-2.0",
    **{f"LICENSE.{n}-note": f"vanadium/LICENSE.{n}-note" for n in ("Apache-2.0", "FTL", "WebView")},
}
SECRET = re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{36,}|"
                    rb"github_pat_[A-Za-z0-9_]{70,}|AKIA[A-Z0-9]{16}")


def verify_notices(chromium, titanium):
    dirs = {"chromium": chromium, "titanium": titanium, "vanadium": titanium / "vanadium"}
    for name, path in NOTICES.items():
        folder, file = path.split("/")
        if (ROOT / "licenses" / name).read_bytes() != (dirs[folder] / file).read_bytes():
            raise ValueError(f"Review updated notice: {name}")
    print(f"Verified {len(NOTICES)} license files against pinned sources")


def check_file(name, data):
    path = Path(name)
    if (path.suffix.lower() in {".apk", ".aab", ".key", ".jks", ".keystore", ".p12", ".pem"}
            or path.name.startswith(".env") or SECRET.search(data)):
        raise ValueError(f"Check for signing or credential material in {name}")
    if name.startswith(".github/workflows/"):
        for ref in re.findall(r"(?m)^\s*(?:-\s*)?uses:\s*(\S+)", data.decode()):
            if not re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref):
                raise ValueError(f"Unpinned action in {name}")


def main():
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    for name in filter(None, paths):
        file = ROOT / name
        if not file.is_file() or file.is_symlink():
            raise ValueError(f"Unexpected file: {name}")
        check_file(name, file.read_bytes())
    print("Tracked file and workflow checks passed")


if __name__ == "__main__":
    main()
