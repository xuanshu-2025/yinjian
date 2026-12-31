# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Saved slots are pointers to independent, immutable artwork used by a document."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QDialog, QMessageBox, QSizePolicy, QWidget

from image_io import prepare_seal, seal_source
from model import IDS
from preview import StampCard
from seal_store import SLOTS
from ui import ACCENT, INK, MID, MUTED, Toggle, box, button, glyph, ico, label, segments


def read_seal(path):
    raw = seal_source(path.read_bytes())
    try:
        return raw, True, prepare_seal(raw, True)
    except ValueError:
        return raw, False, prepare_seal(raw, False)


def confirm_change(parent, slot, deleting=False):
    name = SLOTS[slot]
    action = "删除" if deleting else "替换"
    dialog = QMessageBox(parent)
    dialog.setIcon(QMessageBox.Icon.Warning)
    dialog.setWindowTitle(action+"印鉴")
    dialog.setText(f"确定{action}印鉴库中的{name}吗？")
    dialog.setInformativeText("原印鉴将从本机印鉴库移除。已盖的印章和已导出的文件不受影响。")
    yes = dialog.addButton("确认"+action,QMessageBox.ButtonRole.DestructiveRole)
    cancel = dialog.addButton("取消",QMessageBox.ButtonRole.RejectRole)
    dialog.setDefaultButton(cancel)
    dialog.setEscapeButton(cancel)
    dialog.exec()
    return dialog.clickedButton()==yes


class SaveDialog(QDialog):
    """Show the precise image and destination before writing any seal data."""
    def __init__(self, parent, raw, white, slot, occupied):
        super().__init__(parent)
        self.setWindowTitle("印笺 · 保存到印鉴库")
        self.setFixedWidth(418)
        self.raw = raw
        self.occupied = occupied
        self.slot = slot or next((s for s in SLOTS if s not in occupied),"company")
        layout = box(self, True, gap=14, pad=(24,21,24,22))
        layout.addWidget(label("保存到印鉴库",19,INK,600))
        self.preview = StampCard()
        self.preview.setFixedHeight(154)
        self.preview.setToolTip("")
        self.preview.setCursor(Qt.CursorShape.ArrowCursor)
        layout.addWidget(self.preview)
        opts = box(gap=8)
        opts.addWidget(label("印章类型",14,MID,500))
        opts.addStretch()
        opts.addWidget(label("去除白底",13,MUTED))
        self.white = Toggle()
        self.white.setChecked(white)
        self.white.clicked.connect(self.render_preview)
        opts.addWidget(self.white)
        layout.addLayout(opts)
        panel,self.types = segments([(name,"") for name in SLOTS.values()],self.select)
        self.types[list(SLOTS).index(self.slot)].setChecked(True)
        layout.addWidget(panel)
        self.status = label("",13,MID)
        layout.addWidget(self.status)
        hint = box(gap=8)
        hint.addWidget(glyph("lock-keyhole",ACCENT,16),0,Qt.AlignmentFlag.AlignTop)
        txt = label("仅保存到本机，由当前 Windows 账户保护。请保留原图，换电脑后需要重新导入。",13,MID)
        txt.setWordWrap(True)
        hint.addWidget(txt,1)
        layout.addLayout(hint)
        actions = box(gap=12)
        self.cancel_btn = button(text="取消",kind="outline",slot=self.reject,h=38)
        self.commit_btn = button("save","保存并选用",kind="primary",slot=self.accept,h=38)
        actions.addStretch()
        actions.addWidget(self.cancel_btn)
        actions.addWidget(self.commit_btn)
        layout.addLayout(actions)
        self.select(list(SLOTS).index(self.slot))
        self.render_preview()

    def select(self, index):
        self.slot = list(SLOTS)[index]
        used = self.slot in self.occupied
        self.status.setText(f"{SLOTS[self.slot]}已有印鉴，保存前需确认替换。" if used else
                            f"将保存为{SLOTS[self.slot]}，下次可直接选用。")
        self.commit_btn.setText(" 替换并选用" if used else " 保存并选用")

    def render_preview(self):
        try:
            self.png = prepare_seal(self.raw,self.white.isChecked())
        except ValueError as exc:
            self.white.setChecked(False)
            self.png = prepare_seal(self.raw,False)
            QMessageBox.information(self,"保留原背景",str(exc))
        self.preview.img = QImage.fromData(self.png)
        self.preview.update()


