# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""PyInstaller recipe for the native, offline Windows executable."""
import os
import sys
from pathlib import Path

sys.path.insert(0,str(Path(SPECPATH).parent))
from windows.build import ROOT, WINDOWS, resources

entry = os.environ.get("YINJIAN_ENTRY",str(ROOT/"src"/"main.py"))
a = Analysis(
    [entry], pathex=[str(ROOT/"src")],
    datas=[(str(ROOT/name),str(Path(name).parent)) for name in resources()],
    excludes=[
        "numpy","pandas","pyarrow","matplotlib","scipy","fontTools","lxml",
        "tkinter","PyQt5","PyQt6","PySide2","pymupdf","fitz","reportlab",
        "cryptography","Crypto","Cryptodome","brotli","IPython","pytest",
    ],
)
# The raster QWidget interface never creates an OpenGL surface.
a.binaries = [item for item in a.binaries if Path(item[0]).name.lower()!="opengl32sw.dll"]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,a.scripts,a.binaries,a.datas,[],name="印笺",console=False,upx=False,
    version=str(WINDOWS/"version.txt"),icon=[str(WINDOWS/"icon.ico")],
)
