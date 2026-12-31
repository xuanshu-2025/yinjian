# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Build the standalone Windows application: python windows/build.py."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


WINDOWS = Path(__file__).resolve().parent
ROOT = WINDOWS.parent

# Only these assets may enter the executable. Never collect a whole workspace folder.
ASSETS = (
    "public/example.pdf", "public/example.png", "public/icons.json",
    "public/LUCIDE-LICENSE.txt", "windows/icon.png",
    "NOTICE.md", "docs/USAGE.md", "BRANDING.md", "LICENSE", "THIRD_PARTY_NOTICES.md",
    "licenses/GPL-2.0.txt", "licenses/GPL-3.0.txt", "licenses/LGPL-3.0.txt",
    "licenses/OFL-1.1-NotoSansSC.txt", "licenses/CPython-3.13.14.txt",
    "licenses/Pillow-12.3.0.txt", "licenses/PyInstaller-6.22.3.txt",
    "licenses/ReportLab-5.0.1.txt", "licenses/fontTools-4.63.0.txt",
    "licenses/fontTools-4.63.0-external.txt","licenses/pyinstaller-hooks-contrib-2026.9.txt",
    "licenses/Qt-6.11.3-LicenseRef-Commercial.txt", "licenses/Qt-6.11.3-attributions.txt",
    "licenses/pypdf-7.4.2.txt",
    *(f"licenses/pypdfium2-5.12.1-{name}.txt" for name in ("Apache-2.0","BSD-3-Clause","CC-BY-4.0")),
    *(f"licenses/PDFium-152.0.7947.0-{name}.txt" for name in (
        "abseil","agg23","fast_float","freetype","icu","lcms","libjpeg_turbo.ijg",
        "libjpeg_turbo.md","libopenjpeg","libpng","libtiff","llvm-libc","pdfium-binaries",
        "pdfium","simdutf","zlib",
    )),
)
BRAND = "branding/xuanshu-ai.png"


def resources(root=ROOT):
    for name in ASSETS + ((BRAND,) if (root / BRAND).is_file() else ()):
        path = root / name
        if not path.is_file() or path.resolve() != path.absolute():
            raise ValueError(f"缺少资源或路径被重定向：{name}")
        yield name


def build(entry: Path, dist: Path, work: Path) -> None:
    """Freeze an entry point with the same resources as the desktop application."""
    if not entry.is_file():
        raise FileNotFoundError(entry)
    work.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    deps = ROOT / ".build-deps"
    if deps.is_dir():
        env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(deps), env.get("PYTHONPATH")]))
    env["PYINSTALLER_CONFIG_DIR"] = str(work / "cache")
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    env["YINJIAN_ENTRY"] = str(entry.resolve())
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm",
        "--distpath", str(dist), "--workpath", str(work), str(WINDOWS / "yinjian.spec"),
    ],cwd=ROOT,env=env,check=True)


if __name__ == "__main__":
    dist = ROOT / "交付"
    build(ROOT / "src" / "main.py", dist, ROOT / "build" / "windows")
    # Keep the familiar local name and the version-independent GitHub download.
    shutil.copyfile(dist / "印笺.exe", dist / "Yinjian-Windows-x64.exe")
