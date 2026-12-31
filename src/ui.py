# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Shared native Qt controls and colors."""
import json
import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt, QSize, QRectF, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor, QFont
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QSpinBox, QSlider,
    QSizePolicy, QVBoxLayout, QWidget, QAbstractSpinBox
)

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
PUBLIC = ROOT/"public"
ICONS = json.loads((PUBLIC/"icons.json").read_text(encoding="utf-8"))
ACCENT, INK, MID, MUTED = "#4C56D9", "#192238", "#47546B", "#77849B"
LINE, TINT, WHITE = "#E4E8F0", "#EEF0FF", "#FFFFFF"
C = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
POINT = Qt.CursorShape.PointingHandCursor
NOFOCUS = Qt.FocusPolicy.NoFocus

STYLE = """
QWidget { font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"; color: #192238; font-size: 14px; }
QMainWindow, QDialog {background: #ffffff;}
QLabel {background:transparent; border:none; }
QPushButton { background: transparent; border: none; border-radius: 7px; color:#45536a; padding:0 6px; }
QPushButton:hover {background:#f2f4fa; color:#313f55;}
QPushButton:pressed {background:#e8ebf6;}
QPushButton:disabled {color:#bcc4d3;}
QPushButton[kind="outline"] { border:1px solid #dce1eb; padding:0 16px; font-weight:500; background:white; color:#313e55; }
QPushButton[kind="outline"]:hover { border-color:#A5AFF8; background:#F7F8FF; color:#4751C7; }
QPushButton[kind="primary"] { background:#4C56D9; color:white; border:1px solid #434fce; padding:0 18px; font-weight:600; }
QPushButton[kind="primary"]:hover { background:#404ac9; }
QPushButton[kind="primary"]:pressed { background:#343fc2; }
QPushButton[kind="primary"]:disabled {color:white;background:#adb3eb; border-color:#adb3eb;}
QPushButton[kind="link"] { color:#4C56D9; font-weight:600; font-size:13px; padding:0 4px;}
QPushButton[kind="link"]:hover {background:#f1f3ff;}
QPushButton[kind="danger"] { color:#d9444c; font-size:13px;}
QPushButton[kind="danger"]:hover {background:#fff0f0;}
QPushButton[kind="quiet"] { color:#78859C; font-size:13px; }
QPushButton:checked { background:#ebeeff; color:#4751CD; font-weight:600; }
QFrame#segments {background:#F1F3F8; border-radius:9px;}
QFrame#segments QPushButton { font-size:14px; color:#64718a; padding:0; border-radius:7px; }
QFrame#segments QPushButton:checked { background:white; color:#4852D1; font-weight:600; border:1px solid #DFE3EE; }
QFrame#segments QPushButton:hover:!checked {background:#e7ebf4;}
QLineEdit, QSpinBox { padding:0 5px; border:1px solid #dfe4ee; border-radius:6px; background:#fafbfe; color:#273249; font:14px "Segoe UI"; }
QLineEdit:focus, QSpinBox:focus {border-color:#939df6;background:white;}
QSlider::groove:horizontal { height:5px; background:#E7EAF2; border-radius:2px; }
QSlider::sub-page:horizontal {background:#5965E7; border-radius:2px;}
QSlider::handle:horizontal {width:12px; height:12px; margin:-6px 0; border-radius:8px; background:white; border:2px solid #5360e4;}
QSlider::handle:horizontal:hover { border-color:#343ecd; }
QScrollArea { background:white; border:none; }
QScrollBar:vertical { background:transparent; width:9px; margin:0; }
QScrollBar:horizontal { background:transparent; height:9px; margin:0; }
QScrollBar::handle {background:#c7cdda;border-radius:4px; min-width:32px; min-height:32px;}
QScrollBar::handle:hover{background:#a6b0c5;}
QScrollBar::add-line, QScrollBar::sub-line {width:0;height:0; background:none; border:none;}
QScrollBar::add-page, QScrollBar::sub-page {background:transparent;}
QToolTip {color:white; background:#24304a; padding:5px 8px; border:none;}
QMenu { border:1px solid #d9e0ec; padding:5px; background:white; }
QMenu::item{padding:7px 20px;border-radius:5px;}
QMenu::item:selected{background:#edf0ff;color:#4c56d9;}
"""


def font(size=14, bold=False, digits=False):
    f = QFont("Segoe UI" if digits else "Microsoft YaHei UI")
    f.setPixelSize(size)
    if bold:
        f.setWeight(QFont.Weight.DemiBold)
    return f


@lru_cache(maxsize=256)
def pic(name, tint=MID, size=18):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
           f'viewBox="0 0 24 24" fill="none" stroke="{tint}" stroke-width="1.8" '
           f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')
    px = QPixmap(3*size, 3*size)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    px.setDevicePixelRatio(3)
    return px


