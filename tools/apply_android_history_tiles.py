"""Restrict Chromium's Android most-visited bridge to eight visited sites."""
from pathlib import Path

BRIDGE = Path("chrome/browser/android/ntp/most_visited_sites_bridge.cc")
ANCHOR = "    for (const auto& tile : tiles) {\n      suggestions.push_back(Java_MostVisitedSitesBridge_makeSiteSuggestion(\n"
REPLACEMENT = "    for (const auto& tile : tiles) {\n      if (suggestions.size() >= 8u) {\n        break;\n      }\n      // Keep native suggestions backed by a real HTTP(S) visit. Top Sites\n      // also uses TOP_SITES for prepopulated entries, which have no visits.\n      if (tile.source != TileSource::TOP_SITES || tile.visit_count <= 0 ||\n          !tile.url.SchemeIsHTTPOrHTTPS()) {\n        continue;\n      }\n      suggestions.push_back(Java_MostVisitedSitesBridge_makeSiteSuggestion(\n"


def apply(src: Path) -> None:
    bridge = src / BRIDGE
    source = bridge.read_text(encoding="utf-8")
    if source.count(ANCHOR) != 1:
        raise ValueError("Unexpected Android most-visited bridge; review the upstream rebase")
    bridge.write_text(source.replace(ANCHOR, REPLACEMENT), encoding="utf-8")
