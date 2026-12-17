"""Compile the standalone Inzy classes against public Android APIs + pinned Media3."""
from hashlib import sha256
import io
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

from tools import browser, page_tools

MEDIA3 = {
    "common": "0b7df5c269540def50c4685c62127e5e552c1ddb70105d93b8f7ca34a8e3e8d2",
    "exoplayer": "7e750d2a26c4221364ef73d9772d23f591b89900886684acdacb4520cd352ece",
    "ui": "fee39edbf615f9432f53af1cc9b20dd5706bfbc5dbd7fe581253a59eedd91482",
    "datasource": "595fb8718de38c9c67e30720af3e62e795b1469ac182d9ee49672287ec912aed",
    "session": "7679f9c19440ffe6bf2e7da43f7dc531040945b973f5d69f3f66be020fe0ac86",
}
GUAVA = "a1f8a4bafe5a77232d333356843e194599b30837574a7f4be1063daaaaab102c"


def fetch(url, digest):
    path = browser.CACHE / digest
    if path.exists():
        data = path.read_bytes()
    else:
        with urlopen(url, timeout=90) as stream:
            data = stream.read()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected dependency digest for {url}")
    if not path.exists():
        path.write_bytes(data)
    return data


def main():
    browser.CACHE.mkdir(parents=True, exist_ok=True)
    sdk = Path(os.environ["ANDROID_HOME"]) / "platforms/android-36/android.jar"
    if not sdk.is_file():
        raise FileNotFoundError(f"Install Android SDK Platform 36 at {sdk}")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        # Remove Java boot classes which conflict with the host JDK's named modules in ECJ.
        android = work / "api.jar"
        with ZipFile(sdk) as source, ZipFile(android, "w") as out:
            for path in source.namelist():
                if path.startswith(("android/", "org/json/", "dalvik/", "org/xmlpull/")):
                    out.writestr(path, source.read(path))
        for name, digest in MEDIA3.items():
            url = ("https://dl.google.com/dl/android/maven2/androidx/media3/"
                   f"media3-{name}/1.2.0/media3-{name}-1.2.0.aar")
            with ZipFile(io.BytesIO(fetch(url, digest))) as archive:
                (work / f"{name}.jar").write_bytes(archive.read("classes.jar"))
        (work / "guava.jar").write_bytes(fetch(
            "https://repo.maven.apache.org/maven2/com/google/guava/guava/"
            "33.4.8-android/guava-33.4.8-android.jar", GUAVA))
        generated = work / "PageTools.java"
        generated.write_text(page_tools.render(browser.filters(browser.CACHE)))
        cp = os.pathsep.join(str(file) for file in sorted(work.glob("*.jar")))
        compiler = ["javac", "--release", "17"]
        if os.getenv("ECJ_JAR"):
            compiler = ["java", "-jar", os.environ["ECJ_JAR"], "-17"]
        files = sorted((browser.ROOT / "android/inzy").glob("*.java"))
        subprocess.run([*compiler, "-proc:none", "-cp", cp, "-d", work, generated, *files], check=True)
        print(f"Compiled {len(files) + 1} Java classes against API 36 and Media3 1.2.0.")


if __name__ == "__main__":
    main()
