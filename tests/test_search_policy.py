import hashlib
from pathlib import Path
import unittest

from tools import browser, search_policy, vanadium_series


class SearchPolicyTests(unittest.TestCase):
    def test_no_duckduckgo_override_in_either_build(self):
        self.assertIn(124, browser.SKIP)
        self.assertIn("0124-set-default-search-engine-to-DuckDuckGo.patch", vanadium_series.EXCLUDED)

    def test_respects_chromium_fallback_path(self):
        source = """GetPrepopulatedFallbackSearch() {
        return FindPrepopulatedEngineInternal(prefs, regional_prepopulated_engines,
              google.id, /*use_first_as_fallback=*/true);
}"""
        search_policy.validate_source(source)
        with self.assertRaisesRegex(ValueError, "fallback"):
            search_policy.validate_source(source.replace("google.id", "duckduckgo.id"))

    def test_every_region_must_offer_google_even_when_listed_second(self):
        data = b'// data\n{"elements":{"IN":{"search_engines":["&bing","&google"]}}}'
        self.assertEqual(search_policy.validate_regions(data, hashlib.sha256(data).hexdigest()), 1)
        with self.assertRaisesRegex(ValueError, "checksum"):
            search_policy.validate_regions(data, "0" * 64)
        missing = data.replace(b"&google", b"&other")
        with self.assertRaisesRegex(ValueError, "IN"):
            search_policy.validate_regions(missing, hashlib.sha256(missing).hexdigest())

    def test_mismatched_gitlink_stops_before_download(self):
        with self.assertRaisesRegex(ValueError, "gitlink"):
            search_policy.check(browser.LOCK["search_data"], "0" * 40, cache=Path("."))
