# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Public archive governance and sample regression checks."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from pypdf import PdfReader
from scripts.package_source import ROOT, VERSION, manifest, package
from windows.build import resources


class PublicSource(unittest.TestCase):
    def test_known_resources_only(self):
        names = manifest()
        self.assertIn("LICENSE",names)
        self.assertIn("public/LUCIDE-LICENSE.txt",names)
        self.assertFalse(any(name.endswith((".exe",".zip",".p12",".key",".pem")) for name in names))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in names:
                (folder/name).parent.mkdir(parents=True,exist_ok=True)
                (folder/name).write_bytes((ROOT/name).read_bytes())
            for name in ("public/personal.png","public/sample-private.pdf","key.p12","src/local.py","settings.env",
                         "company.dpapi","public/legal.dpapi","src/finance.dpapi"):
                (folder/name).write_text("not for publication")
                self.assertNotIn(name,set(resources(folder)))
            archive = folder/"archive.zip"
            self.assertEqual(package(archive,folder),len(names))
            with ZipFile(archive) as z:
                self.assertEqual(z.namelist(),[f"yinjian-{VERSION}/"+n for n in names])
                for name in names:
                    self.assertEqual(z.read(f"yinjian-{VERSION}/"+name),(ROOT/name).read_bytes())

    def test_links_and_metadata(self):
        files=set(manifest())
        for name in files:
            if name.endswith(".md"):
                body = (ROOT/name).read_text(encoding="utf-8")
                links = re.findall(r"\]\(([^)]+)\)",body)
                links.extend(re.findall(r'<(?:a|img)\b[^>]*?\s(?:href|src)="([^"]+)"',body))
                for href in links:
                    if "://" not in href and not href.startswith("#"):
                        target=((ROOT/name).parent / href.split("#")[0]).resolve()
                        self.assertIn(target.relative_to(ROOT).as_posix(),files,name)
            if name.endswith(".pdf"):
                doc = PdfReader(ROOT/name)
                self.assertEqual(len(doc.pages),3)
                self.assertEqual(len(doc.attachments),0)
                self.assertFalse(doc.metadata and doc.metadata.author)
                for page in doc.pages:
                    text=page.extract_text()
                    self.assertIn("仅供演示",text)
                    self.assertNotIn("有限公司",text)
                    self.assertNotIn("玄枢Ai",text)
        self.assertEqual(set(p.relative_to(ROOT).as_posix() for p in (ROOT/"licenses").glob("*.txt")),
                         {f for f in files if f.startswith("licenses/")})

    def test_latest_exe_is_the_first_readme_action(self):
        html = (ROOT/"README.md").read_text(encoding="utf-8").strip()
        asset = "Yinjian-Windows-x64.exe"
        url = "https://github.com/xuanshu-2025/yinjian/releases/latest/download/" + asset
        self.assertRegex(html, r'^<p align="center">\s*<a href="' + re.escape(url) +
                         r'">\s*<img src="docs/download-windows\.svg"')
        self.assertGreaterEqual(html.count(url),2)  # Includes a fallback for images disabled.
        self.assertNotIn("/releases/download/v",html)
        for path in ("windows/build.py",".github/workflows/windows-download.yml","docs/RELEASE.md"):
            self.assertIn(path,manifest())
            self.assertIn(asset,(ROOT/path).read_text(encoding="utf-8"))

    def test_personal_licence_and_component_boundary(self):
        tag = "LicenseRef-Yinjian-Personal-1.0"
        text = (ROOT/"LICENSE").read_text(encoding="utf-8")
        for term in (tag,"个人免费","禁止商用","LGPLv3","逆向工程","不追溯"):
            self.assertIn(term,text)
        for name in ("NOTICE.md","README.md","BRANDING.md"):
            self.assertIn("禁止商用",(ROOT/name).read_text(encoding="utf-8"))
        requirements = (ROOT/"requirements.txt").read_text(encoding="utf-8").lower()
        self.assertIn("pypdfium2==",requirements)
        self.assertIn("pypdf==",requirements)
        self.assertNotIn("pymupdf",requirements)
        self.assertIn("licenses/LGPL-3.0.txt",manifest())
        self.assertIn("licenses/GPL-3.0.txt",manifest())
        self.assertIn("docs/USAGE.md",list(resources()))
        self.assertIn("windows/yinjian.spec",manifest())
        for name in manifest():
            if name.endswith((".py",".spec")):
                code = (ROOT/name).read_text(encoding="utf-8")
                self.assertIn(f"SPDX-License-Identifier: {tag}",code.splitlines()[0],name)
                self.assertNotRegex(code,r"(?mi)^\s*(?:import|from)\s+(?:fitz|pymupdf)\b")
        self.assertIn(VERSION,(ROOT/"windows/version.txt").read_text(encoding="utf-8"))


if __name__=="__main__":
    unittest.main()

