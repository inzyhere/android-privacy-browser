"""Render Titanium's Vanadium patch series without editing the checkout."""
from fnmatch import fnmatchcase
import re
import subprocess

# Match the exclusions in pinned Titanium build.sh. Review with each rebase.
EXCLUDED = (
    "0124-set-default-search-engine-to-DuckDuckGo.patch",
    "*trichrome-apk-build-targets.patch", "*trichrome-browser-apk-targets.patch",
    "*detailed-language*.patch", "*supported-language*.patch",
    "*javascript-optimizer-site-setting.patch", "*javascript-optimizer-settings-UI.patch",
    "*component-updates.patch",
    *(f"*{term}*.patch" for term in (
        "pdf", "PDF", "for-content-public", "toolbar-button",
        "configs-from-config-app", "config-app-parsing", "new-tab-card", "predictive-back",
    )),
)


def select(entries):
    names = []
    for entry in entries:
        meta, name = entry.split(b"\t", 1)
        if not name.endswith(b".patch"):
            continue
        if not re.fullmatch(rb"100(?:644|755) blob [0-9a-f]{40}", meta) or not re.fullmatch(
            rb"[A-Za-z0-9][A-Za-z0-9_.-]*\.patch", name,
        ):
            raise ValueError("Unexpected entry in pinned Vanadium patch series")
        filename = name.decode("ascii")
        if not any(fnmatchcase(filename, pattern) for pattern in EXCLUDED):
            names.append(filename)
    if not names:
        raise ValueError("Pinned Vanadium patch series is empty")
    return sorted(names)


def render(vanadium, commit):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Expected a Vanadium commit SHA")
    prefix = ["git", "-C", str(vanadium)]
    entries = subprocess.check_output(
        prefix + ["ls-tree", "-z", f"{commit}:patches"],
    ).split(b"\0")
    files = {}
    for name in select(entry for entry in entries if entry):
        data = subprocess.check_output(prefix + ["show", f"{commit}:patches/{name}"])
        for before, after in ((b"VANADIUM", b"TITANIUM"), (b"Vanadium", b"Titanium"),
                              (b"vanadium", b"titanium")):
            data = data.replace(before, after)
        files[f"vanadium-series/{name}"] = data
    return files
