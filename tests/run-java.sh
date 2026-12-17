#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
compiler=(javac)
if [[ -n "${ECJ_JAR:-}" ]]; then compiler=(java -jar "$ECJ_JAR" -17); fi
"${compiler[@]}" -d "$out" android/inzy/{Navigation,Hls,Backup,MediaFetch,Transfers}.java tests/java/{FeatureTest,TransferTest}.java
java -cp "$out" org.chromium.chrome.browser.inzy.FeatureTest
java -cp "$out" org.chromium.chrome.browser.inzy.TransferTest
