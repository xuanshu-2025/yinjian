# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Regenerate public/example.pdf with Python, reportlab and fonttools.

Pass an optional path to Noto Sans SC's variable TrueType font.
"""

import sys
from io import BytesIO
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as ReportLabFont
from reportlab.pdfgen.canvas import Canvas


def load_fonts(path):
    font = TTFont(path)
    chars = subset.Subsetter()
    chars.populate(text=Path(__file__).read_text(encoding="utf-8"))
    chars.subset(font)
    for family, weight in [("Regular", 400), ("Bold", 700)]:
        data = BytesIO()
        instantiateVariableFont(font, {"wght": weight}, updateFontNames=True).save(data)
        data.seek(0)
        pdfmetrics.registerFont(ReportLabFont(family, data))


load_fonts(sys.argv[1] if len(sys.argv) > 1 else "C:/Windows/Fonts/NotoSansSC-VF.ttf")
output = Path(__file__).resolve().parents[1] / "public" / "example.pdf"
output.parent.mkdir(exist_ok=True)
pdf = Canvas(str(output), pagesize=A4, pageCompression=1, invariant=1)
pdf.setAuthor("")
pdf.setCreator("")
pdf.setTitle("设计服务合同（示例）")
pdf.setSubject("仅供演示，内容虚构，不用于实际签署")
W, H = A4
L, R = 54, W - 54
INK, BODY, GRAY, RULE = "#181D28", "#2A303A", "#77808F", "#D8DDE5"


def text(x, y, value, size=11.5, font="Regular", color=BODY, align="left", spacing=0):
    width = pdfmetrics.stringWidth(value, font, size) + (len(value) - 1) * spacing
    x -= width * {"left": 0, "center": 0.5, "right": 1}[align]
    assert x + width < R + 1, f"Line too long by {x + width - R:.1f}pt: {value}"
    label = pdf.beginText(x, H - y)
    label.setFont(font, size)
    label.setFillColor(HexColor(color))
    label.setCharSpace(spacing)
    label.textOut(value)
    pdf.drawText(label)


def line(y, start=L, end=R, color=RULE):
    pdf.setLineWidth(0.65)
    pdf.setStrokeColor(HexColor(color))
    pdf.line(start, H - y, end, H - y)


def header(page):
    pdf.setFillColor(HexColor("#EEF0FF"))
    pdf.roundRect(L, H - 59, 78, 26, 4, fill=1, stroke=0)
    text(L + 39, 50.5, "仅供演示", 12.5, "Bold", "#4852C9", "center", 1)
    text(L + 90, 49, "SAMPLE DOCUMENT", 8.5, "Bold", "#69758A", spacing=1.25)
    text(R, 50, "内容虚构，不用于实际签署", 10, color="#596477", align="right")
    line(71)
    line(786)
    text(L, 806, "仅供演示  /  示例合同，无需签署", 9, color=GRAY)
    text(R, 806, f"第 {page} 页  /  共 3 页", 9, color=GRAY, align="right")


def heading(y, title):
    text(L, y, title, 14, "Bold", INK)


def paragraph(y, number, *lines):
    text(L, y, number, 11.5)
    for i, value in enumerate(lines):
        text(L + 30, y + i * 22, value)


header(1)
text(W / 2, 128, "设计服务合同（示例）", 22, "Bold", INK, "center", 1.8)
for y, party, name in [
    (185, "甲方（委托方）", "示例甲方"),
    (216, "乙方（服务方）", "示例乙方"),
]:
    text(L, y, party, 12, "Bold", INK)
    text(L + 101, y, name, 12)
text(L, 261, "甲乙双方本着平等、自愿、诚实信用的原则，就甲方委托乙方提供品牌视觉设计服务")
text(L, 283, "事宜，经友好协商，达成如下约定。")
heading(329, "第一条　服务内容")
paragraph(362, "1.1", "本项目为品牌视觉形象升级设计。乙方根据甲方确认的设计需求，",
          "完成品牌标志、基础视觉规范及应用物料设计。")
paragraph(421, "1.2", "基础视觉规范包括标志组合方式、标准色、辅助色及字体使用规范。应用物料",
          "包括员工名片、信纸和演示文稿模板各一套。")
paragraph(480, "1.3", "本项目不含印刷制作、商标注册及第三方字体采购。如需增加服务内容，双方",
          "应另行书面确认费用及交付日期。")
heading(551, "第二条　服务期限与进度")
paragraph(584, "2.1", "自甲方支付首期款并交齐项目资料之日起，乙方应在 30 个工作日内完成设计",
          "工作。甲方审阅方案及补充资料所用的时间另计。")
paragraph(643, "2.2", "乙方应在前 10 个工作日内提交两套标志设计初稿。甲方选定其中一套后，",
          "乙方在后续 20 个工作日内完成深化设计、应用延展及文件整理。")
paragraph(702, "2.3", "如需调整项目进度，提出调整的一方应及时说明原因，与另一方商定新的交付",
          "日期，并以书面形式确认。")
pdf.showPage()

header(2)
heading(119, "第三条　服务费用与支付方式")
paragraph(152, "3.1", "本项目含税服务费总额为人民币 48,000 元（大写人民币肆万捌仟元整）。",
          "甲方按下列进度向乙方支付设计服务费。")
pdf.setFillColor(HexColor("#F1F3F7"))
pdf.rect(L, H - 232, R - L, 32, fill=1, stroke=0)
for i, row in enumerate([
    ("付款阶段", "付款时间", "付款比例", "金额（元）"),
    ("首期款", "合同生效后 5 个工作日内", "40%", "19,200"),
    ("进度款", "设计方向确认后 5 个工作日内", "30%", "14,400"),
    ("尾款", "项目验收通过后 5 个工作日内", "30%", "14,400"),
]):
    for x, cell, alignment in zip([L + 12, L + 106, R - 132, R - 12], row,
                                  ["left", "left", "center", "right"]):
        text(x, 221 + i * 32, cell, 10.5, "Regular" if i else "Bold", align=alignment)
    line(232 + i * 32)
paragraph(360, "3.2", "乙方按约定向甲方开具等额发票。双方通过书面方式核对收款账户和开票信息，",
          "如有变更，应在付款前通知对方并重新确认。")
heading(429, "第四条　交付与验收")
paragraph(462, "4.1", "乙方应提供标志矢量源文件、透明背景图片、视觉规范手册及可编辑的应用物料",
          "文件，并附文件清单和使用说明。")
paragraph(521, "4.2", "甲方应在收到各阶段成果后 5 个工作日内，按照双方确认的设计需求和文件清单",
          "进行验收，并一次性汇总书面修改意见。")
paragraph(580, "4.3", "乙方提供两轮方案调整。不符合双方已确认标准的部分由乙方负责修正，修正",
          "不计入上述调整次数。")
heading(650, "第五条　双方责任")
paragraph(683, "5.1", "甲方负责提供准确、完整且有权使用的品牌资料，并指定项目联系人。")
paragraph(722, "5.2", "乙方负责安排设计人员，按期汇报进度，妥善保管甲方提供的文件及资料。")
pdf.showPage()

header(3)
heading(119, "第六条　成果归属与保密")
paragraph(152, "6.1", "甲方付清全部服务费用后，双方确认的最终设计成果中可转让的著作财产权归",
          "甲方所有。未采用的设计方案由乙方保留。")
paragraph(211, "6.2", "涉及第三方授权的素材，乙方应事先向甲方说明授权范围和费用，取得甲方书面",
          "同意后方可使用，并随项目成果提供相应授权记录。")
paragraph(270, "6.3", "双方均应对项目中获悉的未公开资料保密。未经对方书面同意，任何一方不得",
          "向第三方披露或用于本项目以外的目的。")
heading(339, "第七条　变更与争议处理")
paragraph(372, "7.1", "任何一方提出变更或提前终止合同，应书面通知对方。双方共同核对已完成的",
          "工作，协商确定费用结算及资料交接方式。")
paragraph(431, "7.2", "双方因履行本合同发生争议时，应先友好协商。协商未果的，任何一方均可向",
          "有管辖权的人民法院提起诉讼。")
heading(500, "演示说明")
text(L, 533, "以上内容均为虚构。下方签署区仅用于预览盖章效果。")
text(L, 555, "请勿填写真实信息或使用真实印章。")
line(595)
for x, party, name in [
    (L, "甲方", "示例甲方"),
    (L + 262, "乙方", "示例乙方"),
]:
    text(x, 626, f"{party}（盖章）", 12, "Bold", INK)
    text(x, 653, name)
    text(x, 700, "授权代表")
    line(702, x + 58, x + 207)
    text(x, 742, "签署日期")
    text(x + 102, 742, "年　　 月　　 日")
pdf.showPage()
pdf.save()
