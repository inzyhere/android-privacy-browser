import unittest

from tools.host_rules import compile_hosts


class HostsTests(unittest.TestCase):
    def test_third_party_rules_only_and_deduplicated(self):
        data = "# sources\n127.0.0.1 AdS.Example.org # ads\n:: ads.example.org\n0.0.0.0 ads.example.org"
        self.assertEqual(compile_hosts(data), b"||ads.example.org^$third-party\n")

    def test_fail_closed_for_invalid_hosts(self):
        for value in ("# empty", "1.2.3.4 foo.org", "0.0.0.0 localhost", "0.0.0.0 foo.local",
                      "0.0.0.0 127.0.0.1", "0.0.0.0 *", "0.0.0.0 foo.org^$all",
                      "0.0.0.0 foo.org foo.bar", "0.0.0.0 com"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compile_hosts(value)
