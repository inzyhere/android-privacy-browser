# ARM64 test build checkpoint

Generate the GN profile from a checkout verified by `tools/prepare_upstream.py`:

```sh
python3 -m tools.configure_arm64 /path/to/pinned-titanium > /path/to/test-args.gn
```

The profile retains Chromium's Android extension-capable configuration and replaces only the ABI and package identifier. The isolated test package is intended to coexist with upstream Titanium; Android package and signature verification are still required. This step does not run GN, sign a binary, or build an APK.

Before a test APK, review upstream build patches for bundled extras and security exceptions. In particular, the pinned build bundles a companion extension and includes a related extension safety-check exception. The independent browser must not preload that companion or carry forward that exception. Preserve the normal user-installed extension flow.

Next: prepare a clean Chromium patch application, disable that bundled component without weakening normal extension checks, then run the ARM64-only APK target on a Linux host that passes preflight. No paid runner or release pipeline is configured.
