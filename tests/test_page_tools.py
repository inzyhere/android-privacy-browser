from pathlib import Path
import tempfile
import unittest
from tools import browser, page_tools


class PageToolTests(unittest.TestCase):
    def test_only_simple_generic_selectors_and_respect_exceptions(self):
        rules = b"""[Adblock Plus 2.0]
##.ad-banner
##.ad-banner
##.article
site.example#@#.article
##div:has(button)
###sponsored_item
##.slot{display:block}
##+js(script)
##.alpha,.beta
site.example##.local
"""
        self.assertEqual(page_tools.model(rules)[0], ["#sponsored_item", ".ad-banner"])
        self.assertNotIn("display:block", page_tools.render(rules))

    def test_model_is_reproducible_and_excludes_ordinary_words(self):
        rules = [f"##.ad-banner-{i}".encode() for i in range(30)]
        a = page_tools.model(b"\n".join(rules))
        b = page_tools.model(b"\n".join(reversed(rules)))
        self.assertEqual(a, b)
        self.assertGreater(a[1]["ad"], 5)
        self.assertLessEqual(a[1]["player"], 0)

    def test_build_refuses_missing_gn_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory)
            (src / "chrome/android").mkdir(parents=True)
            (src / "chrome/android/chrome_java_sources.gni").write_text("")
            with self.assertRaisesRegex(ValueError, "GN source list"):
                browser.install_features(src, b"")


if __name__ == "__main__":
    unittest.main()
