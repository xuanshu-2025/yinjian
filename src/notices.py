# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Offline guide, licence information and explicit personal-use confirmation."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QLabel, QTabWidget, QTextEdit, QMessageBox, QWidget
)

from ui import ROOT, MID, ACCENT, box, button, label

BRAND = "玄枢Ai"
VERSION = "2.0.0"
BRAND_IMAGE = ROOT / "branding" / "xuanshu-ai.png"


def brand_mark(size):
    logo = QLabel()
    logo.setFixedSize(size, size)
    image = QPixmap(str(BRAND_IMAGE)) if BRAND_IMAGE.is_file() else QPixmap()
    if image.isNull():
        image = QPixmap(str(ROOT/"windows"/"icon.png"))
        logo.setAccessibleName("印笺")
    else:
        logo.setAccessibleName(BRAND)
        # Use the symbol's bounding area in the toolbar. The source PNG stays intact.
        if image.width() == image.height() == 1182:
            image = image.copy(218, 226, 724, 724)
    logo.setPixmap(image.scaled(size*3, size*3, Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation))
    logo.setScaledContents(True)
    return logo


def brand_lockup():
    group = QWidget()
    group.setFixedHeight(48)
    row = box(group, gap=9)
    row.addWidget(brand_mark(43))
    wordmark = box(vertical=True)
    wordmark.addWidget(label("印笺", 21, "#17213A", 700))
    if BRAND_IMAGE.is_file():
        wordmark.addWidget(label(BRAND, 12, "#525FC6", 600))
    row.addLayout(wordmark)
    return group


SCOPE = "个人免费 · 禁止商用"
PAGES = (
    ("使用说明","docs/USAGE.md"), ("风险提示","NOTICE.md"), ("使用许可","LICENSE"),
    ("品牌说明","BRANDING.md"), ("第三方组件","THIRD_PARTY_NOTICES.md"),
)


class NoticeDialog(QDialog):
    """Display the same bundled documents at launch and from the toolbar."""
    def __init__(self, parent=None, *, startup=False, tab=0):
        super().__init__(parent)
        self.setWindowTitle("印笺 · 使用说明与个人许可")
        self.setWindowIcon(QIcon(str(ROOT/"windows"/"icon.png")))
        self.startup = startup
        screen = self.screen().availableGeometry()
        self.resize(min(740,screen.width()-30),min(704,screen.height()-64))
        layout = box(self, True, gap=13, pad=(24,20,24,18))
        head = box(gap=12)
        head.addWidget(brand_mark(46))
        titles = box(vertical=True,gap=2)
        titles.addWidget(label(f"印笺   {VERSION}",19,"#192238",600))
        origin = f"{BRAND}   ·   " if BRAND_IMAGE.is_file() else ""
        titles.addWidget(label(origin+"离线印章图片叠加工具",13,MID))
        head.addLayout(titles)
        head.addStretch()
        badge = label(SCOPE,14,ACCENT,600)
        badge.setFixedHeight(34)
        badge.setStyleSheet(badge.styleSheet()+"background:#EFF1FF;padding:6px 12px;border-radius:6px;")
        head.addWidget(badge)
        layout.addLayout(head)
        scope = label("仅限个人非商业自用。公司办公、投标、经营合同和收费代盖均不在许可范围内。\n"
                      "请仅使用获授权的图样。印章可能被复制，本工具不提供身份核验或证书数字签名。",13,"#86430E")
        scope.setWordWrap(True)
        scope.setStyleSheet(scope.styleSheet()+"background:#FFF6E9;padding:10px 13px;border-radius:7px;")
        layout.addWidget(scope)
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
          QTabWidget::pane {border: 1px solid #dfe4ef; border-radius: 7px;}
          QTabBar::tab {padding: 8px 14px; margin-right: 4px; color: #50617d;
                         border-bottom: 2px solid transparent;}
          QTabBar::tab:selected {color:#4854d4; border-bottom-color:#4854d4; font-weight:600;}
          QTextEdit {background: white; border: none; color: #283653; padding: 6px;}
        """)
        for title,name in PAGES:
            page = QTextEdit()
            page.setReadOnly(True)
            page.setAccessibleName(title)
            text = (ROOT/name).read_text(encoding="utf-8-sig")
            if name=="LICENSE":
                page.setPlainText(text)
            elif name=="THIRD_PARTY_NOTICES.md":
                self.components = page
                self.summary = text
                self.selector = QComboBox()
                self.selector.setAccessibleName("组件说明与许可原文")
                self.selector.addItem("组件说明与源码获取方式",None)
                for path in [ROOT/"public"/"LUCIDE-LICENSE.txt", *sorted((ROOT/"licenses").glob("*.txt"))]:
                    self.selector.addItem(path.name,path)
                self.selector.currentIndexChanged.connect(self.show_component)
                panel = QWidget()
                content = box(panel,True,gap=6,pad=(10,10,10,4))
                content.addWidget(self.selector)
                content.addWidget(page,1)
                self.tabs.addTab(panel,title)
                self.show_component()
                continue
            else:
                page.setMarkdown(text)
            page.document().setDocumentMargin(12)
            self.tabs.addTab(page, title)
        self.tabs.setCurrentIndex(tab)
        layout.addWidget(self.tabs,1)
        if startup:
            self.consent = QCheckBox("我已阅读并同意使用许可，知悉风险，确认仅用于本人的非商业事务。")
            layout.addWidget(self.consent)
        footer = box(gap=10)
        footer.addWidget(label("Qt / PySide6 / Shiboken6 采用 LGPLv3，详见第三方组件。",12,MID))
        footer.addStretch()
        if startup:
            self.exit_btn = button(text="退出",kind="outline",slot=self.reject,h=36)
            self.exit_btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.exit_btn.setAutoDefault(False)
            footer.addWidget(self.exit_btn)
        self.proceed = button(text="进入印笺" if startup else "关闭",kind="primary",slot=self.accept,h=36)
        self.proceed.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.proceed.setAutoDefault(False)
        if startup:
            self.proceed.setEnabled(False)
            self.consent.toggled.connect(self.proceed.setEnabled)
        footer.addWidget(self.proceed)
        layout.addLayout(footer)

    def accept(self):
        if not self.startup or self.consent.isChecked():
            super().accept()

    def show_component(self):
        path = self.selector.currentData()
        if path is None:
            self.components.setMarkdown(self.summary)
        else:
            data = path.read_bytes()
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("latin-1")
            self.components.setPlainText(text)
        self.components.document().setDocumentMargin(8)
        self.components.verticalScrollBar().setValue(0)


def confirm_export(parent):
    box = QMessageBox(parent)
    box.setWindowTitle("导出前确认")
    box.setIcon(QMessageBox.Icon.Warning)
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setText("本次仅用于本人非商业事务，且已获用印授权？")
    risk = ("PDF 中可能提取出完整印章，即使只盖了骑缝章。"
            "文件也可能保留原有附件和元数据，已有数字签名可能失效。"
            if parent.doc.pdf is not None else
            "导出的文件会包含印章图像，收件人可能复制或截取。")
    if parent.doc.sample:
        risk = "当前是虚构的演示合同，请勿将带有真实印章的样本对外发送。\n\n"+risk
    box.setInformativeText("禁止商用，包括公司办公、经营合同、投标和收费代盖。\n\n"+risk+
                           "\n\n请保留原件并核对接收范围。图像叠加不提供证书数字签名。")
    go = box.addButton("确认并另存",QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton("取消",QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(cancel)
    box.setEscapeButton(cancel)
    box.exec()
    return box.clickedButton()==go

