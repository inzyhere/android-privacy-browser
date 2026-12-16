# Indster device checkpoint

## Known baseline

Private Buildkite #7 at `2756e9856f2c4b56dc72b4c74f7c340b4604fb83` produced a signed ARM64 test APK. The owner reported installation and uBlock Origin Lite working on Android 16 (OPPO CPH2665). This tests one Chrome Web Store extension, not all extensions, restart persistence, private-tab permissions, or built-in blocking.

The build packaged EasyList and EasyPrivacy inputs and retained upstream Titanium screens. It was not a release build of the full Indster product. Continue using the isolated test Android package while a durable release signing/update policy is decided. Preserve Chromium/Vanadium/Titanium license notices and attribution.

## Next milestones

1. Indster identity and daily browsing: launcher and widget labels, original icon, About page, bottom address bar, and a simple menu with tabs, bookmarks, history, downloads and private mode. Keep one native browser, not a wrapper.
2. Verify native protection with no extension installed: a matched ad/tracker request blocks by default; normal traffic is unaffected; a per-site exception affects only its site and can be reset. Verify HTTPS-first, HTTP fallback warnings, certificate errors, and clear permission controls without weakening Chromium's sandbox. No ads, account gate, analytics or bundles.
3. Verify extension permission prompts, behavior after restart, and private-tab access disabled by default. Keep Chrome Web Store page protection.
4. Add a download quality picker for supported non-DRM media. No decryption or access-control bypass. Keep the downloader out of the main browsing UI until it applies.

Use a single meaningful private ARM64 candidate per milestone; do not rebuild just because a download copy has the wrong hash. Verify APK signature, package, labels, ABI and checksums first, then distinguish runtime results from source checks. Do not publish until build provenance, upstream notices, and ongoing Chromium security updates are addressed.
