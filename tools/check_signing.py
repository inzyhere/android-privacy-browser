"""Exercise the signing job on a tiny synthetic package with two disposable keys."""
import base64
import hashlib
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
import textwrap
from zipfile import ZipFile

from tools.prepare_upstream import ROOT
from tools.release import verify_files
from tools.unsigned_apk import unsigned


def main():
    home = Path(os.environ["ANDROID_HOME"])
    sdk = Path(subprocess.check_output(
        ["sort", "-V"], input="\n".join(map(str, (home / "build-tools").iterdir())),
        text=True).splitlines()[-1])
    workflow = (ROOT / ".github/workflows/sign.yml").read_text()
    script = textwrap.dedent(workflow.split("      - name: Sign APK and verify")[1]
                             .split("        run: |\n")[1].split("      - uses:")[0])
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        password = secrets.token_hex(16)
        env = dict(PATH=os.environ["PATH"], HOME=tmp, BUILD_TOOLS=str(sdk), KEY_ALIAS="fixture",
                   KEYSTORE_PASS=password, KEY_PASS=password, RUNNER_TEMP=tmp)

        def run(*args):
            return subprocess.check_output(args, cwd=tmp, env=env)

        (root / "candidate").mkdir()
        (root / "AndroidManifest.xml").write_text(
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android" '
            'package="com.inzyhere.privacybrowser" android:versionCode="1" android:versionName="1">'
            '<uses-sdk android:minSdkVersion="29" android:targetSdkVersion="36"/>'
            '<application android:label="Signing test only"/></manifest>')
        run(sdk / "aapt2", "link", "-I", home / "platforms/android-36/android.jar",
            "--manifest", "AndroidManifest.xml", "-o", "test.apk")
        with ZipFile(root / "test.apk", "a") as archive:
            archive.writestr("lib/arm64-v8a/libtest.so", "test")
            archive.writestr("assets/unindexed_ruleset", "rules")
        for name in ("builder", "release"):
            run("keytool", "-genkeypair", "-keystore", name + ".jks", "-storepass:env",
                "KEYSTORE_PASS", "-alias", "fixture", "-keyalg", "RSA", "-keysize", "2048",
                "-validity", "1", "-dname", "CN=Temporary " + name)
        run(sdk / "apksigner", "sign", "--ks", "builder.jks", "--ks-pass", "env:KEYSTORE_PASS",
            "--v1-signing-enabled", "true", "--out", "builder.apk", "test.apk")
        run(sdk / "apksigner", "verify", "builder.apk")
        unsigned(root / "builder.apk", root / "candidate/Inzy-arm64.apk", sdk, env)
        env["KEYSTORE_BASE64"] = base64.b64encode((root / "release.jks").read_bytes()).decode()
        env["CERT"] = hashlib.sha256(run(
            "keytool", "-exportcert", "-alias", "fixture", "-keystore", "release.jks",
            "-storepass:env", "KEYSTORE_PASS")).hexdigest()
        run("bash", "-c", script)
        run("sha256sum", "-c", "SHA256SUMS")
        digest = (root / "SHA256SUMS").read_text().split()[0]
        verify_files(root, sdk, digest, env["CERT"])
        for invalid_hash, invalid_cert in [(digest, "0" * 64), ("0" * 64, env["CERT"])]:
            try:
                verify_files(root, sdk, invalid_hash, invalid_cert)
            except ValueError:
                continue
            raise ValueError("Invalid release passed publication checks")
        (root / "SHA256SUMS").unlink()
        env["CERT"] = "0" * 64
        if subprocess.run(["bash", "-c", script], env=env, cwd=tmp).returncode == 0:
            raise ValueError("Unexpected signing certificate accepted")
        if (root / "SHA256SUMS").exists():
            raise ValueError("Invalid signature reached checksum generation")
        print("Fixture passed: unsigned handoff, alignment, signing, checksum and signer rejection")


if __name__ == "__main__":
    main()
