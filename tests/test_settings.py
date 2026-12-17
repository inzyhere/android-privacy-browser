from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.browser import validate_preferences


class SettingsTests(unittest.TestCase):
    def verify(self, rows, expected):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "preferences.xml"
            path.write_text('<PreferenceScreen xmlns:android="http://schemas.android.com/apk/res/android">'
                            + rows + '</PreferenceScreen>')
            validate_preferences(path, expected)

    def test_duplicate_rows_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate setting"):
            self.verify('<Preference android:key="privacy"/>' * 2, {"privacy"})

    def test_missing_password_manager_rejected(self):
        with self.assertRaisesRegex(ValueError, "inzy_google_passwords"):
            self.verify('<Preference android:key="autofill_and_passwords_gpm"/>',
                        {"autofill_and_passwords_gpm", "inzy_google_passwords"})

    def test_inspection_off_by_default_and_single_source_of_truth(self):
        for persistent, enabled in [("true", "false"), ("false", "true"), ("false", "false")]:
            with self.subTest(persistent=persistent, enabled=enabled):
                switch = ('<ui.ChromeSwitchPreference android:key="inzy_inspect" '
                          f'android:persistent="{persistent}" android:defaultValue="{enabled}"/>')
                if persistent == "true" or enabled == "true":
                    with self.assertRaisesRegex(ValueError, "opt-in"):
                        self.verify(switch, {"inzy_inspect"})
                else:
                    self.verify(switch, {"inzy_inspect"})
