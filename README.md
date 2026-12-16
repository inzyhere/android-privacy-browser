# Android Privacy Browser

An independent native Chromium browser for Android. Our priorities are a quiet, fast UI and privacy protections that work without add-ons. Chrome Web Store extensions are optional, not the basis of those protections.

The browser (working label: Inzy; final name not chosen) is a work in progress, not a production release. The native Chromium patch base is pinned in `upstream.lock.json`. It is not a WebView wrapper. [Architecture blueprint](docs/inzy-blueprint.md) · [Build #7 checkpoint](docs/indster-checkpoint.md).

## Product scope

- Single top address bar, tabs, bookmarks, downloads and private browsing.
- Built-in ad and tracker blocking with a per-site switch; no sponsored exceptions.
- HTTPS-first navigation and clear per-site permissions; keep Chromium's sandbox and certificate checks intact.
- No account requirement, app ads, analytics, Wallet, Rewards or bundled extras.
- Optional Chrome Web Store extensions with explicit site access and no private-tab access by default.

## First build gate

Run `python3 tools/prepare_upstream.py /path/to/new-checkout` to fetch and verify the exact upstream patch sources without compiling or running upstream scripts. Then run `python3 tools/check_build_host.py .` on the builder. This checks the documented Chromium host minimum, not whether an APK will build. Use a pinned ARM64 test build before changing UI and compare security patch cadence before public distribution. No deployments or releases are set up.

`python3 -m unittest discover -s tests -v`

Upstream: [Titanium Browser](https://github.com/jqssun/android-titanium-browser), based on [Vanadium](https://github.com/GrapheneOS/Vanadium) and [Chromium](https://chromium.googlesource.com/chromium/src/). Keep each upstream notice and review corresponding-source obligations before distributing derived binaries.
