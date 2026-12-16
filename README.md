# Inzy · Android Privacy Browser

<img src="branding/icon-96.png" alt="Inzy compass and shield" width="72">

Inzy is an Android browser project built from Chromium **159.0.8154.58** with Blink, V8, Chromium networking and sandboxing. This repository holds the Android changes, source pins and ARM64 build tooling. The target is Chromium’s native `chrome_public_apk`. No Android System WebView wrapper or bundled companion extension is involved.

**Status** — The patches have been exercised against pinned Chromium and V8 sources. The full dependency sync, search engine patches, GN generation, compilation and Android behavior still need validation. Treat this as test-build source. No release or update service is configured.

## Browser design

- On phones the single address and search bar defaults to the top. The new tab page shows up to eight local top sites in a four-column grid with no logo or second search field. Bookmarks and private tabs are in the overflow menu. Settings → Appearance → Theme supports System, Light, Dark and optional website darkening. Chromium supplies tab management, downloads and site permissions.
- The build converts pinned EasyList and EasyPrivacy inputs into a native Chromium subresource filter. It uses an uncompressed APK asset and a versioned local index. The site menu changes the current origin’s ads permission and reloads the tab. It ignores actions from stale tabs or pages.
- HTTPS-only mode, blocked third-party cookies, reduced language exposure, restricted WebRTC, strict site isolation and DuckDuckGo fallback come from Vanadium. Search suggestions, network prediction, sign-in and default metrics reporting are disabled. No Rewards, sponsored placements, Wallet or advertising SDK is added.
- The Extensions menu uses Chromium’s Web Store and management UI. For eligible extension installs requesting host access, the site access prompt defaults to **On click**. Keep private access off unless explicitly needed. Manifest V3 is the normal path. Legacy Manifest V2 is experimental and disabled by default at `chrome://flags/#inzy-legacy-manifest-v2`. Store availability, API coverage and individual extension compatibility vary.

This filter handles the network rules supported by Chromium’s converter. Cosmetic hiding, scriptlets and Brave’s Rust engine are outside this implementation. First-run indexing is asynchronous. Filter updates require a new build. Privacy defaults reduce exposure but cannot guarantee anonymity, eliminate all ads or prove there is no background traffic.

## Check the source

Run from this repository with Python 3.10+ and Git. The first check downloads partial Chromium and V8 checkouts, Titanium, Vanadium and both lists under `~/.cache/privacy-browser`. Repeated checks reuse verified inputs and apply the patches in a temporary directory.

```sh
python3 -m unittest discover -s tests -v
python3 -m tools.browser check
```

For optional Java syntax checks, install `tools/check-requirements.txt` in a virtual environment and run `python -m tools.browser check --java`. This parses source without resolving Android classes or compiling C++.

## Build the isolated ARM64 APK

Use an x86-64 Ubuntu Chromium builder with sudo available for Chromium’s dependency installer and ample free SSD space. The destination must be new, outside this repository, with an existing parent.

```sh
python3 -m tools.browser build "$HOME/inzy-build" --jobs 4
```

Expected output is `$HOME/inzy-build/src/out/Inzy/apks/ChromePublic.apk` with package `com.inzyhere.privacybrowser.testbuild`. See [builder and device checks](docs/arm64-test-build.md) before use.

## Source and notices

[Chromium](https://chromium.googlesource.com/chromium/src/), [Vanadium](https://github.com/GrapheneOS/Vanadium) and [Titanium](https://github.com/jqssun/android-titanium-browser) are independent upstream projects. The phone adaptations in `patches/01-phone.patch` derive in part from Titanium’s patch script. Titanium and Vanadium patches are GPL-2.0 with the upstream notices and exceptions in [licenses](licenses/). Chromium and its third-party dependencies retain their respective licenses. Filter sources are [EasyList and EasyPrivacy](https://easylist.to/) from the [published list snapshot](https://github.com/easylist/easylist/tree/74ef03e915f73457e99ffb70027d1fb769358956). Review [filter licensing](https://easylist.to/pages/licence.html), all upstream notices, codec rights and corresponding-source obligations before distribution.
