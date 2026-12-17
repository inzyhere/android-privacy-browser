"""Restrict Chromium's Android most-visited bridge to eight visited sites."""
from pathlib import Path

BRIDGE = Path("chrome/browser/android/ntp/most_visited_sites_bridge.cc")
ANCHOR = "    for (const auto& tile : tiles) {\n      suggestions.push_back(Java_MostVisitedSitesBridge_makeSiteSuggestion(\n"
REPLACEMENT = "    for (const auto& tile : tiles) {\n      if (suggestions.size() >= 8u) {\n        break;\n      }\n      // Keep native suggestions backed by a real HTTP(S) visit. Top Sites\n      // also uses TOP_SITES for prepopulated entries, which have no visits.\n      if (tile.source != TileSource::TOP_SITES || tile.visit_count <= 0 ||\n          !tile.url.SchemeIsHTTPOrHTTPS()) {\n        continue;\n      }\n      suggestions.push_back(Java_MostVisitedSitesBridge_makeSiteSuggestion(\n"

TOP_SITES = Path("components/history/core/browser/top_sites_impl.cc")
TOP_SITES_ANCHOR = "  if (!base::FeatureList::IsEnabled(kOrganicRepeatableQueries)) {"
TOP_SITES_REPLACEMENT = """  // Keep this Android grid for visited sites, not repeated search terms.
  if (BUILDFLAG(IS_ANDROID) ||
      !base::FeatureList::IsEnabled(kOrganicRepeatableQueries)) {"""

NTP_UTILS = Path(
    "chrome/android/java/src/org/chromium/chrome/browser/ntp/NewTabPageUtils.java"
)
NTP_UTILS_ANCHOR = "        return ChromeFeatures.NtpAuroraV2LayoutType.getValue();"
NTP_UTILS_REPLACEMENT = """        // The Android grid has no AI Mode tile or beside-grid shortcut.
        return LayoutType.DEFAULT;"""


def apply(src: Path, *, include_layout=True) -> None:
    pending = []
    edits = [
        (BRIDGE, ANCHOR, REPLACEMENT),
        (TOP_SITES, TOP_SITES_ANCHOR, TOP_SITES_REPLACEMENT),
    ]
    # The full browser already removes the AI composeplate in 04-browser.patch.
    if include_layout:
        edits.append((NTP_UTILS, NTP_UTILS_ANCHOR, NTP_UTILS_REPLACEMENT))
    for relative_path, before, after in edits:
        path = src / relative_path
        source = path.read_text(encoding="utf-8")
        if source.count(before) != 1:
            raise ValueError(f"Unexpected {relative_path}; review the upstream rebase")
        pending.append((path, source.replace(before, after)))
    for path, source in pending:
        path.write_text(source, encoding="utf-8")
