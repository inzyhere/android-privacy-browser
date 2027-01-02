"""Materialize and validate Inzy's pinned Android Chromium patch set."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from xml.etree import ElementTree

from tools import apply_android_history_tiles as history_tiles, apply_top_omnibox, host_rules, page_tools, search_policy
from tools import audit, native_check
from tools.configure_arm64 import (DEFAULT_ABI, RELEASE_PACKAGE, TARGET_CPUS, TEST_PACKAGE,
                                   check_target, configure as android_profile)
from tools.prepare_upstream import ROOT, checkout, git, load_pin, verify_gitlink

LOCK = json.loads((ROOT / "upstream.lock.json").read_text())
CACHE = Path.home() / ".cache" / "privacy-browser"
# Pinned Vanadium series. Follow Titanium's phone compatibility exclusions,
# keep HTTPS component updates & card suppression, omit package migration
# and the separate config APK's index cleanup and regional rule payloads.
# 0124 changes the default provider. Retain Chromium’s Google fallback instead.
SKIP = {43, 61, 106, 116, 122, 124, 125, 128, 157, 173, 197, 199, 207, 230, 242, 282}
EXTENSION_PROMPT = "chrome/browser/ui/android/extensions/java/src/org/chromium/chrome/browser/ui/extensions/ExtensionInstallDialogBridge.java"
MENU_DELEGATE = "chrome/android/java/src/org/chromium/chrome/browser/app/appmenu/AppMenuPropertiesDelegateImpl.java"
NEW_TAB_LAYOUT = "chrome/android/java/res/layout/new_tab_page_layout.xml"
APPEARANCE_SETTINGS = "chrome/android/java/res/xml/appearance_preferences.xml"
NIGHT_MODE = "chrome/browser/ui/android/night_mode/java/src/org/chromium/chrome/browser/night_mode/NightModeUtils.java"
ADDRESS_BAR = "chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/settings/AddressBarPreference.java"
EXTRA = [
    "LICENSE",
    "chrome/VERSION",
    "DEPS",
    EXTENSION_PROMPT,
    MENU_DELEGATE,
    "chrome/browser/chrome_browser_main.cc",
    "extensions/common/api/webstore_private.json",
    NEW_TAB_LAYOUT,
    APPEARANCE_SETTINGS,
    NIGHT_MODE,
    ADDRESS_BAR,
    search_policy.FILE,
    str(history_tiles.BRIDGE),
    str(history_tiles.TOP_SITES),
    str(apply_top_omnibox.CONTROLLER),
    str(apply_top_omnibox.APPEARANCE_SETTINGS),
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def upstream(cache):
    _, commit = load_pin(LOCK, "titanium")
    ti = cache / commit[:8]
    if not ti.exists():
        subprocess.run([sys.executable, ROOT / "tools/prepare_upstream.py", ti], check=True)
    for name, path in [("titanium", ti), ("vanadium", ti / "vanadium")]:
        _, pin = load_pin(LOCK, name)
        require(git(path, "rev-parse", "HEAD") == pin, f"Wrong revision at {path}")
        require(not git(path, "status", "--porcelain", "--ignored"), f"Dirty cache at {path}")
    verify_gitlink(ti, LOCK["vanadium"]["commit"])
    return ti


def filters(cache):
    pin = LOCK["filters"]
    parts = []
    for name in ("easylist", "easyprivacy"):
        digest = pin["sha256"][name]
        require(re.fullmatch(r"[a-f0-9]{64}", digest), f"Invalid digest for {name}")
        file = cache / digest
        if file.exists():
            data = file.read_bytes()
        else:
            url = f"https://raw.githubusercontent.com/easylist/easylist/{pin['commit']}/{name}.txt"
            with urllib.request.urlopen(url, timeout=90) as response:
                data = response.read()
        require(sha(data) == digest, f"Wrong SHA-256 for {name}")
        if not file.exists():
            file.write_bytes(data)
        parts.append(data)
    hosts = (ROOT / "filters/trackers.hosts").read_bytes()
    require(sha(hosts) == pin["hosts_sha256"], "Wrong hosts SHA-256")
    parts.append(host_rules.compile_hosts(hosts.decode("ascii")))
    return b"\n".join(parts)


def series(ti):
    patches = sorted((ti / "vanadium/patches").glob("*.patch"))
    require([int(p.name[:4]) for p in patches] == list(range(1, 314)),
            "Unexpected Vanadium patch sequence")
    return [p for p in patches if int(p.name[:4]) not in SKIP] + sorted(
        (ROOT / "patches").glob("*.patch"))


def inputs(patches):
    paths = set()
    for patch in patches:
        with patch.open("rb") as lines:
            for line in lines:
                if line.startswith(b"diff --git a/"):
                    paths.add(line.split()[2][2:].decode())
    return paths


def snapshot(cache, repo, commit, files, dest):
    """Fetch only touched blobs, then copy them out to a disposable patch sandbox."""
    source = cache / f"{repo}-{commit}"
    patterns = "".join(f"/{name}\n" for name in sorted(files))
    if not source.exists():
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            path = Path(tmp) / "git"
            path.mkdir()
            git(path, "init", "-q")
            git(path, "remote", "add", "origin", f"https://github.com/{repo}/{repo}.git")
            git(path, "fetch", "--depth=1", "--no-tags", "--filter=blob:none", "origin", commit)
            git(path, "config", "core.sparseCheckout", "true")
            (path / ".git/info/sparse-checkout").write_text(patterns)
            git(path, "checkout", "-q", "--detach", commit)
            path.rename(source)
    require(git(source, "rev-parse", "HEAD") == commit, f"Wrong revision at {source}")
    require(not git(source, "status", "--porcelain", "--ignored"), f"Dirty cache at {source}")
    if (source / ".git/info/sparse-checkout").read_text() != patterns:
        subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "--stdin"],
                       cwd=source, text=True, input=patterns, check=True)
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns(".git"))
    return source


def dependency(src, name):
    entry = git(src, "ls-tree", "HEAD", "--", name).split()
    require(entry[:2] == ["160000", "commit"], f"Missing gitlink for {name}")
    return entry[2]


def apply(path, patches):
    for patch in patches:
        subprocess.run(["git", "apply", "--whitespace=nowarn", patch], cwd=path, check=True)


def check(cache, ti, rules, syntax=False, resources=False, native=False):
    patches = series(ti)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        src = Path(temp) / "src"
        ref = snapshot(cache, "chromium", LOCK["chromium"]["commit"],
                       inputs(patches) | set(EXTRA), src)
        audit.verify_notices(src, ti)
        search_policy.check(LOCK["search_data"], dependency(ref, search_policy.DATA), cache=cache)
        v8 = sorted((ti / "vanadium/subprojects_patches/v8").glob("*.patch"))
        snapshot(cache, "v8", dependency(ref, "v8"), inputs(v8), src / "v8")
        apply(src / "v8", v8)
        print(f"Applying {len(patches)} Chromium patches and {len(v8)} V8 patches", flush=True)
        apply(src, patches)
        configure(src, ti, rules)
        if native:
            native_check.check(src)
        if syntax:
            check_java(src)
        if resources:
            compile_settings(src)
        print("Source check passed. GN, APK and device checks require a full build.")


ANDROID_SOURCES = Path("chrome/android/java/src/org/chromium/chrome/browser/inzy")


def install_features(src, rules):
    # The same GN inputs must be materialized for both the sparse check and the full APK.
    folder = src / ANDROID_SOURCES
    folder.mkdir(parents=True, exist_ok=True)
    for source in (ROOT / "android/inzy").glob("*.java"):
        shutil.copyfile(source, folder / source.name)
    shutil.copyfile(ROOT / "android/chromium/ImportTarget.java", folder / "ImportTarget.java")
    (folder / "PageTools.java").write_text(page_tools.render(rules))
    gni = (src / "chrome/android/chrome_java_sources.gni").read_text()
    expected = set(re.findall(r'/browser/inzy/([a-zA-Z]+[.]java)"', gni))
    require(expected and expected == {f.name for f in folder.glob("*.java")},
            "Inzy Java files and GN source list differ")


def check_java(src):
    import tree_sitter
    import tree_sitter_java

    parser = tree_sitter.Parser(tree_sitter.Language(tree_sitter_java.language()))
    changed = inputs((ROOT / "patches").glob("*.patch"))
    changed.update((str(apply_top_omnibox.CONTROLLER), str(apply_top_omnibox.APPEARANCE_SETTINGS)))
    files = sorted(name for name in changed if name.endswith(".java"))
    files.extend(str(p.relative_to(src)) for p in (src / ANDROID_SOURCES).glob("*.java"))
    require(files, "No Android changes found")
    for name in files:
        tree = parser.parse((src / name).read_bytes())
        require(not tree.root_node.has_error, f"Java syntax error in {name}")
    print(f"Parsed {len(files)} changed Java sources")


def brand(src, ti):
    icons = ROOT / "branding"
    res = src / "chrome/android/java/res_vanadium_base"
    for density, size in zip(("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi"), (2, 3, 4, 6, 8)):
        folder = res / f"mipmap-{density}"
        for name in ("app_icon", "layered_app_icon", "layered_app_icon_background"):
            px = size * (24 if name == "app_icon" else 54)
            shutil.copyfile(icons / f"icon-{px}.png", folder / f"{name}.png")
    shutil.copyfile(icons / "themed_app_icon.xml", res / "drawable/themed_app_icon.xml")
    channel = res / "values/channel_constants.xml"
    channel.write_text(channel.read_text().replace('false">Vanadium', 'false">Inzy'))

    # Limit rebranding to the upstream UI messages. Preserve paths, API names,
    # license comments and credit to upstream authors.
    for filename in inputs(sorted((ti / "vanadium/patches").glob("*.patch"))[:3]):
        if not filename.endswith((".grd", ".grdp", ".xtb")):
            continue
        file = src / filename
        data = file.read_bytes()
        file.write_bytes(re.sub(rb'Vanadium(?! Authors)', b'Inzy', data))


def configure(src, ti, rules, package=TEST_PACKAGE, abi=DEFAULT_ABI):
    version = ".".join(line.split("=")[1] for line in (src / "chrome/VERSION").read_text().splitlines())
    require(version == LOCK["chromium"]["version"], "Chromium version mismatch")
    history_tiles.apply(src, include_layout=False)
    apply_top_omnibox.apply(src)
    brand(src, ti)
    install_features(src, rules)
    (src / "vanadium/android_config/filter_lists/filter_lists_easylist.txt").write_bytes(rules)
    process = src / "chrome/browser/browser_process_impl.cc"
    code = process.read_text()
    require(code.count("INZY_FILTER_SHA256") == 1, "Missing filter version placeholder")
    process.write_text(code.replace("INZY_FILTER_SHA256", sha(rules)))

    args = android_profile(git(ti, "show", "HEAD:args.gn"), package, abi)
    args += "enable_android_secondary_abi = false\n"
    for flag in [f'target_cpu = "{TARGET_CPUS[abi]}"', 'is_desktop_android = true', 'target_os = "android"',
                 f'chrome_public_manifest_package = "{package}"', 'enable_reporting = false']:
        require(flag in args.splitlines(), f"Missing GN argument {flag}")
    out = src / "out/Inzy"
    out.mkdir(parents=True, exist_ok=True)
    (out / "args.gn").write_text(args)
    validate(src)


SETTINGS = {
    "chrome/android/java/res/xml/main_preferences.xml": {
        "search_engine", "address_bar", "privacy", "inzy_safety", "default_browser", "inzy_import",
        "autofill_and_passwords", "inzy_protection", "tabs", "homepage", "notifications",
        "appearance", "inzy_gemini", "accessibility", "content_settings", "languages",
        "downloads", "developer", "about_chrome",
    },
    "chrome/android/java/res/xml/developer_preferences.xml": {"tracing", "inzy_inspect"},
    "chrome/browser/autofill/android/java/res/xml/autofill_and_passwords_preferences.xml": {
        "autofill_and_passwords_gpm", "autofill_and_passwords_payments",
        "autofill_and_passwords_addresses", "inzy_google_passwords", "inzy_google_autofill",
        "inzy_providers",
    },
}


def validate_preferences(path, expected):
    android = "{http://schemas.android.com/apk/res/android}"
    rows = {}
    for pref in ElementTree.parse(path).iter():
        key = pref.get(android + "key")
        if key:
            require(key not in rows, f"Duplicate setting {key} in {path}")
            rows[key] = pref
    require(expected <= rows.keys(), f"Missing settings in {path}: {expected - rows.keys()}")
    if "inzy_inspect" in rows:
        switch = rows["inzy_inspect"]
        require(switch.tag.endswith(".ChromeSwitchPreference")
                and switch.get(android + "persistent") == "false"
                and switch.get(android + "defaultValue", "false") == "false",
                "DevTools must be controlled by the explicit opt-in switch")


SEARCH_ACTIONS_LAYOUT = "chrome/android/java/res/layout/inzy_search_actions.xml"
SUGGESTIONS_CONTAINER = "chrome/browser/ui/android/omnibox/java/res/layout/suggestions_result_container.xml"
TOOLBAR_PHONE_LAYOUT = "chrome/browser/ui/android/toolbar/java/res/layout/toolbar_phone.xml"
THEMES_TEMPLATE = "components/browser_ui/theme/android/templates/res/values/themes.xml"


def compile_settings(src):
    binary = os.environ.get("AAPT2")
    if not binary:
        candidates = (Path(os.environ.get("ANDROID_HOME", "/nonexistent")) / "build-tools").glob("*/aapt2")
        binary = next(iter(sorted(candidates, reverse=True)), None)
    require(binary, "Set AAPT2 or install Android SDK Build Tools under ANDROID_HOME")
    files = [*SETTINGS, "chrome/android/java/res/values/ids.xml", NEW_TAB_LAYOUT,
             SEARCH_ACTIONS_LAYOUT, SUGGESTIONS_CONTAINER, TOOLBAR_PHONE_LAYOUT]
    files.extend(sorted((src / "chrome/android/java/res/drawable").glob("inzy_*.xml")))
    with tempfile.TemporaryDirectory() as dest:
        subprocess.run([binary, "compile", *(src / name for name in files), "-o", dest], check=True)
        require(len(list(Path(dest).glob("*.flat"))) == len(files), "Missing compiled resources")
    print(f"Compiled {len(files)} Android resource files")


def validate_search_actions(src):
    android = "{http://schemas.android.com/apk/res/android}"
    container = ElementTree.parse(src / SUGGESTIONS_CONTAINER)
    slot = container.find(f".//*[@{android}id='@+id/inzy_search_actions_slot']")
    require(slot is not None and slot.get(android + "visibility") == "gone",
            "Search actions slot must be hidden until a regular tab focuses the search bar")
    layout = ElementTree.parse(src / SEARCH_ACTIONS_LAYOUT)
    row = layout.getroot()
    require(row is not None and row.get(android + "id") == "@+id/inzy_search_actions"
            and row.get(android + "visibility") == "gone",
            "Search actions must be hidden until a regular tab is available")
    buttons = [v for v in row.iter() if v.tag in {
        "Button", "ImageButton", "androidx.appcompat.widget.AppCompatButton",
    }]
    require(sorted(v.get(android + "id", "") for v in buttons) ==
            [f"@+id/inzy_{key}" for key in ("ai_mode", "chat", "lens")],
            "Missing or duplicate search action")
    require(all(v.tag in {
        "LinearLayout", "HorizontalScrollView", "View",
        "Button", "ImageButton", "androidx.appcompat.widget.AppCompatButton",
    } for v in row.iter()), "Unexpected input in search actions")
    resources = (src / "chrome/android/chrome_java_resources.gni").read_text()
    require('"java/res/layout/inzy_search_actions.xml"' in resources,
            "Unpackaged search actions layout")
    for button in buttons:
        require(button.get(android + "text") or button.get(android + "contentDescription"),
                "Missing search button label")
        for attr in ("src", "drawableStart", "background"):
            ref = button.get(android + attr, "")
            if ref.startswith("@drawable/inzy_"):
                name = "java/res/" + ref[1:] + ".xml"
                require(f'"{name}"' in resources and (src / "chrome/android" / name).is_file(),
                        f"Unpackaged search resource {name}")


def validate(src):
    search_policy.validate_source((src / search_policy.FILE).read_text())
    for path, keys in SETTINGS.items():
        validate_preferences(src / path, keys)
    android_java = "chrome/android/java/src/org/chromium/chrome/browser/"
    devtools = ("chrome/browser/devtools/android/java/src/org/chromium/chrome/browser/"
                "devtools/DevToolsWindowAndroid.java")
    # Keep these checks against the resulting sources, including unpatched
    # upstream code that our additions depend on.
    for name, anchor in [
        ("components/browser_ui/accessibility/android/java/src/org/chromium/components/"
         "browser_ui/accessibility/PageZoomUtils.java", "PAGE_ZOOM_ALWAYS_SHOW_MENU_ITEM, true"),
        ("content/public/common/content_features.cc",
         "kAndroidDevToolsFrontend, base::FEATURE_ENABLED_BY_DEFAULT"),
        ("components/autofill/core/common/autofill_prefs.cc",
         "RegisterBooleanPref(kAutofillUsingPlatformAutofill, true)"),
        ("chrome/browser/flags/android/chrome_feature_list.cc",
         "kSettingsSearchCollapsibleSearchBox, base::FEATURE_ENABLED_BY_DEFAULT"),
        ("chrome/browser/flags/android/chrome_feature_list.cc",
         "kUseWebUiNtpAndroid, base::FEATURE_DISABLED_BY_DEFAULT"),
        (android_java + "ChromeTabbedActivity.java", "initInzySearchActions();"),
        (android_java + "ChromeTabbedActivity.java", "if (!hasFocus || tab == null || tab.isOffTheRecord()"),
        (android_java + "ChromeTabbedActivity.java", "LoadUrlParams.createLoadHttpPostParams(url, body)"),
        (android_java + "ChromeTabbedActivity.java", "mInzySearch.destroy();"),
        (android_java + "ChromeTabbedActivity.java",
         "protected boolean shouldApplyDynamicColors() {\n        return false;"),
        (android_java + "ChromeBaseAppCompatActivity.java",
         "protected boolean shouldApplyDynamicColors() {\n        return false;"),
        ("chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/home_button/HomeButton.java",
         "super.setVisibility(GONE);"),
        ("chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/top/ToolbarPhone.java",
         "private boolean shouldShowBackButtonOutside() {\n        return false;"),
        ("chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/top/OptionalBrowsingModeButtonController.java",
         "private void showHighestPrecedenceOptionalButton() {\n        hideCurrentOptionalButton();"),
        ("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox/LocationBarMediator.java",
         "boolean shouldShowLensButton() {\n        // Lens lives in the search bar dropdown instead of duplicating inside the bar.\n        return false;"),
        ("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox/LocationBarMediator.java",
         "|| !mIsTablet"),
        ("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox/suggestions/AutocompleteCoordinator.java",
         "setSearchActionsSlotObserver("),
        ("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox/suggestions/SuggestionListViewBinder.java",
         "R.id.inzy_search_actions_slot"),
        (THEMES_TEMPLATE, "#E5092A"),
        (THEMES_TEMPLATE, "#0C0F14"),
        (THEMES_TEMPLATE, "#2B3036"),
        (THEMES_TEMPLATE, "#F1F2F6"),
        (THEMES_TEMPLATE, "#1E1E1E"),
        (THEMES_TEMPLATE, "#F5F5F5"),
        (THEMES_TEMPLATE, '<item name="elevationOverlayEnabled">false</item>'),
        ("components/browser_ui/widget/android/java/res/values/colors.xml", "#F1F2F6"),
        ("components/browser_ui/widget/android/java/res/values-night/colors.xml", "#2B3036"),
        (android_java + "ntp/NewTabPageCoordinator.java",
         "public void showHomeSurfaceUiOnNtp(@Nullable Tab mostRecentTab) {}"),
        ("components/omnibox/common/android/java/src/org/chromium/components/omnibox/OmniboxFeatures.java",
         "OMNIBOX_SITE_SEARCH, FeatureState.ENABLED_IN_PROD"),
        (android_java + "ChromeTabbedActivity.java",
         "if (currentTab != null && currentTab.isOffTheRecord()) terminateIncognitoSession();"),
        (android_java + "ChromeTabbedActivity.java", "createQuickDeleteController().clearLast15Minutes();"),
        (android_java + "tabbed_mode/TabbedAppMenuPropertiesDelegate.java",
         "if (InzySettings.quickClearEnabled(mContext))"),
        ("chrome/browser/quick_delete/android/java/src/org/chromium/chrome/browser/quick_delete/"
         "QuickDeleteController.java", "onBrowsingDataDeletionFinished(TimePeriod.LAST_15_MINUTES, false)"),
        (android_java + "ChromeTabbedActivity.java", "mDefaultPrompt.interact();"),
        (android_java + "ChromeTabbedActivity.java", "this::inzyRegularTabVisible, this::inzyCanInterrupt"),
        (android_java + "settings/MainSettings.java", "InzySettings.safety("),
        (android_java + "settings/MainSettings.java", "new ImportTarget(getProfile())"),
        (android_java + "settings/MainSettings.java", "InzySettings.requestDefaultBrowser(activity)"),
        ("chrome/browser/password_manager/android/password_store_bridge.cc",
         "password_manager::CredentialUIEntry(form), PasswordForm::Type::kImported"),
        ("chrome/browser/android/history/browsing_history_bridge.cc",
         "service->AddPagesWithDetails(rows, history::SOURCE_OS_MIGRATION_IMPORTED)"),
        (android_java + "autofill/settings/AutofillAndPasswordsFragment.java", "InzySettings.passwords("),
        (android_java + "tracing/settings/DeveloperSettings.java", 'profile.getBoolean("inspect", false)'),
        (android_java + "tabbed_mode/TabbedAppMenuPropertiesDelegate.java",
         "inzyPageItem(tab, url, R.id.dev_tools_inspect"),
        (devtools, '.getBoolean("inspect", false)'),
        (devtools, 'webContents.isDestroyed() || profile.isOffTheRecord()'),
        (devtools, 'DevToolsWindowAndroidJni.get().isDevToolsAllowedFor(profile, webContents)'),
        ("components/content_settings/core/browser/cookie_settings.cc",
         "CookieControlsMode::kBlockThirdParty"),
        ("chrome/browser/ui/browser_ui_prefs.cc", "blink::kWebRTCIPHandlingDisableNonProxiedUdp"),
        ("chrome/android/java/src/org/chromium/chrome/browser/firstrun/FirstRunActivityBase.java",
         "DEFAULT_METRICS_AND_CRASH_REPORTING = false"),
        ("chrome/browser/chrome_browser_main.cc", "g_browser_process->subresource_filter_ruleset_service();"),
        ("chrome/android/BUILD.gn", "//third_party/androidx:exoplayer_java"),
        ("chrome/browser/android/tab_android.cc", "Java_TabImpl_onInzyMedia(env, peer, info.final_url.spec(), mime)"),
        ("chrome/android/java/src/org/chromium/chrome/browser/tab/TabImpl.java",
         "@CalledByNative\n    @Deprecated\n    @Override\n    public boolean isIncognito()"),
        ("components/omnibox/common/omnibox_features.cc",
         "BASE_FEATURE(kOmniboxSiteSearch, enable_if(IS_ANDROID))"),
        ("chrome/android/BUILD.gn", "//vanadium/android_config/filter_lists:easylist_ruleset_assets"),
        ("components/subresource_filter/core/browser/subresource_filter_features.cc",
         "kPresetLiveRunOnAllSites, true"),
        ("extensions/common/api/webstore_private.json", '"inactive"'),
        (APPEARANCE_SETTINGS, "night_mode.settings.ThemeSettingsFragment"),
        (NIGHT_MODE, "return ThemeType.SYSTEM_DEFAULT;"),
        (ADDRESS_BAR, "ToolbarPositionAndSource.TOP_SETTINGS;"),
        (apply_top_omnibox.CONTROLLER, apply_top_omnibox.CONTROLLER_AFTER),
        (apply_top_omnibox.MAIN_SETTINGS, apply_top_omnibox.MAIN_SETTINGS_AFTER),
        (apply_top_omnibox.APPEARANCE_SETTINGS, apply_top_omnibox.APPEARANCE_SETTINGS_AFTER),
        (history_tiles.BRIDGE, history_tiles.REPLACEMENT),
        (history_tiles.TOP_SITES, history_tiles.TOP_SITES_REPLACEMENT),
        (history_tiles.NTP_UTILS, "return LayoutType.REMOVE;"),
        ("components/content_settings/core/common/features.cc",
         "kDarkenWebsitesCheckboxInThemesSetting,\n             base::FEATURE_ENABLED_BY_DEFAULT"),
        ("chrome/android/java/src/org/chromium/chrome/browser/ntp/NewTabPageCoordinator.java",
         "mNtpSearchBox.getView().setVisibility(View.GONE)"),
        ("components/ntp_tiles/most_visited_sites.cc", "tile.source != TileSource::TOP_SITES"),
        (EXTENSION_PROMPT, "ModalDialogProperties.FILTER_TOUCH_FOR_SECURITY, true"),
        (EXTENSION_PROMPT, "mOnClickRadioButton.setChecked(true)"),
        (MENU_DELEGATE, "bundle.putString(TAB_URL_BUNDLE_KEY, tabUrl.getSpec())"),
        ("chrome/browser/ui/browser_ui_prefs.cc", "prefs::kHttpsOnlyModeEnabled, true"),
        ("chrome/browser/profiles/profile.cc", "prefs::kSearchSuggestEnabled,\n      false"),
        ("base/allocator/partition_alloc_features.cc",
         "MemoryTaggingEnabledProcesses::kNonRenderer"),
        ("base/allocator/partition_alloc_features.cc",
         "BASE_FEATURE(kPartitionAllocPermissiveMte,\n#if PA_BUILDFLAG(USE_FULL_MTE)"),
        (android_java + "ChromeTabbedActivity.java", "LifecycleState.ACTIVE"),
        (android_java + "tab/TabImpl.java", "if (!isDestroyed() && mProfile.isNativeInitialized()"),
    ]:
        require(anchor in (src / name).read_text(), f"Missing {anchor} in {name}")
    for name, forbidden in [
        (android_java + "ntp/NewTabPageCoordinator.java", "initializeHomeModules();"),
        (android_java + "ntp/NewTabPageCoordinator.java", "initializeInzySearch();"),
        (android_java + "ntp/NewTabPageCoordinator.java", "maybeTriggerCustomizationBottomSheet();"),
        (android_java + "ntp/NewTabPageCoordinator.java", "initializeLogoCoordinator();"),
        (TOOLBAR_PHONE_LAYOUT, "extensions_toolbar_container_stub"),
        ("chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/top/ToolbarPhone.java",
         "extensions_toolbar_container"),
        ("chrome/browser/chrome_browser_field_trials.cc",
         "feature_overrides.EnableFeature(sandbox::policy::features::kAndroidGpuSandbox);"),
        ("chrome/browser/chrome_browser_field_trials.cc",
         "site_isolation::features::kSiteIsolationEnableMemoryThresholdAndroid"),
        (NEW_TAB_LAYOUT, "inzy_search_actions"),
        (NEW_TAB_LAYOUT, "inzy_private"),
        (NEW_TAB_LAYOUT, "inzy_bookmarks"),
        (NEW_TAB_LAYOUT, "@mipmap/app_icon"),
        ("chrome/android/BUILD.gn", "//titanium/dist:extension_assets"),
        ("extensions/browser/manifest_v2_handler.cc", "g_allow_mv2_for_testing = true"),
        ("chrome/android/java/AndroidManifest.xml", '<original-package android:name="org.chromium.chrome"'),
    ]:
        require(forbidden not in (src / name).read_text(), f"Unexpected {forbidden} in {name}")
    validate_search_actions(src)
    for file in ["java/res/layout/new_tab_page_layout.xml", "java/res/layout/inzy_search_actions.xml",
                 "java/res/values/ids.xml",
                 "java/res_vanadium_base/drawable/themed_app_icon.xml",
                 "java/res_vanadium_base/values/channel_constants.xml",
                 "../browser/ui/android/omnibox/java/res/layout/suggestions_result_container.xml",
                 "../browser/ui/android/toolbar/java/res/layout/toolbar_phone.xml"]:
        ElementTree.parse(src / "chrome/android" / file)


def build(work, jobs, package=TEST_PACKAGE, *, install_deps=True, abi=DEFAULT_ABI):
    """Start only in a new directory. Never reset or clean an existing source tree."""
    check_target(abi, package)
    work = work.resolve()
    require(not work.is_relative_to(ROOT), "Choose a build directory outside the repository")
    require(not work.exists(), "Choose a new build directory")
    subprocess.run([sys.executable, ROOT / "tools/check_build_host.py", work.parent], check=True)
    cache = CACHE
    cache.mkdir(parents=True, exist_ok=True)
    ti, rules = upstream(cache), filters(cache)
    work.mkdir()
    src = work / "src"
    depot = work / "depot_tools"
    chromium_url, chromium_pin = load_pin(LOCK, "chromium")
    depot_url, depot_pin = load_pin(LOCK, "depot_tools")
    checkout(src, chromium_url, chromium_pin)
    git(src, "remote", "add", "origin", chromium_url)
    checkout(depot, depot_url, depot_pin)
    git(depot, "remote", "add", "origin", depot_url)
    env = dict(os.environ, PATH=f"{depot}:{os.environ['PATH']}", DEPOT_TOOLS_UPDATE="0")
    env.pop("GCLIENT_FILE", None)
    subprocess.run([depot / "ensure_bootstrap"], cwd=work, env=env, check=True)
    require(git(depot, "rev-parse", "HEAD") == depot_pin, "depot_tools changed during bootstrap")
    # Retain Titanium's Android/PGO solution. Use our pinned filters, no
    # external extension download, and check subproject patch failures.
    solution, hooks = (ti / ".gclient").read_text().split("hooks = [", 1)
    require("target_os = ['android']" in hooks, "Expected Android solution")
    (work / ".gclient").write_text(solution + "target_os = ['android']\n")
    subprocess.run(["gclient", "sync", "--no-history", "--nohooks", "-j", str(jobs)],
                   cwd=work, env=env, check=True)
    require(git(src, "rev-parse", "HEAD") == LOCK["chromium"]["commit"], "gclient changed Chromium")
    apply(src, series(ti))
    require(git(src / "v8", "rev-parse", "HEAD") == dependency(src, "v8"), "Wrong V8 pin")
    v8 = sorted((ti / "vanadium/subprojects_patches/v8").glob("*.patch"))
    require(v8, "Missing V8 patches")
    apply(src / "v8", v8)
    # Keep Chromium's regional lists untouched. Vanadium moves DuckDuckGo ahead of Google.
    regional = src / search_policy.DATA
    require(git(regional, "rev-parse", "HEAD") == dependency(src, search_policy.DATA),
            "Wrong regional search data revision")
    search_policy.check(LOCK["search_data"], dependency(src, search_policy.DATA), checkout=regional)
    configure(src, ti, rules, package, abi)
    if install_deps:
        subprocess.run(["build/install-build-deps.sh", "--android", "--no-prompt"],
                       cwd=src, env=env, check=True)
    subprocess.run(["gclient", "runhooks"], cwd=work, env=env, check=True)
    sdk_tools = check_apk_tools(src, env)
    subprocess.run(["gn", "gen", "out/Inzy"], cwd=src, env=env, check=True)
    subprocess.run(["autoninja", "-C", "out/Inzy", "-j", str(jobs), "chrome_public_apk"],
                   cwd=src, env=env, check=True)
    apk = src / "out/Inzy/apks/ChromePublic.apk"
    verify_apk(apk, abi)
    subprocess.run([sdk_tools / "apksigner", "verify", apk], env=env, check=True)
    badging = subprocess.check_output([sdk_tools / "aapt2", "dump", "badging", apk],
                                       text=True, env=env)
    require(f"package: name='{package}'" in badging, "Unexpected APK package")
    if package == RELEASE_PACKAGE:
        from tools.unsigned_apk import unsigned

        candidate = apk.with_name("Inzy-unsigned.apk")
        unsigned(apk, candidate, sdk_tools, env)
        verify_apk(candidate, abi)
        apk = candidate
    print(f"Built {package} for verification: {apk}")


def check_apk_tools(src, env):
    """Fail before compiling if the tools required to verify the APK cannot run."""
    jdk = src / "third_party/jdk/current"
    sdk_tools = src / "third_party/android_sdk/public/build-tools/37.0.0"
    env["JAVA_HOME"] = str(jdk)
    # Some SDK launchers invoke bare java and do not consult JAVA_HOME.
    env["PATH"] = str(jdk / "bin") + (os.pathsep + env["PATH"] if env.get("PATH") else "")
    for command in ([jdk / "bin/java", "-version"],
                    [sdk_tools / "apksigner", "version"],
                    [sdk_tools / "aapt2", "version"]):
        subprocess.run(command, env=env, check=True)
    return sdk_tools


def verify_apk(apk, abi=DEFAULT_ABI):
    from zipfile import ZIP_STORED, ZipFile

    with ZipFile(apk) as archive:
        require("assets/unindexed_ruleset" in archive.namelist(), "Missing filter asset")
        require(not any(n.endswith(".crx") for n in archive.namelist()), "Unexpected bundled CRX")
        asset = archive.getinfo("assets/unindexed_ruleset")
        require(asset.file_size > 0 and asset.compress_type == ZIP_STORED,
                "Missing or compressed filter asset")
        check_target(abi, TEST_PACKAGE)
        abis = {n.split("/")[1] for n in archive.namelist()
                if n.startswith("lib/") and n.endswith(".so")}
        label = "ARM64" if abi == DEFAULT_ABI else abi
        require(abis == {abi}, f"Expected only {label} libraries, found {sorted(abis)}")
        require(archive.testzip() is None, "Corrupt APK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    checker = commands.add_parser("check", help="Exercise pinned Chromium and V8 patches without compiling")
    checker.add_argument("--native", action="store_true", help="Compile and run selected C++ functions")
    checker.add_argument("--java", action="store_true", help="Also parse changed Java with tree-sitter")
    checker.add_argument("--resources", action="store_true", help="Compile Android settings XML with aapt2")
    builder = commands.add_parser("build", help="Build a single-ABI APK on a Chromium builder")
    builder.add_argument("work", type=Path, help="A new directory outside the repository")
    builder.add_argument("--abi", choices=tuple(TARGET_CPUS), default=DEFAULT_ABI,
                         help="ARM64 by default. Other Android targets are experimental test builds.")
    builder.add_argument("--jobs", type=int, default=4)
    builder.add_argument("--deps-installed", action="store_true",
                         help="Use a provisioned Android builder without running the system installer")
    builder.add_argument("--release-candidate", action="store_true",
                         help="Use the distribution package ID. Requires independent signing.")
    args = parser.parse_args()
    if args.action == "check":
        CACHE.mkdir(parents=True, exist_ok=True)
        check(CACHE, upstream(CACHE), filters(CACHE), args.java, args.resources, args.native)
    else:
        require(args.jobs > 0, "Jobs must be positive")
        build(args.work, args.jobs, RELEASE_PACKAGE if args.release_candidate else TEST_PACKAGE,
              install_deps=not args.deps_installed, abi=args.abi)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Inzy setup failed: {error}")