class SealLibrary:
    def __init__(self, host, store):
        self.host = host
        self.store = store
        self.keys = {}
        self.buttons = {}
        self.preferred = {}

    def build_slots(self):
        row = box(gap=6)
        for slot, name in SLOTS.items():
            b = button("plus", name, size=15, h=37)
            b.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda _,s=slot:self.choose(s))
            self.buttons[slot] = b
            row.addWidget(b,1)
        return row

    def build_actions(self):
        self.actions = QWidget()
        row = box(self.actions,gap=7,pad=(0,7,0,0))
        self.save_btn = button("save","保存到印鉴库",kind="link",size=16,h=33,slot=self.save_current)
        self.save_btn.setStyleSheet("QPushButton{background:#F0F2FF;border-radius:7px;}"
                                    "QPushButton:hover{background:#E3E7FF;}")
        row.addWidget(self.save_btn,1)
        self.saved = label("已保存到本机",12,"#21846D",500)
        row.addWidget(self.saved,1)
        self.replace_btn = button("replace","替换",kind="link",size=14,h=29,
                                  slot=lambda:self.import_slot(self.current()))
        self.delete_btn = button("trash-2","删除",kind="danger",size=14,h=29,
                                 slot=lambda:self.remove(self.current()))
        row.addWidget(self.replace_btn)
        row.addWidget(self.delete_btn)
        return self.actions

    def current(self):
        key = self.host.active
        return next((s for s,k in self.keys.items() if key and k==key),None)

    def sync(self):
        for slot,b in self.buttons.items():
            try:
                exists = self.store.exists(slot)
            except OSError:
                # An inaccessible record must not be presented as an empty slot.
                exists = True
            if not exists:
                self.keys.pop(slot,None)
            active = exists and self.host.placing and self.current()==slot
            icon = "check" if active else "stamp" if exists else "plus"
            b.setIcon(ico(icon,ACCENT if exists else MUTED,15))
            b.setToolTip(("选用已保存的" if exists else "导入并保存")+SLOTS[slot])
            b.setAccessibleName(b.toolTip())
            stroke = "#6673E7" if active else "#D1D7F4" if exists else "#CCD4E2"
            bg = "#EEF0FF" if active else "#FAFBFF" if exists else "#FFFFFF"
            edge = "solid" if exists else "dashed"
            color = ACCENT if active else MID
            b.setStyleSheet(f"QPushButton{{color:{color};font-size:13px;font-weight:500;"
                            f"border:1px {edge} {stroke};background:{bg};padding:0;border-radius:7px;}}"
                            "QPushButton:hover{background:#F1F3FF;border-color:#8893EA;}")
        editable = self.host.active not in (None,"example")
        stored = self.current() is not None
        self.actions.setVisible(editable)
        self.save_btn.setVisible(not stored)
        for w in (self.saved,self.replace_btn,self.delete_btn):
            w.setVisible(stored)

    def choose(self, slot):
        try:
            raw,white = self.store.load(slot)
            self.activate(slot,raw,white)
        except FileNotFoundError:
            return self.import_slot(slot)
        except (ValueError,OSError) as exc:
            self.sync()
            alert = QMessageBox(self.host)
            alert.setWindowTitle("无法打开"+SLOTS[slot])
            alert.setText(str(exc))
            retry = alert.addButton("重新导入",QMessageBox.ButtonRole.ActionRole)
            erase = alert.addButton("删除记录",QMessageBox.ButtonRole.DestructiveRole)
            cancel = alert.addButton("取消",QMessageBox.ButtonRole.RejectRole)
            alert.setDefaultButton(cancel)
            alert.exec()
            if alert.clickedButton()==retry:
                return self.import_slot(slot)
            if alert.clickedButton()==erase:
                self.remove(slot)
            return False
        return True

    def activate(self, slot, raw, white, png=None, reuse=None):
        """Bind an immutable image ID. Prior placements and undo always keep their own ID."""
        host = self.host
        key = reuse or self.keys.get(slot)
        if not key or host.source.get(key)!=(raw,white):
            key = str(next(IDS))
            host._put_seal(key, png or prepare_seal(raw,white), SLOTS[slot], raw,white)
        old = self.keys.get(slot)
        if old and old!=key and old in host.names:
            host.names[old] = SLOTS[slot]+"（旧版）"
        self.keys[slot] = key
        self.preferred[key] = slot
        host.names[key] = SLOTS[slot]
        host.active = key
        host.activate_seal(f"已选用{SLOTS[slot]}")

    def import_slot(self,slot,path=None):
        if not slot:
            return False
        path = path or self.host.seal_path(f"选择{SLOTS[slot]}图片")
        if not path:
            return False
        try:
            raw,white,_ = read_seal(path)
        except (OSError,ValueError) as exc:
            QMessageBox.warning(self.host,"无法导入印章",str(exc))
            return False
        return self.review(raw,white,slot)

    def save_current(self):
        key = self.host.active
        if key in (None,"example") or self.current():
            return False
        raw,white = self.host.source[key]
        return self.review(raw,white,self.preferred.get(key),key)

    def review(self,raw,white,slot,key=None):
        try:
            used = {s for s in SLOTS if self.store.exists(s)}
            dialog = SaveDialog(self.host,raw,white,slot,used)
            try:
                if dialog.exec()!=QDialog.DialogCode.Accepted:
                    return False
                slot, white, png = dialog.slot, dialog.white.isChecked(), dialog.png
            finally:
                dialog.deleteLater()
            if self.store.exists(slot) and not confirm_change(self.host,slot):
                return False
            self.store.save(slot,raw,white)
            self.activate(slot,raw,white,png,key)
            self.host.notify(f"{SLOTS[slot]}已保存，可随时选用")
            return True
        except (OSError,ValueError) as exc:
            QMessageBox.warning(self.host,"未能保存印鉴",str(exc))
            return False

    def remove(self,slot):
        if not slot or not confirm_change(self.host,slot,True):
            return False
        try:
            self.store.delete(slot)
        except OSError as exc:
            QMessageBox.warning(self.host,"未能删除印鉴",str(exc))
            return False
        key = self.keys.pop(slot,None)
        if key and key in self.host.names:
            self.host.names[key] = SLOTS[slot]+"（已移除）"
        if key==self.host.active:
            self.host.forget()
        else:
            self.sync()
        self.host.notify(f"已从印鉴库删除{SLOTS[slot]}")
        return True

