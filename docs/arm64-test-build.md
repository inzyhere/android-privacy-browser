# ARM64 test build checkpoint

Generate the GN profile from a checkout verified by `tools/prepare_upstream.py`:

```sh
python3 -m tools.configure_arm64 /path/to/pinned-titanium > /path/to/test-args.gn
```

The profile retains Chromium's Android extension-capable configuration and replaces only the ABI and package identifier. The isolated test package is intended to coexist with upstream Titanium; Android package and signature verification are still required. This step does not run GN, sign a binary, or build an APK.

To stage both inputs together from the pinned Git objects (ignoring edits to their working copies):

```sh
python3 -m tools.stage_arm64_inputs /path/to/pinned-titanium /path/to/new-build-inputs
```

The new directory contains the isolated `args.gn`, the reviewed `reviewed-patch.sh`, and a manifest recording the commits and both output hashes. The patch script is syntax-checked, not run. This is not an APK: a separate build driver must verify pinned Chromium and toolchain revisions, and apply the staged patch instead of Titanium's original script. Run the host preflight against the Chromium workspace before cloning or compiling Chromium.
