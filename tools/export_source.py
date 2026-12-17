"""Package reviewed Git blobs without history, commit IDs, working files or Git metadata."""
import argparse
from pathlib import Path, PurePosixPath
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from tools.audit import check_file
from tools.prepare_upstream import ROOT

MANIFEST = "tools/public-files.txt"
REQUIRED = {MANIFEST, "LICENSE", "CONTRIBUTING.md", "SECURITY.md", "PRIVACY.md",
            "THIRD_PARTY_NOTICES.md", "README.md", "upstream.lock.json"}


def reviewed_names(manifest):
    names = manifest.decode("utf-8").splitlines()
    if names != sorted(set(names)) or not REQUIRED.issubset(names):
        raise ValueError("Check sorted source manifest and required notices")
    for name in names:
        path = PurePosixPath(name)
        if (not name or path.is_absolute() or str(path) != name or "\\" in name
                or set(path.parts) & {"..", ".git", "artifacts", "__pycache__"}):
            raise ValueError(f"Invalid source path: {name}")
    return names


def export(output, root=ROOT):
    if output.resolve().is_relative_to(root.resolve()):
        raise ValueError("Export outside the source repository")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root)

    tree = {}
    for record in git("ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if record:
            info, name = record.decode().split("\t", 1)
            mode, kind, oid = info.split()
            tree[name] = (mode, kind, oid)

    def blob(name):
        if name not in tree or tree[name][0] not in ("100644", "100755") or tree[name][1] != "blob":
            raise ValueError(f"Missing or unsafe export file: {name}")
        data = git("cat-file", "blob", tree[name][2])
        check_file(name, data)
        return data

    names = reviewed_names(blob(MANIFEST))
    with output.open("xb") as stream:
        try:
            with ZipFile(stream, "w") as archive:
                for name in names:
                    entry = ZipInfo("inzy-browser/" + name)
                    entry.create_system = 3
                    entry.external_attr = int(tree[name][0], 8) << 16
                    archive.writestr(entry, blob(name), compress_type=ZIP_DEFLATED)
        except BaseException:
            output.unlink()
            raise
    print(f"Exported {len(names)} approved paths for review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    export(parser.parse_args().output)
