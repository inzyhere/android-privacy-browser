# ARM64 test build and device checks

## Buildkite

Use the following command from the repository root on a trusted, pre-provisioned Linux x86-64 agent with the Chromium Android build prerequisites installed. Use a fresh checkout of the merged commit. No signing secrets are needed.

```sh
bash .buildkite/build-android.sh
```

The script runs Python tests and host checks, builds the full test browser and uploads `Inzy-arm64-test.apk`, `SHA256SUMS` and `SOURCE_COMMIT` under `artifacts/<commit>/` through the Buildkite agent after APK verification. It does not trigger a pipeline, create a release or provision a runner. Select the trusted queue in your existing Buildkite pipeline. Use a fresh ephemeral agent or clean up the printed scratch directory after collecting logs.

The default build root is `$TMPDIR` or `/tmp`. Set `INZY_BUILD_ROOT` to a large existing directory outside the checkout if needed. Plan for 250–300 GB of free SSD and about 32 GB of RAM. Set `INZY_JOBS` to change the default of four compiler jobs. By default the wrapper passes `--deps-installed` and does not install system packages. For a trusted ephemeral Ubuntu agent only, set `INZY_INSTALL_DEPS=1` to run the pinned Chromium dependency installer. Bootstrap packages such as `file` still need to be present before running the wrapper. Do not enable this mode on a shared machine.

## GitHub Actions

Lightweight checks run on standard public GitHub runners. Private repositories skip this workflow to avoid spending minutes. GitHub Actions APK compilation runs via **Inzy ARM64 build** on a protected default branch, after enabling its build input. A successful job uploads a test artifact for seven days with the SHA-256 in the job summary.

Use an isolated ephemeral x64 Linux runner restricted to this trusted workflow. Do not attach a persistent runner with private network access or credentials to public pull requests. Configure the `trusted-android-build` environment with approved reviewers and deployment limited to the protected default branch. Set `INZY_BUILD_RUNNER` to the unique runner label at repository level. Leave it unset until capacity is available. No release credentials belong on that machine.

## Builder

Use a dedicated x86-64 Linux builder supported by Chromium, preferably Ubuntu 24.04. The preflight checks for 100 GB free and 8 GB RAM. Plan substantially more for checkout, Android dependencies, PGO and linking. Start with four jobs and adjust for the host. Git, Python 3, curl, a working system CA store and permission to run Chromium’s system package installer are needed.

```sh
python3 tools/check_build_host.py "$HOME"
python3 -m tools.browser check
python3 -m tools.browser build "$HOME/inzy-build" --jobs 4
```

The build only uses a new destination. It fetches the exact Chromium and depot_tools commits from `upstream.lock.json`, runs gclient with the Android solution, applies the pinned Vanadium subset and project patches, and patches V8 and verifies unmodified regional search data at Chromium’s revisions. It generates the isolated ARM64 profile from Titanium’s Git object, installs build dependencies, runs hooks, GN and autoninja. The final checks look for the uncompressed ruleset, ARM64 libraries, absence of CRX payloads, a valid signature and the expected package. No release signing key is needed. The build uses Chromium’s test signing path.

The original profile can also be inspected independently.

```sh
python3 tools/prepare_upstream.py "$HOME/inzy-upstream"
python3 -m tools.configure_arm64 "$HOME/inzy-upstream"
```

Do not run Titanium’s release script on this tree. Its extension download, external installation exceptions and release signing are separate from Inzy. The Inzy source check uses GitHub mirrors. Full builds additionally need Google source hosts, CIPD, Google Storage, Google downloads and Ubuntu package mirrors. A failed build leaves the checkout for diagnosis. After fixing a compile failure, use the same checkout’s depot_tools and rerun the failing command, or start a clean build in a different directory.

## Experimental Android architectures

ARM64 remains the default for Buildkite, GitHub Actions and the command line. Select one target per fresh checkout. The trusted Actions job also accepts `armeabi-v7a` or `x86_64` in the ABI selector when `release_candidate` is off. Locally use `python3 -m tools.browser build "$HOME/inzy-x64" --abi x86_64 --jobs 4` or select `--abi armeabi-v7a` with a different build directory.

These test profiles use Chromium’s Android `arm` and `x64` targets. Host tests verify generated GN configuration and that the APK contains the requested ABI only. Full toolchain, extension, PGO, native library and device compatibility still need verification. The signing workflow only accepts ARM64.

## Android acceptance checks

