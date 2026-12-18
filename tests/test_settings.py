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

    def test_one_tap_clear_is_opt_in_and_respects_profile_and_policy(self):
        root = Path(__file__).resolve().parents[1]
        settings = (root / "android/inzy/InzySettings.java").read_text()
        self.assertIn('getBoolean("quick_clear", false)', settings)
        self.assertNotIn("quick_clear", settings.split("OPTIONS = ", 1)[1].split(";", 1)[0])
        patch = (root / "patches/11-quick-clear.patch").read_text()
        self.assertIn("!currentTab.isOffTheRecord()", patch)
        self.assertIn("InzySettings.quickClearEnabled(this)", patch)
        method = patch.split("public void clearLast15Minutes()", 1)[1]
        front = method.split("mDelegate.performQuickDelete(", 1)[0]
        for guard in ["mProfile.isOffTheRecord()", "mDelegate.isInMultiWindowMode()",
                      "Pref.ALLOW_DELETING_BROWSER_HISTORY", "showDialog();"]:
            self.assertIn(guard, front)
        self.assertEqual(method.count("TimePeriod.LAST_15_MINUTES"), 2)
        self.assertNotIn("TimePeriod.ALL_TIME", method)

    def test_default_browser_uses_system_choice_and_refreshes(self):
        root = Path(__file__).resolve().parents[1]
        code = (root / "android/inzy/InzySettings.java").read_text()
        patch = (root / "patches/12-default-browser.patch").read_text()
        self.assertIn("activity.startActivityForResult(", code)
        self.assertIn("roles.createRequestRoleIntent(RoleManager.ROLE_BROWSER)", code)
        self.assertIn("!roles.isRoleHeld(RoleManager.ROLE_BROWSER)", code)
        self.assertIn("Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS", code)
        self.assertIn("public void onResume()", patch)
        self.assertIn("InzySettings.requestDefaultBrowser(activity)", patch)

    def test_timed_prompt_needs_a_real_alternate_handler_and_a_regular_tab(self):
        root = Path(__file__).resolve().parents[1]
        patch = (root / "patches/15-default-prompt.patch").read_text()
        prompt = (root / "android/inzy/DefaultBrowserPrompt.java").read_text()
        self.assertIn("!tab.isOffTheRecord() && !tab.isHidden() && !isInOverviewMode()", patch)
        self.assertIn("!dialogs.isShowing()", patch)
        self.assertIn("!getFullscreenManager().getPersistentFullscreenMode()", patch)
        self.assertIn("!hasFocus && mDefaultPrompt != null", patch)
        self.assertIn("if (InzySettings.isDefaultBrowser(activity)) return false;", prompt)
        self.assertIn('!"android".equals(name)', prompt)
        self.assertIn("info.match <= 0", prompt)
        self.assertIn("!eligible() || !anotherBrowser()", prompt)
        self.assertGreater(prompt.index("InzySettings.requestDefaultBrowser(activity)"),
                           prompt.index('.setPositiveButton("Set as default"'))
