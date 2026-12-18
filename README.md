# Inzy Browser for Android

<img src="branding/icon-96.png" alt="Inzy compass and shield" width="72">

Inzy (working name) is a privacy-focused Android browser built on native Chromium **159.0.8154.58**. It combines a single top address bar, built-in ad and tracker filtering, and support for compatible Chrome extensions without sponsored start-page content. Its native `chrome_public_apk` includes Blink, V8, Chromium networking and sandboxing. The Android UI uses Chromium’s Java views and preferences. The repository contains patches, Android source, rule generation, upstream pins and ARM64 build tooling.

[Architecture and implementation plan](docs/inzy-blueprint.md) · [Buildkite instructions](docs/arm64-test-build.md#buildkite) · [Release controls](docs/releases.md)

## Download the ARM64 test build

[**Download APK**](https://github.com/inzyhere/android-privacy-browser/releases/download/test-build-12/Inzy-arm64-test.apk) · [Release notes and checksums](https://github.com/inzyhere/android-privacy-browser/releases/tag/test-build-12)

Buildkite #12 compiled source `502c428`. The APK is about 330 MiB. Its ARM64 ABI, package ID, signature and SHA-256 were verified. The screenshots below show the app running on an Android 16 phone. They are not a full install, upgrade, or feature test. This is a private prerelease, not a production or stable build. GitHub sign-in with repository access is required.

## Android screenshots

| New tab | Privacy protections | Extensions |
| :---: | :---: | :---: |
| <img src="branding/screenshots/new-tab.jpg" alt="Android new tab with top address bar and search shortcuts" width="220"> | <img src="branding/screenshots/privacy-protections.jpg" alt="Privacy protections menu with Standard, Strict and Custom options" width="220"> | <img src="branding/screenshots/extensions.jpg" alt="Extensions panel listing uBlock Origin Lite" width="220"> |

Captured on an OPPO A3 Pro 5G running Android 16.

## Interface mockup

![Concept mockup of the Android start page in light and dark themes](branding/browser-mockup.svg)

*Illustration, not a device screenshot. The example shortcuts represent frequently visited sites; a new profile starts without these shortcuts.*

## Using Inzy

- **Start page** — One top address and search bar, a tab switcher and a three-dot menu. Up to eight frequent sites come from local history. A fresh profile has no tiles. There is no start-page logo or second search field.
- **Search** — Google is the default on new profiles. Select another provider under Settings → Search engine. Existing choices, regional choice screens and enterprise policies take precedence.
- **Search actions** — Regular new tabs offer microphone search, Google Lens, Google AI Mode and Gemini. Review a selected photo before sending it to Lens. [Requirements and privacy](docs/features.md#search-engines).
- **Settings** — Search the native settings, choose a default browser and search engine, manage tabs, site permissions, notifications, languages, downloads, accessibility and appearance. System, Light, Dark and optional website darkening are under Appearance → Theme. Some rows depend on the device.
- **Switching browsers** — Under **Settings → Import browser data**, select an export file for website logins, Autofill addresses, recent browsing and search history, or bookmarks. Review the eligible count and confirm. See [accepted formats and limits](docs/features.md#import-browser-data).
- **Default browser** — Select **Settings → Make Inzy default browser** and confirm Inzy in Android’s chooser. When Inzy already holds the role, the row reads **Default browser** and opens system settings. If another browser opens web links, Inzy can also ask after 30 minutes of active regular browsing. You can snooze or disable the reminder.
- **Passwords** — Settings → Autofill and passwords keeps the local manager, addresses and payment preferences. Google Password Manager opens `passwords.google.com`. Android handles provider selection, including Google where installed and supported. Inzy does not sync with a Chrome account.
- **Page menu** — New incognito tab, bookmarks, history, recent tabs, downloads, delete browsing data, site controls, Zoom, sharing, find, reading mode, desktop site, settings and help. Page and policy checks determine availability. Translation depends on Chromium service support. Enable **Settings → Privacy protections → One-tap clearing** to add **Delete last 15 minutes now** to the regular tab menu. The optional Gemini shortcut opens its website without passing the current page.
- **Developer options** — Under Settings → Developer options, enable **On-device DevTools** for Inspect, Console and View page source on regular web tabs. The switch defaults off. Native tracing remains available. See the [device checklist](docs/arm64-test-build.md).
- **Privacy and page tools** — Reader view, local protection presets, consent overlay hiding, per-origin scripts, media detection, playlist links, local playback and encrypted backup. See [feature behavior and limits](docs/features.md) and [privacy](PRIVACY.md).
- **Extensions** — Chromium’s Web Store and management UI, with **On click** as the initial choice on eligible host access prompts. Manifest V3 is the normal path. Legacy Manifest V2 is experimental and off by default at `chrome://flags/#inzy-legacy-manifest-v2`. Store installation, APIs and compatibility require device tests.

## Source checks

Use Python 3.10+, Git, a JDK supporting Java 17, a C++20 compiler (g++), Node.js with the built-in test runner, Android SDK Platform 36 and Android SDK Build Tools. Set `ANDROID_HOME` to the SDK. A standalone Eclipse compiler can be selected with `ECJ_JAR`. The first source check downloads partial Chromium and V8 trees, Titanium, Vanadium and pinned filter lists under `~/.cache/privacy-browser`. It applies patches in a disposable directory.

```sh
python3 -m venv "$HOME/.cache/privacy-browser/venv"
py="$HOME/.cache/privacy-browser/venv/bin/python"
"$py" -m pip install -r tools/check-requirements.txt
"$py" -m unittest discover -s tests -v
tests/run-java.sh
node --test tests/page.test.cjs
"$py" -m tools.audit
"$py" -m tools.check_android
"$py" -m tools.check_signing
"$py" -m tools.browser check --java --resources --native
```

The lightweight `python3 -m tools.browser check` works without the SDK. The additional flags parse changed Java, compile selected Android resources and run isolated C++ functions with host fixtures. The signing test uses a synthetic APK and disposable keys. These checks do not link the browser or run Android.

## ARM64 build and distribution

For the full browser on a prepared Buildkite agent run **`bash .buildkite/build-android.sh`**. This command uses the current Android overlays, the UI policies from main and the pinned network filters.

For a local build use an x86-64 Ubuntu Chromium builder with ample SSD space and permission to install dependencies. The destination must be new and outside this repository.

```sh
python3 tools/check_build_host.py "$HOME"
python3 -m tools.browser build "$HOME/inzy-build" --jobs 4
```

Optional ARMv7 and x86-64 test profiles are described in the [builder guide](docs/arm64-test-build.md#experimental-android-architectures). ARM64 is the only release target. The test target is `$HOME/inzy-build/src/out/Inzy/apks/ChromePublic.apk` with package `com.inzyhere.privacybrowser.testbuild`. See [build and device tests](docs/arm64-test-build.md) and [release controls](docs/releases.md). Public GitHub-hosted Linux runners handle source checks. Full compilation requires a dedicated Chromium builder. No paid compute is provisioned.

## Source and notices

[Chromium](https://chromium.googlesource.com/chromium/src/), [Vanadium](https://github.com/GrapheneOS/Vanadium) and [Titanium](https://github.com/jqssun/android-titanium-browser) are independent upstream projects. The phone adaptations in `patches/01-phone.patch` derive in part from Titanium’s patch script. See [license status](LICENSE), [dependency inventory](THIRD_PARTY_NOTICES.md), [upstream notices](licenses/), [contributing](CONTRIBUTING.md) and [security reporting](SECURITY.md). EasyList and EasyPrivacy use a [pinned snapshot](https://github.com/easylist/easylist/tree/74ef03e915f73457e99ffb70027d1fb769358956). Review [filter licensing](https://easylist.to/pages/licence.html), codec rights and corresponding-source obligations before distribution.
