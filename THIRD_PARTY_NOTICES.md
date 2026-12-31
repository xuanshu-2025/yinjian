# 第三方组件与许可

本清单记录当前 Windows 构建环境、演示素材和工具的来源。各组件保留原有版权和许可。以下说明不替代许可原文，也不决定本项目自有代码或品牌的授权范围。仅发布本项目源码、让用户自行安装依赖，与直接分发内含运行库的 EXE 所涉及的材料不同。

## 运行时

| 组件与源码 | 版权与许可证 | 本地原文 |
| --- | --- | --- |
| [CPython 3.13.14](https://www.python.org/downloads/release/python-31314/) | Python Software Foundation 及历代权利人。PSF License Agreement 和发行版所附其他条款，含 Windows 二进制附加条件。 | [Windows 发行许可及附录](licenses/CPython-3.13.14.txt) |
| [pypdf 7.4.2](https://pypi.org/project/pypdf/7.4.2/) | Mathieu Fenniak、Ashish Kulkarni、Steve Witham 等。BSD-3-Clause。用于页面几何和 PDF 写入。 | [许可原文](licenses/pypdf-7.4.2.txt) |
| [pypdfium2 5.12.1](https://pypi.org/project/pypdfium2/5.12.1/) | © 2026 geisserml <geisserml@gmail.com>。Python 绑定可按 BSD-3-Clause 或 Apache-2.0 使用，文档及示例另用 CC BY 4.0。 | [BSD](licenses/pypdfium2-5.12.1-BSD-3-Clause.txt) · [Apache](licenses/pypdfium2-5.12.1-Apache-2.0.txt) · [CC BY](licenses/pypdfium2-5.12.1-CC-BY-4.0.txt) |
| [PDFium 152.0.7947.0](https://pdfium.googlesource.com/pdfium/) | Copyright 2014 The PDFium Authors。BSD 三条款及依赖的各自条款，用于本地渲染 PDF。 | [许可](licenses/PDFium-152.0.7947.0-pdfium.txt) · [二进制构建](licenses/PDFium-152.0.7947.0-pdfium-binaries.txt) |
| [PySide6-Essentials 和 shiboken6 6.11.3](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.11.3-src/) | The Qt Company Ltd. 及其他贡献者。两份发行元数据均列出 LGPL-3.0-only、GPL-2.0-only 或 GPL-3.0-only。 | [LGPLv3](licenses/LGPL-3.0.txt) · [GPLv3](licenses/GPL-3.0.txt) · [GPLv2](licenses/GPL-2.0.txt) |
| [Qt 6.11.3](https://download.qt.io/archive/qt/6.11/6.11.3/single/) | The Qt Company Ltd. 及其他权利人。许可随模块、插件和第三方代码而异，另有商业许可选项。 | [LGPLv3](licenses/LGPL-3.0.txt) · [GPLv3](licenses/GPL-3.0.txt) · [模块索引](https://doc.qt.io/qt-6.11/licenses-used-in-qt.html) |
| [Pillow 12.3.0](https://pypi.org/project/pillow/12.3.0/#files) | Secret Labs AB、Fredrik Lundh、Jeffrey “Alex” Clark 及贡献者。MIT-CMU，所附图像编解码库等有各自条款。 | [Pillow 及所附第三方声明](licenses/Pillow-12.3.0.txt) |

### PDF 渲染和图像组件

本版本的 Python 绑定使用 BSD-3-Clause 选项。保留发行包原有文本和上述实际作者署名。PDFium 的附带组件包括 abseil、AGG、fast_float、FreeType、ICU、Little CMS、libjpeg-turbo、OpenJPEG、libpng、libtiff、LLVM libc、simdutf 和 zlib。版权和完整许可按组件列入 licenses/PDFium-152.0.7947.0-*.txt，均可从本页顶部下拉框选择。PDFium 使用了 [The FreeType Project](https://www.freetype.org/) 的软件，版权归项目贡献者所有。

This software is based in part on the work of the Independent JPEG Group.

### Qt 与 Python 绑定

**本程序使用 Qt、PySide6 和 Shiboken6 6.11.3，按 LGPLv3 使用相关库。** Copyright The Qt Company Ltd. 及其他贡献者。请参阅 [LGPLv3](licenses/LGPL-3.0.txt)、[GPLv3](licenses/GPL-3.0.txt) 和 [Qt 所附第三方声明](licenses/Qt-6.11.3-attributions.txt)。另附的 Qt 商业授权选项说明来自原始安装包，本项目没有据此声明已购买商业授权。

本程序动态使用 Qt Core、Gui、Network、Svg、Widgets 及相关插件。个人用途限制只适用于本项目自有部分，不限制用户依 LGPL 修改或替换库、为调试这些修改进行逆向工程、重建并运行使用兼容库的版本。

**对应源码和重建方法**

1. 请从同一版本发布页取得「印笺-2.0.0-GitHub源码.zip」及「印笺-2.0.0-Qt依赖源码.zip」。前者含应用源码和构建配置，后者含未修改的 qtbase、qtimageformats、qtsvg、qttranslations 和 pyside-setup 6.11.3 源码、官方来源及 SHA-256 清单。另见 [Qt 模块源码](https://download.qt.io/official_releases/qt/6.11/6.11.3/submodules/) 和 [Qt for Python 源码](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.11.3-src/)。
2. 在空目录解压应用源码，依照 README 建立独立 Python 环境。按各模块随附说明构建修改后的兼容版本。将匹配的 Shiboken6 和 PySide6-Essentials 轮包安装进该环境，或将其中对应 Qt DLL 和插件换成接口兼容的修改版，保留目录结构。请勿修改系统库。
3. 用该环境运行 python src/main.py 可直接验证。执行 python windows/build.py 可重新打包，再执行生成的 EXE 并传入 --self-test。程序不校验 Qt 库的厂商签名或固定摘要。使用独立源码目录可避免本机已有的 .build-deps 覆盖替换库。勿将修改版冒充原版发布。

## 图标和演示素材

- [Lucide 0.562.0](https://github.com/lucide-icons/lucide/tree/0.562.0) 用于 [界面图标数据](public/icons.json)。Lucide Contributors © 2025，ISC 许可。源自 Feather 的部分由 Cole Bemis © 2013–2023 持有版权，适用 MIT 许可。复制、打包或分发这些图标时保留[版权及许可全文](public/LUCIDE-LICENSE.txt)。
- [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) 2.04 用于演示 PDF 中嵌入的字形子集及演示印记中的文字。© 2014–2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'. 字体软件适用 [SIL Open Font License 1.1](licenses/OFL-1.1-NotoSansSC.txt)。字体文件与使用字体生成的文档或图片有不同的分发条件，见 [OFL 常见问题](https://openfontlicense.org/ofl-faq/)。

## 构建和素材生成工具

| 工具与源码 | 版权及用途 | 本地原文 |
| --- | --- | --- |
| [PyInstaller 6.22.3](https://pypi.org/project/pyinstaller/6.22.3/#files) | PyInstaller Development Team、Giovanni Bajo、McMillan Enterprises, Inc. 等。GPLv2 或后续版本，含引导程序例外，部分文件采用 Apache 2.0。例外不免除所打包依赖的许可义务。 | [许可及例外](licenses/PyInstaller-6.22.3.txt) · [上游说明](https://pyinstaller.org/en/stable/license.html) |
| [ReportLab 5.0.1](https://pypi.org/project/reportlab/5.0.1/#files) | ReportLab Inc. © 2000–2024。用于生成演示 PDF。 | [BSD 三条款](licenses/ReportLab-5.0.1.txt) |
| [fontTools 4.63.0](https://pypi.org/project/fonttools/4.63.0/#files) | Just van Rossum © 2017。用于生成演示字体子集。 | [MIT](licenses/fontTools-4.63.0.txt) |

另附 [fontTools 外部代码声明](licenses/fontTools-4.63.0-external.txt) 和 [PyInstaller 社区钩子声明](licenses/pyinstaller-hooks-contrib-2026.9.txt)。本工具采用 Python 发行版附带的运行库，Windows 运行库、OpenSSL、图像解码器等分别适用各自条款。相关版权和许可原文见所附 CPython、Pillow 和组件声明。

## 发布与核对

软件内的「使用说明 → 第三方组件」可以离线查看上述文本。第三方组件的权利和义务以各自许可为准。发布者须对具体构建重新核对实际包含的组件、版权、对应源码及重新链接方法，并确保所需资料在发布期间可获得。有关许可说明见 [Qt 许可义务](https://www.qt.io/development/open-source-lgpl-obligations)和 [Qt for Python 许可清单](https://doc.qt.io/qtforpython-6.11/licenses.html)。
