import unittest

from tools.check_build_host import MIN_DISK, MIN_RAM, failures


class BuildHostTests(unittest.TestCase):
    def test_documented_minimum(self):
        self.assertEqual(failures("Linux", "x86_64", MIN_DISK, MIN_RAM), [])

    def test_insufficient_disk(self):
        self.assertIn("100 GB", failures("Linux", "x86_64", MIN_DISK - 1, MIN_RAM)[0])

    def test_wrong_architecture(self):
        self.assertIn("x86-64", failures("Linux", "aarch64", MIN_DISK, MIN_RAM)[0])

    def test_unknown_and_low_ram(self):
        self.assertIn("determine", failures("Linux", "x86_64", MIN_DISK, None)[0])
        self.assertIn("8 GB", failures("Linux", "x86_64", MIN_DISK, MIN_RAM - 1)[0])
