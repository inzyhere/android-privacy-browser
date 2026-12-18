# Public launch readiness — Build #12

This review record is for the private development repository. It is not an approval to publish source or the APK.

## Verified

- Private tag `test-build-12` points to `502c428ac0946ff6179125186347994d1694d5f3`, the Buildkite #12 checkout. The release asset, `Inzy-arm64-test.apk`, matches SHA-256 `dbec06d361a11eeff79bc4a6a0fca95e8bcc3f41aa54082ddf2c75a10b8c6191`. Its ARM64 ABI, Android package `com.inzyhere.privacybrowser.testbuild` and test signature passed inspection.
- At `ad1dbb258f870f52e21ccf1172d055eef66cf698`, only README, SVG mockup and three phone screenshots differ from the build source. No patches, dependency pins or build inputs changed.
- The 143 allowlisted paths at that documentation commit were screened for common token and key patterns. The URL credential hit was a dummy value on a reserved example domain in a negative test. The README contains private URLs. This was a limited snapshot scan, not a history-wide or exhaustive secret audit; private history must not be exported.
- The exporter at `tools/export_source.py` is a Git-blob allowlist exporter. It does not export the integrated Chromium tree, generate a shipped dependency inventory, or grant any rights. The mockup and screenshots are deliberately outside this code allowlist.

## Decisions and evidence still required

| Area | Before publication |
| --- | --- |
| Original code and patches | Map copyright ownership and licenses by path or patch, including upstream-derived portions. Adopt terms only for code whose rights and compatibility are confirmed. The current custom draft grants no rights. |
| Vanadium and Titanium | Preserve GPLv2-covered portions and notices. Review the Vanadium Apache, FreeType and WebView exception notes in `licenses/` for the exact pieces in use. A native Chromium APK is not an Android app using Vanadium's WebView API. Do not assume exceptions apply to unrelated code. |
| EasyList/EasyPrivacy and outputs | Identify terms for the pinned inputs and any exceptions; review the network and cosmetic outputs and local classifier data against the chosen terms. The publisher offers GPL-3.0-or-later or CC BY-SA 3.0-or-later for covered repository content; do not assume either choice automatically satisfies all obligations. See [EasyList terms](https://easylist.to/pages/licence.html). |
| Exact binary source | Identify the components actually shipped in the APK from the trusted GN/Android graph, including generated credits, libraries and codecs. Use the exact Chromium, Titanium, Vanadium, depot_tools and filter inputs from `upstream.lock.json`, the build scripts, patches and generation inputs. Verify the disclosure method supplies the required corresponding source for the exact distributed build. A patch bundle plus upstream URLs is not by itself proof. |
| Public repository | Replace README with the [public draft](public-readme-draft.md); review any separately exported visuals, their metadata, attribution and intended audience. Verify the final file manifest, check for private links/credentials, and initialize a fresh repository with no development history. |
| Public APK | Follow [release controls](releases.md). Build #12 is an internal test package, not the production-signed candidate. Confirm clean install and upgrade with the correct signer and version, device behavior, required notices, checksum and corresponding-source availability before publishing the binary. |

No public repository or release was created during this review.
