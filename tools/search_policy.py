"""Check Chromium's Google fallback and its pinned public regional search data."""
import base64
import hashlib
import json
import re
from pathlib import Path
from urllib.request import urlopen

FILE = "components/search_engines/template_url_prepopulate_data.cc"
DATA = "third_party/search_engines_data/resources"
REGIONS = "definitions/regional_settings.json"


def validate_source(source):
    body = source.split("GetPrepopulatedFallbackSearch(", 1)[-1].split("\n}", 1)[0]
    if "GetPrepopulatedFallbackSearch(" not in source or not re.search(
        r"return FindPrepopulatedEngineInternal\(prefs, regional_prepopulated_engines,\s*"
        r"google\.id,\s*/\*use_first_as_fallback=\*/true\);", body
    ):
        raise ValueError("Unexpected search fallback. Review the Google default before building")


def validate_regions(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Regional search data checksum mismatch")
    regions = json.loads(re.sub(r"(?m)^\s*//.*", "", data.decode()))["elements"]
    missing = [key for key, region in regions.items() if "&google" not in region["search_engines"]]
    if not regions or missing:
        raise ValueError(f"Google missing from Chromium regional engines: {missing}")
    return len(regions)


def check(pin, actual_commit, *, cache=None, checkout=None):
    if actual_commit != pin["commit"] or not re.fullmatch(r"[0-9a-f]{40}", actual_commit):
        raise ValueError("Search data differs from Chromium gitlink")
    digest = pin["sha256"]
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid search data pin")
    if checkout is not None:
        count = validate_regions((Path(checkout) / REGIONS).read_bytes(), digest)
    else:
        path = cache / digest
        if not path.exists():
            url = ("https://chromium.googlesource.com/external/search_engines_data/+/"
                   f"{actual_commit}/{REGIONS}?format=TEXT")
            with urlopen(url, timeout=60) as response:
                data = base64.b64decode(response.read(2 * 1024 * 1024))
            validate_regions(data, digest)
            path.write_bytes(data)
        count = validate_regions(path.read_bytes(), digest)
    print(f"Google fallback available in all {count} Chromium regional lists")
