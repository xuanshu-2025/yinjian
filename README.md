<p align="center">
  <a href="https://github.com/xuanshu-2025/yinjian/releases/latest/download/Yinjian-Windows-x64.exe"><img src="docs/download-windows.svg" width="480" alt="下载印笺最新版 EXE · Windows 64 位"></a>
</p>
<p align="center">
  <a href="https://github.com/xuanshu-2025/yinjian/releases/latest/download/Yinjian-Windows-x64.exe">EXE 直链</a> &nbsp;·&nbsp; <a href="https://github.com/xuanshu-2025/yinjian/releases/latest">版本与校验值</a> &nbsp;·&nbsp; <a href="https://github.com/xuanshu-2025/yinjian/releases">历史版本</a>
</p>

<h1 align="center"><sup><img src="branding/xuanshu-ai.png" width="56" align="middle" alt="玄枢Ai"></sup> 印笺</h1>
<p align="center">
  <strong>玄枢Ai · 本地 PDF 与图片盖章工具</strong><br>
  免安装，支持连续盖章和多页骑缝章
</p>

<p align="center">
  <a href="docs/USAGE.md">操作手册</a> · <a href="docs/example-output.pdf">骑缝示例</a> · <a href="NOTICE.md">风险提示</a> · <a href="LICENSE">许可</a>
</p>

> **个人免费，禁止商用。** 仅限本人非商业事务。公司内部办公、经营合同、投标、财务处理和为他人代盖均不在许可范围内。请先核实用印授权。

![印笺界面，展示多页 PDF 预览、三类印鉴和印章调节工具](docs/preview.png)

## 第一次使用

下载后双击 EXE，阅读并确认用途即可进入。无需安装 Python、浏览器或插件。文件和印章在本机处理，程序不上传文件，也不保存用途确认记录。

| 操作 | 使用方法 |
| --- | --- |
| 打开文件 | 先用内置示例练习，再将 PDF 或单张图片拖到中央。滚到页底继续向下即可翻页。 |
| 选择印章 | 临时使用可将图样拖到右侧。印鉴库可分别保存公章、法人章和财务章，默认宽度依次为 40、20、38 毫米。 |
| 连续盖章 | 在空白处移动鼠标查看预览，单击落章。**右键**停止，按 **V** 恢复。 |
| 调整印章 | 拖动章体移动，拖动右下角缩放，拖动顶部旋转。点右上角的 × 删除，**Ctrl+Z** 撤销。 |
| 加盖骑缝章 | 设置页码范围、纸边和上下位置，点击一次按钮加盖一组，完成后自动回到手动盖章。 |
| 导出副本 | 按 **Ctrl+S** 核对用途和权限后另存。随时按 **F1** 查看完整使用说明。 |

## 用印与隐私

- **妥善保管章图。** 即使仅加盖骑缝章，PDF 中也可能提取出完整印章。请保留原件，避免上传真实合同、印章或签名到公共仓库。
- **核实签署要求。** 本工具只叠加图像，不核验身份、印章真伪或代理权限，不提供证书数字签名和防篡改验证。修改已签名文件可能使原签名失效。
- **换机前保留原图。** 印鉴库由 Windows 当前账户保护，保存在 `%LOCALAPPDATA%\Yinjian\seals`。复制 EXE 不会转移印鉴库。详见[数据与安全](SECURITY.md)。

<details>
<summary><strong>开发者指南 · 从源码运行、测试与构建</strong></summary>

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

构建生成 `交付/印笺.exe` 和内容相同的 `交付/Yinjian-Windows-x64.exe`。正式版请将后者作为 Release 附件上传，首页按钮会自动指向标为 Latest 的版本。自检仅使用临时印鉴库和演示图样，验证三类印章的保存、切换、骑缝章和 PDF 导出。退出码 0 表示通过。详见[发布核对表](docs/RELEASE.md)。

- `src/main.py` 协调文件、编辑历史和导出。`src/preview.py` 与 `src/model.py` 共用显示方向的页面坐标。PDF 使用点，图片使用校正方向后的像素。
- `src/pdf_export.py` 使用 pypdf 在原 PDF 上叠加图像并裁切，预览使用 pypdfium2 和 PDFium。`src/image_io.py` 使用 Pillow 处理图像。图片转 PDF 优先采用原图有效且一致的横纵 DPI，否则按 96 ppi 换算。
- `public/` 已有演示资源。需要重建时可运行 `scripts/make-sample.py` 和 `scripts/make-seal.py`，传入 Noto Sans SC 可变字体路径。重建合同另需 reportlab 5.0.1 和 fonttools 4.63.0。图标由 `windows/make_icon.py` 生成。

</details>

## 版本与权利

本项目自有代码按[个人非商业使用许可](LICENSE)公开源码。禁止商用的限制不符合 [OSI 开源定义第 6 条](https://opensource.org/osd)，请勿宣传为允许自由商用的开源项目。新许可只适用于由权利人按本许可发布的自有部分。对已依照 AGPL 等其他许可合法获得的旧版本，原有授权继续按其条款处理。

[第三方组件](THIRD_PARTY_NOTICES.md)各自保留原许可。Qt、PySide6 和 Shiboken6 按 LGPLv3 使用，用户可替换、调试和重新链接相关库。重新打包时请将应用源码与匹配的库源码一并提供，具体步骤见[发布核对表](docs/RELEASE.md)。

“玄枢Ai”及其图形标识用于说明来源，品牌权利单独管理。详见 [BRANDING.md](BRANDING.md)。代码许可不能代替对品牌、印章或用户文件的授权。提交问题前请先阅读[安全说明](SECURITY.md)。
