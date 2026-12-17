"""Compile selected patched Chromium functions against small host fixtures."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from tools.search_policy import FILE


def extract(source, signature):
    # Require the full function signature and a closing brace at namespace scope.
    start = source.index("\n" + signature) + 1
    return source[start:source.index("\n}", start) + 2]


def check(src):
    search = (src / FILE).read_text()
    blink = src / "third_party/blink/renderer"
    hardware = (blink / "core/frame/navigator_concurrent_hardware.cc").read_text()
    webgl = (blink / "modules/webgl/webgl_debug_renderer_info.cc").read_text()
    bodies = [
        extract(search, "std::unique_ptr<TemplateURLData> FindPrepopulatedEngineInternal("),
        extract(search, "std::unique_ptr<TemplateURLData> GetPrepopulatedFallbackSearch("),
        extract(hardware, "unsigned NavigatorConcurrentHardware::hardwareConcurrency() const {"),
        extract(webgl, "bool WebGLDebugRendererInfo::Supported("),
    ]
    fixture = Path(__file__).with_name("native_fixture.cc").read_text()
    with TemporaryDirectory() as tmp:
        binary = Path(tmp) / "check"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Werror", "-x", "c++", "-", "-o", binary],
                       input=fixture.replace("// INSERT FUNCTIONS", "\n".join(bodies)),
                       text=True, check=True)
        subprocess.run([binary], check=True, timeout=10)
    print("Native fixture passed: regional fallback, processor count and WebGL renderer privacy")
