import unittest

from tools.configure_arm64 import RELEASE_PACKAGE, TEST_PACKAGE, configure

PROFILE = """target_os = "android"
is_desktop_android = true
target_cpu = "arm"
chrome_public_manifest_package = "io.github.jqssun.helium"
enable_reporting = false
"""


class ConfigureArm64Tests(unittest.TestCase):
    def test_changes_only_abi_and_test_package(self):
        expected = PROFILE.replace('"arm"', '"arm64"').replace(
            '"io.github.jqssun.helium"', f'"{TEST_PACKAGE}"'
        )
        self.assertEqual(configure(PROFILE), expected)

    def test_release_package_requires_explicit_selection(self):
        self.assertIn(f'"{RELEASE_PACKAGE}"', configure(PROFILE, RELEASE_PACKAGE))
        self.assertNotIn(TEST_PACKAGE, configure(PROFILE, RELEASE_PACKAGE))
        with self.assertRaises(ValueError):
            configure(PROFILE, "com.example.other")

    def test_rejects_changed_chromium_profile(self):
        with self.assertRaisesRegex(ValueError, "is_desktop_android"):
            configure(PROFILE.replace("true", "false"))

    def test_rejects_duplicate_cpu(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            configure(PROFILE + 'target_cpu = "x86"\n')

    def test_rejects_unexpected_upstream_app_identity(self):
        with self.assertRaisesRegex(ValueError, "manifest_package"):
            configure(PROFILE.replace("io.github.jqssun.helium", "example.browser"))

    def test_other_abis_are_explicit_test_targets_only(self):
        for abi, cpu in [("arm64-v8a", "arm64"), ("armeabi-v7a", "arm"), ("x86_64", "x64")]:
            args = configure(PROFILE, abi=abi)
            self.assertIn(f'target_cpu = "{cpu}"', args)
            self.assertIn(TEST_PACKAGE, args)
            if abi != "arm64-v8a":
                with self.assertRaisesRegex(ValueError, "ARM64"):
                    configure(PROFILE, RELEASE_PACKAGE, abi=abi)
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            configure(PROFILE, abi='x86_64\nenable_reporting = true')
