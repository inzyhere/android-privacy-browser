"""Set Indster's Android launcher/widget labels without changing package identity."""
from pathlib import Path
import re

CHANNEL_LABELS = Path("chrome/android/java/res_titanium_base/values/channel_constants.xml")
LABELS = {
    "app_name": "",
    "bookmark_widget_title": " bookmarks",
    "search_widget_title": " search",
    "quick_action_search_widget_title": " quick action search",
}


def apply(src: Path) -> None:
    settings = src / CHANNEL_LABELS
    contents = settings.read_bytes()
    # Only rewrite the four exact resource values from the pinned upstream.
    # Do not touch notices, paths, package IDs, or build flag identifiers.
    for key, suffix in LABELS.items():
        pattern = rb'(<string name="' + key.encode() + rb'" translatable="false">)Titanium' + re.escape(
            suffix.encode()) + rb'(</string>)'
        contents, count = re.subn(pattern, lambda match: match[1] + b"Indster" +
                                  suffix.encode() + match[2], contents)
        if count != 1:
            raise ValueError(f"Unexpected Titanium label for {key}: expected exactly one")
    settings.write_bytes(contents)
