#!/usr/bin/env bash
# Run only on a trusted Linux Android Chromium worker.
set -euo pipefail
cd "$(dirname "$0")/.."
revision=$(git rev-parse HEAD)
if [[ -n "${BUILDKITE_COMMIT:-}" && "$BUILDKITE_COMMIT" != HEAD && "$BUILDKITE_COMMIT" != "$revision" ]]; then
  echo "Buildkite checkout does not match the requested commit" >&2
  exit 1
fi
root=${INZY_BUILD_ROOT:-${TMPDIR:-/tmp}}
jobs=${INZY_JOBS:-4}
install_deps=${INZY_INSTALL_DEPS:-0}
dep_options=()
case "$install_deps" in
  0) dep_options+=(--deps-installed) ;;
  1) export DEBIAN_FRONTEND=noninteractive ;;
  *) echo "INZY_INSTALL_DEPS must be 0 or 1" >&2; exit 1 ;;
esac
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || { echo "INZY_JOBS must be positive" >&2; exit 1; }

echo "--- Checking source at $revision"
python3 -m unittest discover -s tests -q
python3 tools/check_build_host.py "$root"
work=$(mktemp -d "$root/inzy.XXXXXXXX")
echo "--- Compiling the full ARM64 test browser in $work"
python3 -m tools.browser build "$work/browser" "${dep_options[@]}" --jobs "$jobs"

echo "--- Packaging the verified test APK"
out="artifacts/$revision"
mkdir -p "$out"
cp "$work/browser/src/out/Inzy/apks/ChromePublic.apk" "$out/Inzy-arm64-test.apk"
(
  cd "$out"
  printf '%s\n' "$revision" > SOURCE_COMMIT
  sha256sum Inzy-arm64-test.apk > SHA256SUMS
  sha256sum --check SHA256SUMS
)
if [[ "${BUILDKITE:-false}" == true ]]; then
  buildkite-agent artifact upload "$out/Inzy-arm64-test.apk;$out/SHA256SUMS;$out/SOURCE_COMMIT"
fi
echo "Verified ARM64 artifacts in $out"
