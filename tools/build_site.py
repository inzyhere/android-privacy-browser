"""Generate a static documentation site using only public, selected Markdown files."""
import argparse
from html import escape
from pathlib import Path
import posixpath
import re
import subprocess

from tools.prepare_upstream import ROOT

PAGES = {
    "docs/index.md": "index.html", "PRIVACY.md": "privacy.html",
    "SECURITY.md": "security.html", "docs/features.md": "features.html",
    "docs/releases.md": "releases.html", "docs/arm64-test-build.md": "build.html",
    "docs/releases/v0.1.0.md": "v0.1.0.html", "docs/inzy-blueprint.md": "architecture.html",
    "docs/license-draft.md": "terms.html", "THIRD_PARTY_NOTICES.md": "notices.html",
}
TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>{title}</title>
<style>
:root{{color-scheme:light dark; font: 1.06rem/1.6 system-ui; --accent:#1559a3}}
@media(prefers-color-scheme:dark){{:root{{--accent:#96c9ff}}}}
body{{margin:0 auto;max-width:48rem;padding:1.5rem;overflow-wrap:anywhere}}
nav{{display:flex;gap:1rem;flex-wrap:wrap;border-bottom:1px solid;padding-bottom:1rem}}
a{{color:var(--accent);text-underline-offset:.2em}}h1,h2{{line-height:1.18}}
pre{{overflow:auto;padding:1rem;background:#8080801c}}li{{margin-block:.5rem}}
td,th{{text-align:left;padding:.5rem;border-bottom:1px solid #8886;vertical-align:top}}
</style></head><body><nav><a href="index.html">Inzy</a><a href="features.html">Features</a>
<a href="privacy.html">Privacy</a><a href="security.html">Security</a>
<a href="releases.html">Releases</a></nav><main>{body}</main></body></html>"""


def link(source, target):
    if target.startswith(("https://", "#")):
        return target
    path, sep, anchor = target.partition("#")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
    if path in PAGES:
        return PAGES[path] + sep + anchor
    if not path.startswith(("licenses/", "tools/", "filters/")) and path not in {
        "licenses", "LICENSE", "upstream.lock.json"
    }:
        raise ValueError(f"Unexpected public link in {source}: {target}")
    if not (ROOT / path).exists():
        raise ValueError(f"Broken source link: {path}")
    kind = "tree" if (ROOT / path).is_dir() else "blob"
    return f"https://github.com/inzyhere/inzy-browser/{kind}/main/{path}"


def build(destination):
    destination.mkdir()
    for source, output in PAGES.items():
        text = (ROOT / source).read_text()
        title = escape(text.splitlines()[0].lstrip("# "))
        rendered = subprocess.check_output(
            ["pandoc", "--from=gfm-raw_html", "--to=html5", "--wrap=none"], input=text, text=True)
        content = re.sub(r'href="([^"]+)"', lambda m: 'href="' + link(source, m[1]) + '"', rendered)
        (destination / output).write_text(TEMPLATE.format(title=title, body=content))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
