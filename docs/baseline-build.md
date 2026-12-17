# ARM64 test build checkpoint

> Historical checkpoint. For the integrated browser, use the [current Buildkite command](arm64-test-build.md#buildkite) and [feature guide](features.md).

Generate the GN profile from a checkout verified by `tools/prepare_upstream.py`:

```sh
python3 -m tools.configure_arm64 /path/to/pinned-titanium > /path/to/test-args.gn
```

The profile retains Chromium's Android extension-capable configuration and replaces only the ABI and package identifier. The isolated test package is intended to coexist with upstream Titanium; Android package and signature verification are still required. This step does not run GN, sign a binary, or build an APK.

To stage build inputs together from the pinned Git objects (ignoring edits to their working copies):

```sh
python3 -m tools.stage_arm64_inputs /path/to/pinned-titanium /path/to/new-build-inputs
```

The new directory contains the isolated `args.gn`, the reviewed `reviewed-patch.sh`, and a manifest recording the commits and hashes for all staged files. The patch script is syntax-checked, not run. This is not an APK: a separate build driver must verify pinned Chromium and toolchain revisions, and apply the staged patch instead of Titanium's original script. Run the host preflight against the Chromium workspace before cloning or compiling Chromium.

The staged `.gclient` retains the upstream dependency configuration and Vanadium subproject patches. It removes the companion extension download and live filter-list downloads. Before compiling, provide checksum-verified filter snapshots at `src/titanium/android_config/filter_lists/filter_lists_easylist.txt`; preserve built-in blocking independently of extensions. The lock identifies Chromium by commit, with the release tag for reference. A future driver must fetch and check out that commit rather than trusting the tag, verify the toolchain and filter data, and use this generated configuration rather than upstream's working copy.

Generate the built-in filter input offline using reviewed snapshots:

```sh
python3 -m tools.assemble_filter_input /path/to/filter-snapshots /path/to/filters.lock.json /path/to/new/filter_lists_easylist.txt
```

The lock maps `antiadblockfilters.txt`, `easylist.txt` and `easyprivacy.txt` to SHA-256 digests of the individual files. Keep the immutable source references and license notices with the approved lock. The tool checks each file before writing, preserves the upstream merge order, and prints the combined digest. It does not download or refresh lists, and the repository does not yet include an approved production snapshot lock. The resulting file is the browser's native filter input, not an extension.

Fetch depot_tools at the recorded commit into a separate new checkout:

```sh
python3 tools/prepare_upstream.py --depot-tools-only /path/to/new-depot-tools
```

The command checks the exact revision without running depot_tools. At build time use the verified checkout and set `DEPOT_TOOLS_UPDATE=0` for all tool invocations so the wrappers do not replace the pinned revision. This pin has not been validated by running a Chromium compile; it does not freeze every bootstrap or DEPS artifact.

### Prepare a workspace in one command

```sh
python3 -m tools.prepare_arm64_workspace /path/to/new-workspace /path/to/filter-snapshots /path/to/filters.lock.json
```

This verifies local filters first, then fetches the pinned Titanium, Vanadium and depot_tools checkouts. It stages the filter input with the reviewed config and records its hash in the same manifest. A failed fetch may leave an incomplete workspace; use a new destination when retrying. Treat the workspace as prepared only when the command succeeds and `inputs/build-inputs.json` exists. Before fetching Chromium and its dependencies or compiling, run the host preflight against the workspace. This command does not install packages, sign, compile, or publish anything.

The workspace also stages `inputs/vanadium-series/`: it selects the pinned top-level patches in filename order, applies the same exclusions and text substitutions as the reviewed Titanium build, and records each patch's digest. The original Vanadium checkout is left unchanged. Staging does not apply the patch series. Once a separate Chromium checkout exists at the pinned commit under `workspace/chromium/src`, apply the series to that clean, detached checkout:


```sh
python3 -m tools.apply_vanadium_series /path/to/workspace
```

This compares every staged patch to the pinned Vanadium Git objects and applies the matching bytes in filename order. It aborts its own patch operation on conflict. It has been tested against a local Git fixture, not against the full Chromium checkout. Dependency sync, the reviewed Titanium patch, and the APK build are separate steps.

On a suitable builder, fetch Chromium and apply the verified series in one step:

```sh
python3 -m tools.bootstrap_chromium /path/to/prepared-workspace
```

This checks host requirements before fetching Chromium, verifies the pinned tool and patch checkouts, and installs only the reviewed gclient configuration after patch application. It assumes a new `chromium/` directory. If bootstrap fails after creating that directory, keep it for logs or retry in a new workspace. Bootstrap does not sync dependencies, execute hooks, run the final Titanium patch script, or generate an APK.

After a successful bootstrap, and on a supported Linux builder with Chromium's documented Android build prerequisites already installed, run:

```sh
python3 -m tools.build_arm64_apk /path/to/prepared-workspace
```

This verifies the checkout and build inputs, syncs dependencies, supplies the reviewed filter data, runs the staged Titanium patch and builds the ARM64 APK target only. It does not run a package manager, sign a release, or publish anything. If a stage fails, preserve the logs and use a fresh workspace for a clean retry. The build command still requires an end-to-end run on a qualifying host before treating its output as installable.
