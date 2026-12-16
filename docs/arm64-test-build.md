# ARM64 test build and device checks

## GitHub Actions

A push to `browser/inzy-android` starts **Inzy ARM64 test APK**. The Actions tab also offers manual dispatch once the workflow is on the default branch. The workflow runs host tests and checks the actual free disk and memory before fetching Chromium. A successful run provides `Inzy-arm64.apk` for seven days and prints its SHA-256 in the job summary. It never publishes a release.

The default GitHub-hosted Ubuntu runner may fall short of Chromium’s disk or build-time requirements. For a larger build, register a dedicated, ephemeral Linux x64 GitHub Actions runner with a unique label such as `inzy-chromium`. Use a supported Ubuntu image, allow the Chromium dependency installer to use sudo, and put the runner’s work and temporary directories on a large SSD. Only allow trusted code on this machine.

Under **Settings → Secrets and variables → Actions → Variables**, set the repository variable `INZY_BUILD_RUNNER` to the runner’s label. Re-run the failed job or push a new commit to the build branch. No release secrets are required.

## Builder

Use a dedicated x86-64 Linux builder supported by Chromium, preferably Ubuntu 24.04. The preflight checks for 100 GB free and 8 GB RAM. Plan substantially more for checkout, Android dependencies, PGO and linking. Start with four jobs and adjust for the host. Git, Python 3, curl, a working system CA store and permission to run Chromium’s system package installer are needed.

```sh
python3 tools/check_build_host.py "$HOME"
python3 -m tools.browser check
python3 -m tools.browser build "$HOME/inzy-build" --jobs 4
```

The build only uses a new destination. It fetches the exact Chromium commit and depot_tools gitlink, runs gclient with the Android solution, applies the pinned Vanadium subset and project patches, and patches V8 and search data at Chromium’s revisions. It generates the isolated ARM64 profile from Titanium’s Git object, installs build dependencies, runs hooks, GN and autoninja. The final checks look for the uncompressed ruleset, ARM64 libraries, absence of CRX payloads, a valid signature and the expected package. No release signing key is needed. The build uses Chromium’s test signing path.

The original profile can also be inspected independently.

```sh
python3 tools/prepare_upstream.py "$HOME/inzy-upstream"
python3 -m tools.configure_arm64 "$HOME/inzy-upstream"
```

Do not run Titanium’s release script on this tree. Its extension download, external installation exceptions and release signing are separate from Inzy. The Inzy source check uses GitHub mirrors. Full builds additionally need Google source hosts, CIPD, Google Storage, Google downloads and Ubuntu package mirrors. A failed build leaves the checkout for diagnosis. After fixing a compile failure, use the same checkout’s depot_tools and rerun the failing command, or start a clean build in a different directory.

## Android acceptance checks

1. Use a dedicated ARM64 test device with USB debugging authorized. Run `adb install -r "$HOME/inzy-build/src/out/Inzy/apks/ChromePublic.apk"`. Verify Inzy launches separately from other browsers, has an empty extension list and offers no account prompt. Check the address bar position after restarting and after explicitly switching it to the top.
2. Exercise search, bookmarks, tabs, downloads, back navigation, camera and location permission prompts, and private browsing. Check that private cookies and history disappear after closing all private tabs. Confirm HTTPS upgrades, certificate errors and site isolation. Inspect idle and browsing traffic for unexpected uploads.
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
