"""Leave the native Android New Tab Page's provider-logo stub uninflated."""
from pathlib import Path

NTP = Path("chrome/android/java/src/org/chromium/chrome/browser/ntp")
PAGE = NTP / "NewTabPage.java"
COORDINATOR = NTP / "NewTabPageCoordinator.java"
PROVIDER_REPORTED = (
    "        mSearchProviderHasLogo = mTemplateUrlService.doesDefaultSearchEngineHaveLogo();\n"
)
PROVIDER_HIDDEN = (
    "        // The default engine still handles search; its logo is not shown on this page.\n"
    "        mSearchProviderHasLogo = false;\n"
)
LOGO_INIT = "        initializeLogoCoordinator();\n"
LOGO_SKIPPED = "        // Leave the New Tab Page logo and Doodle view uninflated.\n"
ANCHORS = ((PAGE, PROVIDER_REPORTED), (COORDINATOR, LOGO_INIT))


def apply(src: Path) -> None:
    pending = []
    for (relative_path, before), after in zip(ANCHORS, (PROVIDER_HIDDEN, LOGO_SKIPPED)):
        path = src / relative_path
        source = path.read_text(encoding="utf-8")
        if source.count(before) != 1:
            raise ValueError(f"Unexpected {relative_path}; review the upstream rebase")
        pending.append((path, source.replace(before, after)))
    for path, source in pending:
        path.write_text(source, encoding="utf-8")