1. Use a dedicated ARM64 test device with USB debugging authorized. Run `adb install -r "$HOME/inzy-build/src/out/Inzy/apks/ChromePublic.apk"`. Verify Inzy launches separately from other browsers, has an empty extension list and offers no account prompt. Check the address bar position at the top after restarting. Check the new tab page has no logo, second search field or shortcuts before visiting sites. Confirm two rows of four sites after visiting eight domains. Check System, Light, Dark and optional website darkening under Settings → Appearance → Theme.
2. Confirm Google handles a fresh-profile search. Choose a different engine, restart and verify the choice survives. Add a custom engine from Manage search engines and site search. Exercise search, bookmarks, tabs, downloads, back navigation, camera and location permission prompts, and private browsing. Check that private cookies and history disappear after closing all private tabs. Confirm HTTPS upgrades, certificate errors and site isolation. Inspect idle and browsing traffic for unexpected uploads.
3. Run the local probe below with all extensions disabled. Test cold start and repeat after indexing and restarting. Check that an exception on one origin leaves filtering active on another.
4. Install a trusted MV3 extension requesting host access from the Web Store. Check the permission dialog, default on-click access, manual site grants, popup, private-tab isolation, restart and removal. Repeat with a trusted legacy extension where available, both before and after enabling the experimental flag and restarting. Confirm untrusted off-store installations trigger Chromium’s safeguards.
5. Before distribution, review security fixes against current Chromium stable, refresh the upstream and list pins, run a network audit and arrange release signing, updates and source distribution.

## Local filter probe

From the repository, serve only the fixture directory. Keep the server running during the test.

```sh
adb reverse tcp:37941 tcp:37941
python3 -m http.server 37941 --bind 127.0.0.1 --directory tests/device
```

On the phone visit `http://127.0.0.1:37941/`. The control must load. The two other image URLs match the pinned rules `/ad728.png$image` and `/2x2.gif?$image`. With blocking on, neither probe should reach the server. Select **Allow ads and trackers here**. All three images should now load. Select **Block ads and trackers here** to restore protection. Check the server log on each reload to distinguish blocking from a broken image or connection. Stop the server and run `adb reverse --remove tcp:37941` when finished.

## Settings and inspection checks

With the local fixture server above running, open `http://127.0.0.1:37941/tools.html` in a regular test tab.

1. Check the single address field and three-dot menu. Confirm site controls, Zoom, find, desktop mode, bookmarks, recent tabs, sharing and the local help dialog. Disable the Zoom entry from Accessibility and confirm the choice persists. Open Settings and search for Privacy protections, Safety check and Developer options.
2. On a fresh profile verify Inspect, Console and View page source are absent. Enable Settings → Developer options → On-device DevTools. Inspect the fixture button, then open Console and tap the button to see the click count. Verify source view only on eligible pages. Change pages and tabs while the menu is open and confirm stale actions are ignored. Repeat on a private tab, a native page and a device with a policy disabling DevTools. No inspection action should open there. Close existing tools, turn the switch off and restart.
3. On the fixture confirm at most four processors and 4 GB memory where reported. The unmasked WebGL extension should be hidden when WebGL is available. Test interactive graphics, a worker-heavy site and a site using hardware-based quality selection for regressions.
4. In Settings → Autofill and passwords check the local manager with synthetic data, the exact Google web destination and Android provider selection. Test a device without Google services and a second device with them. Cancel the provider chooser and confirm the existing selection remains. Check that opening Settings alone makes no password-manager web request. Check the optional Gemini three-dot menu entry is absent by default, opens only on request and never includes page data.
5. Test protection presets and site exceptions on two HTTPS origins. Save and remove a harmless site script. Verify local safety information changes after changing HTTPS mode and scripts. Export a sample encrypted backup and confirm incorrect passphrases fail. Restore to a clean profile and verify the exclusions described in the privacy notice.
6. Use your own HTTPS test videos. Check direct downloads, a clear VOD playlist with two quality choices, rejected encrypted and live manifests, revoked folder access, cancellation, low disk space, offline playback, subtitles, PiP and explicit background audio. Verify private downloads always ask where to save, leave no playlist links and display a warning about persistent files.

## Release device evidence

Use a disposable profile and authorized test accounts only. Record the exact commit, APK SHA-256, Android version, ABI and device class. Save measurements with the test report. Remove personal browsing data from reports and screenshots.

