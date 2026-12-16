# Historical build #7 device checkpoint

The [architecture blueprint](inzy-blueprint.md) supersedes the earlier bottom-address-bar plan. Indster was a test label; Inzy is a working label, not an approved final name. This checkpoint records test evidence from the earlier build.

## Known baseline

Private Buildkite #7 at `2756e9856f2c4b56dc72b4c74f7c340b4604fb83` produced a signed ARM64 test APK. The owner reported installation and uBlock Origin Lite working on Android 16 (OPPO CPH2665). This tests one Chrome Web Store extension, not all extensions, restart persistence, private-tab permissions, or built-in blocking.

The build packaged EasyList and EasyPrivacy inputs and retained upstream Titanium screens. It was not a release build of the full Indster product. Continue using the isolated test Android package while a durable release signing/update policy is decided. Preserve Chromium/Vanadium/Titanium license notices and attribution.
