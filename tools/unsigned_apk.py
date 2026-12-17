"""Rebuild a verified Chromium APK without the builder's test signatures."""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

# JAR/v1 signatures are entries. v2/v3 signatures live outside the entries and
# disappear when a fresh archive is created. Never copy an external v4 .idsig.
SIGNATURE = re.compile(r"META-INF/(?:MANIFEST\.MF|[^/]+\.(?:RSA|DSA|EC|SF)|SIG-[^/]+)", re.I)


def inventory(apk):
    files = {}
    with ZipFile(apk) as archive:
        for entry in archive.infolist():
            if entry.filename in files:
                raise ValueError("Duplicate APK entry")
            digest = sha256()
            with archive.open(entry) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            files[entry.filename] = (entry.compress_type, digest.digest())
    return files


def unsigned(apk: Path, output: Path, sdk: Path, env):
    if output.exists():
        raise FileExistsError(output)
    expected = {k: v for k, v in inventory(apk).items() if not SIGNATURE.fullmatch(k)}
    if "AndroidManifest.xml" not in expected:
        raise ValueError("Missing Android manifest")
    with TemporaryDirectory(dir=output.parent) as tmp:
        raw = Path(tmp) / "payload.zip"
        aligned = Path(tmp) / "unsigned.apk"
        with ZipFile(apk) as source, ZipFile(raw, "w") as target:
            for name in expected:
                entry = source.getinfo(name)
                # Clear obsolete offsets and padding before applying fresh alignment.
                entry.extra = b""
                with source.open(entry) as src, target.open(entry, "w") as dest:
                    shutil.copyfileobj(src, dest, 1024 * 1024)
        subprocess.run([sdk / "zipalign", "-P", "16", "4", raw, aligned], env=env, check=True)
        subprocess.run([sdk / "zipalign", "-c", "-P", "16", "4", aligned], env=env, check=True)
        if inventory(aligned) != expected:
            raise ValueError("Unsigned payload or compression differs from input APK")
        if subprocess.run([sdk / "apksigner", "verify", aligned], env=env,
                          capture_output=True).returncode != 1:
            raise ValueError("Expected an unsigned APK")
        aligned.rename(output)
