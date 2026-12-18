#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
compiler=(javac)
if [[ -n "${ECJ_JAR:-}" ]]; then compiler=(java -jar "$ECJ_JAR" -17); fi
"${compiler[@]}" -d "$out" android/inzy/{BrowserUsage,Navigation,Hls,Backup,MediaFetch,SearchRequest,Transfers}.java tests/java/{BrowserUsageTest,FeatureTest,SearchRequestTest,TransferTest}.java
java -cp "$out" org.chromium.chrome.browser.inzy.BrowserUsageTest
java -cp "$out" org.chromium.chrome.browser.inzy.SearchRequestTest
java -cp "$out" org.chromium.chrome.browser.inzy.FeatureTest
java -cp "$out" org.chromium.chrome.browser.inzy.TransferTest

# Android's JsonReader API has a host equivalent in Gson. Use only in JVM tests.
gson="$HOME/.cache/privacy-browser/gson-2.11.0.jar"
digest=57928d6e5a6edeb2abd3770a8f95ba44dce45f3b23b7a9dc2b309c581552a78b
if [[ ! -f "$gson" ]]; then
  mkdir -p "$(dirname "$gson")"
  curl -fsSL --retry 2 https://repo.maven.apache.org/maven2/com/google/code/gson/gson/2.11.0/gson-2.11.0.jar -o "$out/gson.jar"
  printf '%s  %s\n' "$digest" "$out/gson.jar" | sha256sum -c --status
  cp "$out/gson.jar" "$gson"
fi
printf '%s  %s\n' "$digest" "$gson" | sha256sum -c --status
sed 's/^import android\.util\.Json/import com.google.gson.stream.Json/' android/inzy/ImportData.java > "$out/ImportData.java"
"${compiler[@]}" -cp "$out:$gson" -d "$out" "$out/ImportData.java" tests/java/ImportTest.java
java -cp "$out:$gson" org.chromium.chrome.browser.inzy.ImportTest
