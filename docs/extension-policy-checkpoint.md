# Extension policy checkpoint

> Historical checkpoint. For the integrated browser, use the [current Buildkite command](arm64-test-build.md#buildkite) and [feature guide](features.md).

`python3 -m tools.prepare_extension_policy /path/to/pinned-titanium/patch.sh`
outputs a reviewed derivative of the upstream patch script. It does not execute
it, modify the checkout, or build an APK. An upstream change fails closed until
reviewed. Preserve the upstream source and notices.

The generated variant excludes commands for bundling the upstream companion
extension and for relaxing extension safeguards. It also leaves legacy and
off-store installation policy to Chromium rather than overriding it. This is
source preparation, not a claim that every remaining upstream modification has
been audited or that Chrome Web Store installs have passed Android testing.

The ARM64 build path must explicitly select this generated script instead of the
upstream default. Before release, verify normal Web Store installation and
permission prompts, and that private tabs do not grant extension access by
default. Test the browser independently from extensions.
