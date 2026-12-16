"""Use the native top Android omnibox without exposing inactive placement controls."""
from pathlib import Path

CONTROLLER = Path(
    "chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/ToolbarPositionController.java"
)
CONTROLLER_BEFORE = """    public static boolean isToolbarPositionCustomizationEnabled(
            Context context, boolean isCustomTab) {
        return !isCustomTab
                && !DeviceInfo.isAutomotive()
                && !DeviceFormFactor.isNonMultiDisplayContextOnTablet(context);
    }"""
CONTROLLER_AFTER = """    public static boolean isToolbarPositionCustomizationEnabled(
            Context context, boolean isCustomTab) {
        // Keep the browser's native toolbar at the top, even on upgraded profiles.
        return false;
    }"""

MAIN_SETTINGS = Path(
    "chrome/android/java/src/org/chromium/chrome/browser/settings/MainSettings.java"
)
MAIN_SETTINGS_BEFORE = """    private static boolean shouldShowAddressBarPref(Context context) {
        // Similar to ToolbarPositionController#isToolbarPositionCustomizationEnabled(), except
        // - no CCT checks (settings are not accessible from CCTs),
        // - showing on Foldables in unfolded (open) state.
        return !BottomBarConfigUtils.shouldMoveToolbarSettingsToAppearance(context)
                && !DeviceInfo.isAutomotive()
                && (DeviceInfo.isFoldable()
                        || !DeviceFormFactor.isNonMultiDisplayContextOnTablet(context));
    }"""
MAIN_SETTINGS_AFTER = """    private static boolean shouldShowAddressBarPref(Context context) {
        // Similar to ToolbarPositionController#isToolbarPositionCustomizationEnabled(), except
        // - no CCT checks (settings are not accessible from CCTs),
        // - showing on Foldables in unfolded (open) state.
        return ToolbarPositionController.isToolbarPositionCustomizationEnabled(
                        context, /* isCustomTab= */ false)
                && !BottomBarConfigUtils.shouldMoveToolbarSettingsToAppearance(context)
                && !DeviceInfo.isAutomotive()
                && (DeviceInfo.isFoldable()
                        || !DeviceFormFactor.isNonMultiDisplayContextOnTablet(context));
    }"""

APPEARANCE_SETTINGS = Path(
    "chrome/android/java/src/org/chromium/chrome/browser/appearance/settings/AppearanceSettingsFragment.java"
)
APPEARANCE_SETTINGS_BEFORE = """    static boolean shouldShowAddressBarPref(Context context) {
        return BottomBarConfigUtils.shouldMoveToolbarSettingsToAppearance(context);
    }"""
APPEARANCE_SETTINGS_AFTER = """    static boolean shouldShowAddressBarPref(Context context) {
        return ToolbarPositionController.isToolbarPositionCustomizationEnabled(
                        context, /* isCustomTab= */ false)
                && BottomBarConfigUtils.shouldMoveToolbarSettingsToAppearance(context);
    }"""
CONTROLLER_IMPORT = "import org.chromium.chrome.browser.toolbar.ToolbarPositionController;\n"
PREFERENCE_IMPORT = "import org.chromium.chrome.browser.toolbar.settings.AddressBarPreference;\n"
ELIGIBILITY_IMPORTS = (
    "import org.chromium.base.DeviceInfo;\n",
    "import org.chromium.ui.base.DeviceFormFactor;\n",
)


def replace_once(path: Path, source: str, before: str, after: str) -> str:
    if source.count(before) != 1:
        raise ValueError(f"Unexpected {path}; review the upstream rebase")
    return source.replace(before, after)


def apply(src: Path) -> None:
    pending = []
    for path, before, after in (
        (CONTROLLER, CONTROLLER_BEFORE, CONTROLLER_AFTER),
        (MAIN_SETTINGS, MAIN_SETTINGS_BEFORE, MAIN_SETTINGS_AFTER),
        (APPEARANCE_SETTINGS, APPEARANCE_SETTINGS_BEFORE, APPEARANCE_SETTINGS_AFTER),
    ):
        source = (src / path).read_text(encoding="utf-8")
        source = replace_once(path, source, before, after)
        if path == CONTROLLER:
            for eligibility_import in ELIGIBILITY_IMPORTS:
                source = replace_once(path, source, eligibility_import, "")
        elif CONTROLLER_IMPORT not in source:
            source = replace_once(
                path, source, PREFERENCE_IMPORT, CONTROLLER_IMPORT + PREFERENCE_IMPORT
            )
        pending.append((src / path, source))
    for path, source in pending:
        path.write_text(source, encoding="utf-8")