def ico(name, tint=MID, size=18):
    result = QIcon(pic(name, tint, size))
    result.addPixmap(pic(name, "#bdc5d5", size), QIcon.Mode.Disabled)
    result.addPixmap(pic(name, ACCENT, size), QIcon.Mode.Normal, QIcon.State.On)
    return result


def box(parent=None, vertical=False, gap=0, pad=(0,0,0,0)):
    lay = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    lay.setSpacing(gap)
    lay.setContentsMargins(*pad)
    return lay


def label(txt, size=14, color=INK, weight=400):
    w = QLabel(txt)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setStyleSheet(f"color:{color};font-size:{size}px;font-weight:{weight};")
    return w


def glyph(name, color=MID, size=18):
    w = QLabel()
    w.setFixedSize(size, size)
    w.setPixmap(pic(name, color, size))
    return w


def line(vertical=False, length=None):
    w = QFrame()
    w.setStyleSheet(f"background:{LINE};border:none")
    if vertical:
        w.setFixedWidth(1)
        if length:
            w.setFixedHeight(length)
    else:
        w.setFixedHeight(1)
    return w


def button(image="", text="", tip="", kind="", slot=None, size=18, h=34, tint=None):
    w = QPushButton((" " if image and text else "") + text)
    w.setFixedHeight(h)
    w.setFocusPolicy(NOFOCUS)
    w.setProperty("kind", kind)
    if not text:
        w.setFixedWidth(h)
    if image:
        tone = tint or {"primary":WHITE, "link":ACCENT, "danger":"#d9444c", "quiet":MUTED}.get(kind, MID)
        w.setIcon(ico(image, tone, size))
        w.setIconSize(QSize(size, size))
    w.setCursor(POINT)
    if tip:
        w.setToolTip(tip)
    w.setAccessibleName(text or tip)
    if slot:
        w.clicked.connect(slot)
    return w


def segments(entries, handler, h=44):
    wrap = QFrame()
    wrap.setObjectName("segments")
    wrap.setFixedHeight(h)
    lay = box(wrap, gap=2, pad=(4,4,4,4))
    items = []
    for i, (title, icon) in enumerate(entries):
        b = button(icon, title, h=h-8, size=17, tint="#64718a")
        b.setCheckable(True)
        b.setAutoExclusive(True)
        b.setChecked(i==0)
        b.clicked.connect(lambda _, index=i: handler(index))
        lay.addWidget(b, 1)
        items.append(b)
    return wrap, items


class Number(QSpinBox):
    def __init__(self, lo=1, hi=100, suffix="", width=72, height=30):
        super().__init__()
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.setRange(lo, hi)
        self.setAlignment(C)
        self.setFixedSize(width, height)
        self.setKeyboardTracking(False)
        self.setSuffix(suffix)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # Qt 6.11's stylesheet geometry reserves button space even with NoButtons.
        self.lineEdit().setGeometry(self.rect().adjusted(2, 1, -2, -1))

    def wheelEvent(self, e):
        e.ignore()


class Track(QSlider):
    def mousePressEvent(self, e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self._at(e.position().x())
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.isSliderDown():
            self._at(e.position().x())

    def mouseReleaseEvent(self, e):
        self.setSliderDown(False)

    def _at(self, x):
        self.setValue(round(self.minimum() + (x-8) / max(1, self.width()-16)
                            * (self.maximum()-self.minimum())))

    def wheelEvent(self, e):
        e.ignore()


class Param(QWidget):
    changed = Signal(int)
    finished = Signal()

    def __init__(self, title, lo, hi, suffix, value):
        super().__init__()
        layout = box(self, True, 4)
        row = box()
        row.addWidget(label(title, 14, MID, 500))
        row.addStretch()
        self.field = Number(lo, hi, suffix, 78, 29)
        row.addWidget(self.field)
        self.slider = Track(Qt.Orientation.Horizontal)
        self.slider.setCursor(POINT)
        self.slider.setRange(lo,hi)
        self.slider.setFixedHeight(20)
        layout.addLayout(row)
        layout.addWidget(self.slider)
        self.field.valueChanged.connect(self.slider.setValue)
        self.slider.valueChanged.connect(self.field.setValue)
        self.slider.valueChanged.connect(self.changed)
        self.slider.sliderReleased.connect(self.finished)
        self.field.editingFinished.connect(self.finished)
        self.set(value)

    def set(self, value):
        self.field.setValue(round(value))

    def value(self):
        return self.field.value()

    def bounds(self, lo, hi, suffix):
        self.field.setSuffix(suffix)
        self.field.setRange(lo, hi)
        self.slider.setRange(lo, hi)


class Toggle(QPushButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setCursor(POINT)
        self.setFixedSize(34,20)
        self.setAccessibleName("去除白底")

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT if self.isChecked() else "#C6CDDA"))
        p.drawRoundedRect(QRectF(0,0,34,20),10,10)
        p.setBrush(QColor(WHITE))
        p.drawEllipse(QRectF(17 if self.isChecked() else 3,3,14,14))
        p.end()
