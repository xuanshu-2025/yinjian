# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Make a source-only archive from reviewed paths. Never crawl a working tree."""
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from windows.build import resources

VERSION = "2.0.0"
PROJECT = (
    ".gitignore", ".github/ISSUE_TEMPLATE/bug_report.yml", ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/workflows/windows-download.yml",
    "README.md", "SECURITY.md", "requirements.txt",
    "docs/RELEASE.md", "docs/example-output.pdf", "docs/preview.png", "docs/download-windows.svg",
    "scripts/make-sample.py", "scripts/make-seal.py", "scripts/package_source.py",
    "src/main.py", "src/model.py", "src/ui.py", "src/notices.py", "src/layouts.py",
    "src/preview.py", "src/pdf_export.py", "src/image_io.py",
    "src/seal_store.py", "src/seal_library.py",
    "tests/test_seal_store.py", "tests/test_seal_library.py",
    "tests/pdf_checks.py", "tests/test_canvas_motion.py", "tests/test_placement.py",
    "tests/test_desktop.py", "tests/test_image_io.py", "tests/test_pdf_export.py",
    "tests/test_release.py", "windows/build.py", "windows/yinjian.spec", "windows/icon.ico",
    "windows/make_icon.py", "windows/version.txt",
)


def manifest(root=ROOT):
    root = root.resolve()
    names = sorted((*PROJECT, *resources(root)))
    if len(names)!=len(set(names)):
        raise ValueError("源码清单中有重复项")
    for name in names:
        src = root/name
        if not src.is_file() or src.resolve() != src or not src.resolve().is_relative_to(root):
            raise ValueError(f"缺少文件或路径被重定向：{name}")
    return names


def package(destination, root=ROOT):
    files = manifest(root)
    destination.parent.mkdir(exist_ok=True,parents=True)
    prefix = f"yinjian-{VERSION}/"
    with ZipFile(destination,"w",compression=ZIP_DEFLATED,compresslevel=9) as archive:
        for name in files:
            archive.writestr(prefix+name,(root/name).read_bytes())
    with ZipFile(destination) as archive:
        if archive.testzip() or archive.namelist()!=[prefix+n for n in files]:
            raise ValueError("压缩包校验失败")
    return len(files)


if __name__=="__main__":
    out = ROOT/"交付"/f"印笺-{VERSION}-GitHub源码.zip"
    print(f"已收录 {package(out)} 个文件。{out}")

