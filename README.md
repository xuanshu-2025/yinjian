<img src="branding/xuanshu-ai.png" alt="玄枢Ai" width="92" align="right">

# 印笺

**玄枢Ai · 印笺 2.0.0 · Windows 64 位离线印章图片叠加工具**

## [直接下载印笺 2.0.0 · Windows 64 位 EXE（40.4 MiB）](https://github.com/xuanshu-2025/yinjian/releases/download/v2.0.0/Yinjian-2.0.0-Windows-x64.exe)

下载后双击即可运行，无需安装依赖。若直链未开始下载，请到[版本发布页](https://github.com/xuanshu-2025/yinjian/releases/tag/v2.0.0)的 **Assets** 区域点击 `Yinjian-2.0.0-Windows-x64.exe`。

**个人免费，禁止商用。** 本版本公开自有源码，按[印笺个人非商业使用许可](LICENSE)提供。仅限自然人处理自己的非商业事务。公司内部办公、经营合同、投标、财务处理、为他人代盖或把代码集成进商业产品都不在许可范围内。即便没有单独收费，也请核对实际用途。

可以预览 PDF 和图片，点选位置落章，调整尺寸和角度，按页序加盖骑缝章并另存副本。原生窗口，无需浏览器。文档和印章在本机处理。

[完整操作手册](docs/USAGE.md) · [使用与风险](NOTICE.md) · [使用许可](LICENSE) · [三页骑缝示例](docs/example-output.pdf) · [数据与安全](SECURITY.md) · [品牌权利](BRANDING.md) · [第三方许可](THIRD_PARTY_NOTICES.md)

> **请核实本次用印权限。** 软件不验证印章、身份和代理权限，不提供证书数字签名或防篡改验证。即使只盖骑缝章，也可能提取完整印章。修改已签名文件可能导致原签名失效。请保留原件，勿把真实合同、印章或签名放入公共仓库。

![印笺主窗口，演示文件和虚构图样](docs/preview.png)

## 使用 Windows 版

双击印笺 2.0.0 的 EXE 即可使用，不用安装 Python 或其他依赖。每次启动先阅读使用说明、风险提示和许可，确认个人非商业用途后才能进入。未确认时可直接退出。程序不联网核查用途，也不保存确认记录。

1. 先在三页示例上练习，再把自己的 PDF 或单张图片拖到中央。
2. 将有权使用的图样拖到右侧预览区，或点选印鉴库的公章、法人章、财务章。默认宽度依次为 40、20、38 毫米。保存和使用章图需分别取得授权。
3. 单击空白处连续盖章，右键停止。点击已盖的章可移动、缩放、旋转，点右上角 × 删除。在页底继续滚动可翻页。
4. 在多页 PDF 中点击「加盖骑缝章」一次只生成一组，随后恢复手动盖章。
5. Ctrl+S 导出前再次核对使用范围、用印授权及保密风险。按 F1 或点击「使用说明」可随时查阅完整手册及许可原文。

印鉴库由 Windows 当前账户保护，位置为 %LOCALAPPDATA%\Yinjian\seals。复制 EXE 不会带走印鉴库。请保管原图并使用独立账户，详情见[数据与安全](SECURITY.md)。

## 从源码运行

推荐 Windows 64 位和 Python 3.13。在干净目录解压本版本应用源码，然后在项目根目录创建独立环境。首次安装依赖需要可用的软件包源，软件运行时无需联网。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src/main.py
```

## 测试和构建

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe windows/build.py
.\交付\印笺.exe --self-test
```

构建结果位于 `交付/印笺.exe`。自检使用独立临时目录和演示图样，验证三类印章的保存、读取和切换，再放置骑缝章并重新打开导出的 PDF。自检不读取用户印鉴库。退出码 0 表示通过。发布准备见[发布核对表](docs/RELEASE.md)。

- `src/main.py` 协调文件、编辑历史和导出。`src/preview.py` 与 `src/model.py` 共用显示方向的页面坐标。PDF 使用点，图片使用校正方向后的像素。
- `src/pdf_export.py` 使用 pypdf 在原 PDF 上叠加图像并裁切，预览使用 pypdfium2 和 PDFium。`src/image_io.py` 使用 Pillow 处理图像。图片转 PDF 优先采用原图有效且一致的横纵 DPI，否则按 96 ppi 换算。
- `public/` 已有演示资源。需要重建时可运行 `scripts/make-sample.py` 和 `scripts/make-seal.py`，传入 Noto Sans SC 可变字体路径。重建合同另需 reportlab 5.0.1 和 fonttools 4.63.0。图标由 `windows/make_icon.py` 生成。

## 版本与权利

2.0.0 为**源码公开、限制用途**的版本。禁止商用的限制不符合 [OSI 开源定义第 6 条](https://opensource.org/osd)，请勿宣传为允许自由商用的开源项目。新许可只适用于由权利人按本许可发布的自有部分。对已依照 AGPL 等其他许可合法获得的旧版本，原有授权继续按其条款处理。

[第三方组件](THIRD_PARTY_NOTICES.md)各自保留原许可。Qt、PySide6 和 Shiboken6 按 LGPLv3 使用，用户可替换、调试和重新链接相关库。重新打包时请将应用源码与匹配的库源码一并提供，具体步骤见[发布核对表](docs/RELEASE.md)。

“玄枢Ai”及其图形标识用于说明来源，品牌权利单独管理。详见 [BRANDING.md](BRANDING.md)。代码许可不能代替对品牌、印章或用户文件的授权。提交问题前请先阅读[安全说明](SECURITY.md)。
