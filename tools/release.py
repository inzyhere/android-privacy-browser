"""Validate an explicitly approved Android release before promoting its GitHub draft."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from tools.configure_arm64 import RELEASE_PACKAGE


def check(value, message):
    if not value:
        raise ValueError(message)


def reviewed_assets(draft, tag, digest):
    check(re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag), "Invalid version")
    check(re.fullmatch(r"[a-f0-9]{64}", digest), "Invalid signed APK checksum")
    check(draft["tag_name"] == tag and draft["draft"] is True and not draft["prerelease"],
          "Expected an unpublished release for this tag")
    check((draft.get("body") or "").strip(), "Release notes required")
    files = {}
    for asset in draft["assets"]:
        name = asset["name"]
        check(asset["state"] == "uploaded" and asset["size"] > 0, "Incomplete release upload")
        check(name not in files and type(asset["id"]) is int, "Invalid or duplicate asset")
        check(name in {"Inzy-arm64.apk", "SHA256SUMS", "THIRD_PARTY_NOTICES.md"}
              or re.fullmatch(r"Inzy-source[-.a-zA-Z0-9_]*\.(?:zip|tar\.(?:gz|xz|zst))", name),
              "Unexpected release asset")
        files[name] = asset["id"]
    check({"Inzy-arm64.apk", "SHA256SUMS", "THIRD_PARTY_NOTICES.md"} <= files.keys(),
          "Attach the signed APK, checksum and reviewed third-party notices")
    return files


def verify_files(folder, sdk, digest, certificate):
    check(re.fullmatch(r"[a-f0-9]{64}", certificate), "Invalid certificate pin")
    apk = folder / "Inzy-arm64.apk"
    check((folder / "SHA256SUMS").read_bytes() == f"{digest}  Inzy-arm64.apk\n".encode(),
          "Checksum manifest differs from the approved digest")
    sha = hashlib.sha256()
    with apk.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    check(sha.hexdigest() == digest, "Signed APK changed")
    subprocess.run([sdk / "zipalign", "-c", "-P", "16", "4", apk], check=True)
    output = subprocess.check_output(
        [sdk / "apksigner", "verify", "--verbose", "--print-certs", apk], text=True)
    pins = {line.split()[-1] for line in output.splitlines()
            if "Signer" in line and "certificate SHA-256 digest: " in line}
    check(pins == {certificate} and "Number of signers: 1" in output.splitlines(),
          "Unexpected release signer")
    details = subprocess.check_output([sdk / "aapt2", "dump", "badging", apk], text=True)
    check(details.startswith(f"package: name='{RELEASE_PACKAGE}' ")
          and re.findall(r"(?m)^native-code:.*$", details) == ["native-code: 'arm64-v8a'"],
          "Wrong package or ABI")


def main():
    env = os.environ
    check(env["GITHUB_REPOSITORY"] == "inzyhere/inzy-browser", "Public release repository only")
    tag, draft_id = env["VERSION"], env["DRAFT_ID"]
    check(draft_id.isdecimal() and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag), "Invalid release")
    base = "repos/inzyhere/inzy-browser/"
    endpoint = base + "releases/" + draft_id

    def api(path):
        return json.loads(subprocess.check_output(["gh", "api", path]))

    draft = api(endpoint)
    digest = env["SIGNED_SHA256"]
    files = reviewed_assets(draft, tag, digest)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name in ("Inzy-arm64.apk", "SHA256SUMS"):
            with (folder / name).open("xb") as dest:
                subprocess.run(["gh", "api", base + "releases/assets/" + str(files[name]),
                                "-H", "Accept: application/octet-stream"], stdout=dest, check=True)
        verify_files(folder, Path(env["BUILD_TOOLS"]), digest, env["CERT"])
    check(api(base + "commits/" + tag)["sha"] == env["GITHUB_SHA"], "Tag does not match checkout")
    fresh = api(endpoint)
    check(reviewed_assets(fresh, tag, digest) == files and fresh["body"] == draft["body"]
          and fresh["name"] == draft["name"], "Draft changed during review")
    subprocess.run(["gh", "api", "--method", "PATCH", endpoint, "-F", "draft=false",
                    "--jq", ".html_url"], check=True)


if __name__ == "__main__":
    main()