- **Incognito isolation** — On the local `tools.html` page, set the regular marker. Confirm both fields read “regular”. Copy the address into a new private tab. Confirm empty fields, set the private marker and verify the regular tab still reads “regular” after refresh. Close all private windows and repeat with a new private tab. Confirm the new tab reads empty. An unavailable field is inconclusive. Remove the test markers.
- **One-tap clearing** — Check that the regular shortcut is absent on a fresh profile. Opt in under Privacy protections and use it with disposable recent history. Verify eligible tabs close and recent history, cookies and cache are removed. Confirm bookmarks survive. Repeat in multi-window mode and check that the review dialog appears. Disable the shortcut and verify removal after restart.
- **Download integrity** — On an authorized HTTPS host test an extensionless endpoint with a known video MIME type. Download two distinct files simultaneously. Cancel one, then interrupt and resume the other. Compare its SHA-256 with the original. Check notification privacy and verify that a changed ETag causes a restart or clean failure. For remuxed HLS compare duration, track count, decoded samples and audio alignment instead of the container digest.
- **Memory** — Record `adb shell dumpsys meminfo com.inzyhere.privacybrowser.testbuild` at cold start, after opening eight fixed pages, during two downloads, after playback and after closing the tabs. Include isolated renderer processes separately when reporting overall memory. Repeat three times on the same device for Standard and Strict. Investigate retained growth, renderer crashes and low-memory kills before shipping.
- **Accessibility** — Enable TalkBack, large display and maximum text size. Check focus order, spoken labels and ability to leave every menu, dialog, player and picker. Check portrait and landscape, both themes, keyboard navigation, 48 dp touch targets, 4.5:1 normal text contrast and clear progress/cancellation announcements.
- **Compatibility** — With extensions disabled, exercise articles, forms, authentication redirects, embedded video, shopping carts and graphics in Standard and Strict. Record missed ads and false positives separately. Verify the per-site exception restores the affected site only. Repeat the extension permission checks above. Keep the classifier opt-in until a representative real-site test passes.

## Migration and browser role tests

Use synthetic accounts and a disposable regular profile. Never use a real password export in test reports.

1. Go to Settings → Import browser data. Cancel the document picker, cancel the preview and cancel the device unlock in separate trials. Verify each leaves saved logins unchanged. Rotate the device and reopen Settings to check that pending data is discarded.
2. Import a test password CSV with one new username, one existing username with a different password and an invalid URL. Verify the old password still works, only the new eligible account was added and no imported secret appears in notifications, logs or the playlist backup. Repeat with password saving disabled.
3. Import an address with a leading-zero postal code and an HTML bookmark file with a normal URL and a bookmarklet. Verify the local Autofill entry and the single web bookmark. Test disabled Autofill and bookmark editing policy.
4. Import dated Takeout fixtures with an ordinary page, a search result, a repeated URL, an old visit and a token link. Check the history dates, exclusions and absence of navigation requests. Try a private profile and a managed profile that disables history saving.
5. From Settings choose Make Inzy default browser. Cancel once, then select Inzy. Test an ordinary HTTPS link from another app. Change the default in system settings and return to verify the row refreshes. Test both the role chooser and default-apps fallback. Restore the device’s previous setting after verification.

## Timed browser prompt and search actions

1. Select another default browser. Accumulate 30 minutes across regular sessions on a test device, interacting at least once per minute. Check that background, private and unfocused windows do not add time. Cross the threshold while typing or watching full-screen video. Resume ordinary browsing and pause input for two seconds. Verify one prompt. Check **Not now**, Back, seven-day snooze, permanent dismissal, and cancellation of Android’s role request. Repeat with Inzy as default and with no default. Neither should show the prompt.
2. In light and dark themes check the action row above the history tiles, a single top address field, TalkBack labels and large text on a narrow device. Confirm that private tabs have no Inzy search row. Record network activity before tapping anything. Opening a new tab alone should not contact Gemini or upload to Lens.
3. Test mic permission denial, cancellation, a device without a speech service, and a successful voice search with a different selected provider. Test voice, Lens and AI policy restrictions.
4. Use a synthetic photo with test metadata. Check picker cancellation, malformed and oversized inputs, rotation, tab switching during preparation, preview cancellation and successful search. Verify no upload before confirmation. Inspect the multipart request for a generic filename, no original metadata and the expected resized pixels. Test the document picker on Android 12 and the photo picker on Android 13 or later.
5. Ask AI Mode a non-sensitive question containing Unicode, a plus and an ampersand. Confirm one encoded query and check regional fallback. Open Gemini from a regular tab, test signed-out and signed-in behavior and confirm no current page or question is prefilled. Changing the menu shortcut must leave the new-tab action available.
