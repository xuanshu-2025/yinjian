# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""印笺 — offline native PDF and image stamping."""
from __future__ import annotations

import math
import sys
from tempfile import TemporaryDirectory
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import (
    Qt, QTimer, QPoint, QPointF, QSaveFile, QIODevice, QSignalBlocker
)
from PySide6.QtGui import QIcon, QImage, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QFileDialog, QMessageBox, QMenu, QAbstractSpinBox, QLineEdit
)
from image_io import prepare_seal, image_ppi
from seal_store import SealStore, SLOTS
from seal_library import SealLibrary, read_seal
from model import Document, Mark, IDS, clamp
from layouts import build_ui
from notices import NoticeDialog, confirm_export, BRAND, BRAND_IMAGE, SCOPE
from ui import STYLE, ROOT, PUBLIC, POINT, ACCENT, pic, font

IMG_TYPES = "*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff"
IMAGE_FILTER = f"印章图片 ({IMG_TYPES})"
DOC_FILTER = f"PDF 与图片 (*.pdf {IMG_TYPES});;PDF 文件 (*.pdf);;图片 ({IMG_TYPES})"
FORMATS = {"PDF":"PDF 文件 (*.pdf)", "PNG":"PNG 图片 (*.png)", "JPEG":"JPEG 图片 (*.jpg *.jpeg)"}
DEFAULT_WIDTH_MM = {"company":40, "legal":20, "finance":38}


class MainWindow(QMainWindow):
    def __init__(self, store=None):
        super().__init__()
        self.setWindowIcon(QIcon(str(ROOT/"windows"/"icon.png")))
        self.setAcceptDrops(True)
        self.setMinimumSize(1000, 640)
        self.doc = Document(PUBLIC/"example.pdf", sample=True)
        self.page = 0
        self.selected = None
        self.placing = True
        # The seam tab configures a button action, never the canvas click tool.
        self.seam = False
        self.active = "example"
        self.syncing = True
        self.pngs = {}
        self.images = {}
        self.source = {}
        self.names = {}
        self.last_dir = str(Path.home())
        self.group = object()
        self._put_seal("example", (PUBLIC/"example.png").read_bytes(), "演示图样 · 无需签署", None, False)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.library = SealLibrary(self, store if store is not None else SealStore())
        build_ui(self)
        self.timer.timeout.connect(self.toast.hide)
        self.setup_keys()
        self.syncing = False
        self.new_doc()
        available = self.screen().availableGeometry()
        self.resize(min(1460,round(available.width()*.93)),min(984,round(available.height()*.92)))

    def setup_keys(self):
        self.keys = []
        for seq,slot in (
            ("Ctrl+O",self.pick_doc),("Ctrl+S",self.save),("Ctrl+Z",self.undo),
            ("Ctrl+Shift+Z",lambda:self.undo(True)),("Ctrl+Y",lambda:self.undo(True)),
            ("Ctrl+=",lambda:self.adjust_zoom(1)),("Ctrl++",lambda:self.adjust_zoom(1)),
            ("Ctrl+-",lambda:self.adjust_zoom(-1)),("Ctrl+0",self.fit),
            ("PgUp",lambda:self.goto(self.page-1)),("PgDown",lambda:self.goto(self.page+1)),
            ("Esc",self.escape),("Delete",self.remove),("Backspace",self.remove),
            ("H",lambda:self.set_hand(True)),("V",self.begin_stamping),("F1",self.help),
        ):
            key = QShortcut(QKeySequence(seq),self)
            key.activated.connect(slot)
            self.keys.append(key)

    def keyPressEvent(self, e):
        arrows = {Qt.Key.Key_Left:(-1,0),Qt.Key.Key_Right:(1,0),
                  Qt.Key.Key_Up:(0,-1),Qt.Key.Key_Down:(0,1)}
        if e.key() in arrows:
            dx,dy = arrows[e.key()]
            mark = self.doc.find(self.selected)
            if mark:
                step = (10 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1)
                self.move_mark(mark,QPointF(dx,dy)*step/self.canvas.scale, None)
            elif dx:
                self.goto(self.page+dx)
            else:
                v = self.canvas.verticalScrollBar()
                v.setValue(v.value()+dy*50)
        else:
            super().keyPressEvent(e)

    def resizeEvent(self,e):
        super().resizeEvent(e)
        w,h = self.width(),self.height()
        self.local.setVisible(w>=1220)
        self.left.setFixedWidth(198 if w>=1360 else 174 if w>=1140 else 151)
        self.right.setFixedWidth(332 if w>=1360 else 306 if w>=1140 else 282)
        self.card.setFixedHeight(155 if h>=875 else 123 if h>=765 else 108)
        self.drop_box.setVisible(h>=735 and w>=1140)
        self.file_label()

    def file_label(self):
        name = "设计服务合同（示例）.pdf" if self.doc.sample else self.doc.path.name
        maxw = max(125,self.width()-(1050 if self.width()>=1220 else 870))
        self.filename.setText(self.filename.fontMetrics().elidedText(name,Qt.TextElideMode.ElideMiddle,maxw))
        self.filename.setToolTip(name if self.doc.sample else str(self.doc.path))
        brand = f"  ·  {BRAND}" if BRAND_IMAGE.is_file() else ""
        self.setWindowTitle(f"{name}  ·  印笺{brand}  ·  {SCOPE}")

    def notify(self, msg):
        self.toast.setText(msg)
        self.toast.adjustSize()
        x = self.canvas.mapTo(self,QPoint(0,0)).x()+(self.canvas.width()-self.toast.width())//2
        self.toast.move(max(7,x),self.height()-self.toast.height()-28)
        self.toast.raise_()
        self.toast.show()
        self.timer.start(2700)

    def notices(self):
        self.show_guide(1)

    def help(self):
        self.show_guide(0)

    def show_guide(self,tab):
        dialog = NoticeDialog(self,tab=tab)
        dialog.exec()
        dialog.deleteLater()

    def confirm_leave(self):
        if (self.doc.sample and "example" in self.images) or self.doc.marks == self.doc.saved:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("尚未导出")
        box.setText("当前文件的盖章修改尚未导出，是否保留？")
        save = box.addButton("导出副本",QMessageBox.ButtonRole.AcceptRole)
        skip = box.addButton("放弃修改",QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("取消",QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save if self.doc.marks else skip)
        box.exec()
        return box.clickedButton()==skip or (box.clickedButton()==save and self.save())

    def closeEvent(self,e):
        if self.confirm_leave():
            self.doc.close()
            e.accept()
        else:
            e.ignore()

    def pick_doc(self):
        file,_ = QFileDialog.getOpenFileName(self,"打开待盖章的文件",self.last_dir,DOC_FILTER)
        if file:
            self.load_doc(Path(file))

    def load_doc(self,path):
        try:
            incoming = Document(path)
        except Exception as ex:
            reason = str(ex) if isinstance(ex, ValueError) else "请确认文件完整、格式正确且可读取。"
            QMessageBox.warning(self,"无法打开文件",reason)
            return False
        if not self.confirm_leave():
            incoming.close()
            return False
        self.doc.close()
        self.doc = incoming
        self.last_dir = str(path.parent)
        for key in list(self.pngs):
            if key != self.active or key == "example":
                self.drop_seal(key)
        if not self.pngs:
            self.active = None
        self.new_doc()
        return True

    def new_doc(self):
        self.syncing = True
        self.selected = None
        self.seam = False
        self.page = 0
        self.toast.hide()
        self.canvas.mode = "auto"
        n = self.doc.pages
        self.count.setText(str(n))
        self.npages.setText(f" /  {n}")
        self.demo.setVisible(self.doc.sample)
        pdf = self.doc.pdf is not None
        self.file_icon.setPixmap(pic("file-text" if pdf else "file-image","#df474e" if pdf else ACCENT,21))
        self.file_label()
        self.pageno.setRange(1,n)
        self.pageno.setFixedWidth(max(40,12+len(str(n))*10))
        self.first.setRange(1,max(1,n-1))
        self.last.setRange(min(2,n),n)
        self.first.setValue(1)
        self.last.setValue(n)
        self.tabs[0].setChecked(True)
        self.tabs[1].setEnabled(n>1)
        self.tabs[1].setToolTip("仅支持两页及以上的 PDF" if n==1 else "将一枚章按页序切分并贴边")
        self.sides[1].setChecked(True)
        if pdf:
            self.width_opt.bounds(5,100," mm")
        else:
            side = min(self.doc.size(0))
            self.width_opt.bounds(1,max(1,side)," px")
        self.default_width()
        self.rotation.set(0)
        self.opacity.set(100)
        self.position.set(50)
        if self.doc.sample:
            m = self.new_mark(QPointF(416,188))
            self.doc.marks = (replace(m,angle=-10),)
            self.doc.saved = self.doc.marks
        self.syncing = False
        self.update_seal()
        self.thumbs.reset()
        self.set_hand(False)
        self.goto(0,force=True)
        self.inspector_scroll.verticalScrollBar().setValue(0)

    def goto(self,page,force=False):
        if not 0<=page<self.doc.pages or (self.page==page and not force):
            return
        self.page = page
        self.pageno.setValue(page+1)
        self.prev_btn.setEnabled(page>0)
        self.next_btn.setEnabled(page<self.doc.pages-1)
        self.thumbs.sync()
        self.canvas.reset()
        chosen = self.doc.find(self.selected)
        if not chosen or not chosen.covers(page):
            self.selected = None
        self.refresh()
        self.canvas.setFocus()

    def toggle_pages(self):
        hidden = self.left.isHidden()
        self.left.setVisible(hidden)
        self.expand_btn.setVisible(not hidden)

    def set_hand(self, enabled):
        self.pan_btn.setChecked(enabled)
        self.canvas.hand = enabled
        self.canvas.hover = None
        self.canvas.hot_key = None
        self.canvas.setCursor(Qt.CursorShape.OpenHandCursor if enabled else
                              Qt.CursorShape.CrossCursor if self.can_stamp else Qt.CursorShape.ArrowCursor)
        self.refresh()

    @property
    def can_stamp(self):
        return bool(self.placing and self.active and not self.canvas.hand)

    def begin_stamping(self):
        if not self.active:
            self.pick_seal()
            return
        self.placing = True
        self.selected = None
        self.update_seal()
        self.set_hand(False)
        self.canvas.setFocus()

    def fit(self):
        self.canvas.zoom(mode="width" if self.canvas.mode=="fit" else "fit")

    def adjust_zoom(self,step):
        self.canvas.zoom(self.canvas.factor * (1.2 if step>0 else 1/1.2))

    def zoom_menu(self):
        menu = QMenu(self)
        for txt,mode in [("适合整页","fit"),("适合宽度","width")]:
            menu.addAction(txt,lambda checked=False,m=mode:self.canvas.zoom(mode=m))
        menu.addSeparator()
        for pct in (25,50,75,100,125,150,200,300):
            menu.addAction(f"{pct}%",lambda checked=False,p=pct:self.canvas.zoom(p/100))
        menu.exec(self.zoom_label.mapToGlobal(QPoint(0,34)))
        menu.deleteLater()

    def _put_seal(self,key,png,name,raw,white):
        img = QImage.fromData(png)
        if img.isNull():
            raise ValueError("无法读取印章图片。")
        self.pngs[key] = png
        self.images[key] = img
        self.names[key] = name
        self.source[key] = (raw,white)
        self.active = key

    def seal_path(self,title):
        file,_ = QFileDialog.getOpenFileName(self,title,self.last_dir,IMAGE_FILTER)
        return Path(file) if file else None

    def pick_seal(self):
        path = self.seal_path("选择印章图片")
        if path:
            self.load_seal(path)

    def load_seal(self,path):
        try:
            raw,white,png = read_seal(path)
            self._put_seal(str(next(IDS)),png,path.name,raw,white)
        except Exception as ex:
            QMessageBox.warning(self,"无法导入印章",str(ex))
            return False
        self.activate_seal("已临时导入，可保存到印鉴库")
        return True

    def activate_seal(self,message):
        if self.doc.sample and "example" in self.images:
            self.doc.marks = tuple(m for m in self.doc.marks if m.image!="example")
            self.doc.saved = self.doc.marks
            self.doc.undo_stack.clear()
            self.doc.redo_stack.clear()
            self.drop_seal("example")
        self.selected = None
        self.placing = True
        self.default_width()
        self.canvas.hover = None
        self.update_seal()
        self.set_hand(False)
        self.notify(message)

    def default_width(self):
        # A chosen slot supplies the initial size only. Editing uses each mark's own width.
        slot = self.library.preferred.get(self.active)
        mm = DEFAULT_WIDTH_MM.get(slot,40)
        if self.doc.pdf is not None:
            self.width_opt.set(mm)
        else:
            self.width_opt.set(max(1,mm*image_ppi(self.doc.image)/25.4))

    def drop_seal(self,key):
        for table in (self.pngs,self.images,self.source,self.names):
            table.pop(key,None)
        self.library.preferred.pop(key,None)

    def forget(self):
        self.active = self.selected = None
        self.update_seal()
        self.refresh()

    def toggle_white(self,white):
        key = self.active
        if not key or key=="example":
            return
        raw,_ = self.source[key]
        try:
            png = prepare_seal(raw,white)
            self._put_seal(str(next(IDS)),png,self.names[key],raw,white)
            if slot := self.library.preferred.get(key):
                self.library.preferred[self.active] = slot
            if m := self.doc.find(self.selected):
                img = self.images[self.active]
                changed = replace(m,image=self.active,height=m.width*img.height()/img.width())
                self.doc.put(changed.fit(self.doc))
        except Exception as ex:
            self.toggle.setChecked(not white)
            QMessageBox.warning(self,"处理失败",str(ex))
        self.update_seal()
        self.refresh()

    def update_seal(self):
        key = self.active
        self.library.sync()
        self.card.img = self.images.get(key)
        self.card.update()
        self.meta.setVisible(bool(key))
        editable = bool(key and key!="example")
        for widget in (self.toggle,self.white_text,self.clear_seal):
            widget.setVisible(editable)
        if key:
            name = self.names[key]
            self.seal_name.setText(self.seal_name.fontMetrics().elidedText(name,Qt.TextElideMode.ElideMiddle,135))
            self.seal_name.setToolTip(name)
            self.toggle.setChecked(self.source[key][1])
        self.upload_btn.setText(" 导入印章")

    def mode(self,index):
        if self.seam != bool(index):
            self.selected = None
            self.seam = bool(index)
        self.tabs[index].setChecked(True)
        self.set_hand(False)
        self.inspector_scroll.verticalScrollBar().setValue(0)

    def refresh(self):
        self.stamp_btn.setChecked(self.can_stamp)
        self.cursor_btn.setChecked(not self.can_stamp and not self.canvas.hand)
        self.undo_btn.setEnabled(bool(self.doc.undo_stack))
        self.redo_btn.setEnabled(bool(self.doc.redo_stack))
        count = len(self.doc.marks)
        self.amount.setText(f"已盖 {count} 枚")
        self.save_btn.setEnabled(count>0)
        self.clear_btn.setEnabled(count>0)
        self.remove_btn.setVisible(self.selected is not None)
        self.rotation.setVisible(not self.seam)
        self.seam_opts.setVisible(self.seam)
        self.position.setVisible(self.seam)
        self.action_bar.setVisible(self.seam)
        self.apply_btn.setEnabled(bool(self.active))
        if self.canvas.hand:
            txt = "当前可拖动页面。按 V 返回盖章。"
        elif not self.active:
            txt = "请从印鉴库选章，或导入印章图片。"
        elif self.seam:
            txt = ("拖动切片可移动整组，点 × 删除整组。" if self.selected else
                   "点下方按钮加盖一组骑缝章。点击页面不会加盖骑缝章。")
        elif self.selected:
            txt = "拖动印章可移动，右下角缩放，上方旋转，点 × 删除。"
        elif not self.placing:
            txt = "已退出盖章。重新选章或点击工具栏印章图标即可继续。"
        else:
            txt = "单击页面连续盖章，右键退出盖章。"
        self.hint.setText(txt)
        self.canvas.viewport().update()
        self.thumbs.viewport().update()

    def select(self,m):
        self.selected = m.key if m else None
        self.finish_param()
        self.canvas.hover = None
        if m:
            self.syncing = True
            self.active = m.image
            self.seam = m.seam
            self.tabs[int(m.seam)].setChecked(True)
            self.width_opt.set(m.width/self.doc.unit)
            self.opacity.set(m.opacity)
            if m.seam:
                self.first.setValue(m.start+1)
                self.last.setValue(m.end+1)
                self.sides[int(m.right)].setChecked(True)
                self.position.set(m.y*100)
            else:
                self.rotation.set(m.angle)
            self.syncing = False
            self.update_seal()
        self.refresh()

    def escape(self):
        self.placing = False
        self.canvas.drag = self.canvas.pan = None
        self.selected = None
        self.update_seal()
        self.set_hand(False)
        self.canvas.setFocus()

    def stamp_size(self):
        img = self.images[self.active]
        w = self.width_opt.value()*self.doc.unit
        return w,w*img.height()/img.width()

    def new_mark(self, pt, preview=False):
        if not self.active:
            return None
        w,h = self.stamp_size()
        key = -1 if preview else next(IDS)
        return Mark(key,self.active,self.page,w,h,pt.x(),pt.y(),self.rotation.value(),
                    self.opacity.value()).fit(self.doc)

    def place(self, pt):
        if not self.can_stamp:
            self.select(None)
            return
        mark = self.new_mark(pt)
        self.doc.put(mark)
        self.select(mark)

    def apply_seam(self):
        if not self.active or self.doc.pages<2 or not self.seam:
            return
        w,h = self.stamp_size()
        mark = Mark(next(IDS),self.active,self.first.value()-1,w,h,0,self.position.value()/100,
                    0,self.opacity.value(),self.last.value()-1,self.sides[1].isChecked()).fit(self.doc)
        if not mark.covers(self.page):
            self.goto(mark.start)
        self.doc.put(mark)
        self.placing = True
        self.mode(0)
        self.update_seal()
        self.canvas.setFocus()
        self.notify(f"已加盖骑缝章  ·  第 {mark.start+1} 至 {mark.end+1} 页")

    def move_mark(self,m,delta,group):
        if m.seam:
            h = self.doc.size(self.page)[1]
            piece = m.piece(self.doc,self.page)
            y = clamp(piece["y"]+delta.y(),m.height/2,h-m.height/2)
            mark = replace(m,y=y/h)
            self.syncing = True
            self.position.set(mark.y*100)
            self.syncing = False
        else:
            mark = replace(m,x=m.x+delta.x(),y=m.y+delta.y()).fit(self.doc)
        self.doc.put(mark, group)
        self.refresh()

    def reshape_mark(self,m,start,pt,action,group):
        if m.seam:
            return
        a,b = start-QPointF(m.x,m.y),pt-QPointF(m.x,m.y)
        if action=="resize":
            initial = math.hypot(a.x(),a.y())
            if initial < .001:
                return
            scale = math.hypot(b.x(),b.y()) / initial
            field = self.width_opt.field
            width = clamp(round(m.width*scale/self.doc.unit),field.minimum(),field.maximum())*self.doc.unit
            mark = replace(m,width=width,height=m.height*width/m.width)
        else:
            delta = math.atan2(b.y(),b.x())-math.atan2(a.y(),a.x())
            angle = (round(m.angle+math.degrees(delta))+180)%360-180
            mark = replace(m,angle=angle)
        mark = mark.fit(self.doc)
        self.doc.put(mark,group)
        with QSignalBlocker(self.width_opt), QSignalBlocker(self.rotation):
            self.width_opt.set(mark.width/self.doc.unit)
            self.rotation.set(mark.angle)
        self.refresh()

    def limit(self,is_first):
        if self.syncing:
            return
        self.syncing = True
        if self.first.value()>=self.last.value():
            if is_first:
                self.last.setValue(self.first.value()+1)
            else:
                self.first.setValue(self.last.value()-1)
        self.syncing = False
        self.changed("range")
        self.finish_param()

    def finish_param(self):
        self.group = object()

    def changed(self,what):
        if self.syncing:
            return
        m = self.doc.find(self.selected)
        if m:
            values = {}
            if what=="width":
                width = self.width_opt.value()*self.doc.unit
                values.update(width=width,height=m.height*width/m.width)
            elif what=="angle" and not m.seam:
                values["angle"] = self.rotation.value()
            elif what=="opacity":
                values["opacity"] = self.opacity.value()
            elif m.seam:
                if what=="range":
                    values.update(start=self.first.value()-1,end=self.last.value()-1)
                elif what=="side":
                    values["right"] = self.sides[1].isChecked()
                elif what=="position":
                    values["y"] = self.position.value()/100
            result = replace(m,**values).fit(self.doc)
            self.doc.put(result,(self.group,what,m.key))
            if not result.covers(self.page):
                self.goto(result.start)
            if what=="side":
                self.finish_param()
        self.refresh()

    def remove(self):
        if self.selected:
            self.remove_mark(self.selected)

    def remove_mark(self,key):
        if self.doc.find(key):
            self.doc.commit(m for m in self.doc.marks if m.key!=key)
            self.canvas.hot_key = None
            self.select(None)

    def clear(self):
        self.doc.commit(())
        self.select(None)
        self.notify("已清空盖章，可按 Ctrl+Z 撤销")

    def undo(self,redo=False):
        self.doc.undo(redo)
        self.select(self.doc.find(self.selected))

    def save(self):
        if not self.doc.marks:
            return False
        if not confirm_export(self):
            return False
        pdf = self.doc.pdf is not None
        options = ["PDF"] if pdf else ["PNG","JPEG","PDF"]
        name = "仅供演示_设计服务合同" if self.doc.sample else self.doc.path.stem
        dest = Path(self.last_dir)/(name+"_已盖章")
        path,choice = QFileDialog.getSaveFileName(self,"导出盖章副本",str(dest),
                                                   ";;".join(FORMATS[o] for o in options))
        if not path:
            return False
        fmt = next((k for k in options if FORMATS[k]==choice),options[0])
        out = Path(path)
        valid = {"PDF":[".pdf"],"PNG":[".png"],"JPEG":[".jpg",".jpeg"]}[fmt]
        if out.suffix.lower() not in valid:
            out = out.with_name(out.name+valid[0])
            if out.exists() and QMessageBox.question(self,"文件已存在",f"是否替换 {out.name}？",
                    QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                return False
        try:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            self.write_copy(out,fmt)
        except Exception as ex:
            QMessageBox.warning(self,"导出失败",str(ex))
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self.last_dir = str(out.parent)
        self.notify("已导出  "+out.name)
        return True

    def write_copy(self,out,fmt):
        if out.resolve()==self.doc.path.resolve() or (out.exists() and out.samefile(self.doc.path)):
            raise ValueError("请使用其他文件名，避免覆盖原件。")
        data = self.doc.export(self.pngs,fmt)
        file = QSaveFile(str(out))
        if not file.open(QIODevice.OpenModeFlag.WriteOnly):
            raise OSError(file.errorString())
        if file.write(data)!=len(data) or not file.commit():
            raise OSError(file.errorString())
        self.doc.saved = self.doc.marks
        self.finish_param()

    def drop_paths(self,e):
        return [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]

    def dragEnterEvent(self,e):
        if self.drop_paths(e):
            self.dragMoveEvent(e)

    def seal_target(self,e):
        if self.drop_paths(e)[0].suffix.lower()!=".pdf":
            for name,w in [*self.library.buttons.items(),("preview",self.card)]:
                if w.visibleRegion().contains(w.mapFrom(self,e.position().toPoint())):
                    return name
        return None

    def dragMoveEvent(self,e):
        if not self.drop_paths(e):
            return
        seal = self.seal_target(e)
        dest = self.library.buttons.get(seal,self.card if seal else self.canvas)
        self.drop_target.setGeometry(*dest.mapTo(self,QPoint(0,0)).toTuple(),dest.width(),dest.height())
        self.drop_target.setText(SLOTS.get(seal,"松开导入印章" if seal else "松开以打开 PDF 或图片"))
        self.drop_target.raise_()
        self.drop_target.show()
        e.acceptProposedAction()

    def dragLeaveEvent(self,e):
        self.drop_target.hide()
        e.accept()

    def dropEvent(self,e):
        self.drop_target.hide()
        files = self.drop_paths(e)
        if len(files)!=1 or not files[0].is_file():
            self.notify("请一次拖入一个文件")
            return
        e.acceptProposedAction()
        target = self.seal_target(e)
        if target in SLOTS:
            self.library.import_slot(target,files[0])
        elif target:
            self.load_seal(files[0])
        else:
            self.load_doc(files[0])


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("印笺")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    if sys.argv[1:]==["--self-test"]:
        with TemporaryDirectory(prefix="yinjian-check-") as folder:
            return self_test(app,Path(folder))
    return launch(app,sys.argv[1:])


def launch(app,args):
    # Do not read the local library or open a file before confirmation.
    gate = NoticeDialog(startup=True)
    accepted = gate.exec() == NoticeDialog.DialogCode.Accepted
    gate.deleteLater()
    if not accepted:
        return 0
    win = MainWindow()
    if len(args)==1 and Path(args[0]).is_file():
        win.load_doc(Path(args[0]))
    win.show()
    return app.exec()


def self_test(app,folder):
    """Test the bundled application against a disposable library, never the user's."""
    from model import Document
    from preview import raster
    gate = NoticeDialog(startup=True)
    if gate.proceed.isEnabled() or gate.consent.isChecked():
        return 11
    gate.consent.click()
    if not gate.proceed.isEnabled():
        return 12
    gate.proceed.click()
    if gate.result()!=NoticeDialog.DialogCode.Accepted:
        return 13
    sample = (PUBLIC/"example.png").read_bytes()
    library = SealStore(folder)
    for slot in SLOTS:
        library.save(slot,sample,False)
    win = MainWindow(SealStore(folder))
    win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen,True)
    win.show()
    app.processEvents()
    if win.grab().isNull() or win.canvas.cached[1].isNull():
        return 2
    dialog = NoticeDialog(win)
    if (dialog.tabs.count()!=5 or "骑缝章" not in dialog.tabs.widget(0).toPlainText()
            or "完整的印章" not in dialog.tabs.widget(1).toPlainText()
            or "禁止商用" not in dialog.tabs.widget(2).toPlainText()
            or dialog.selector.findText("LGPL-3.0.txt")<0):
        return 5
    for index,slot in enumerate(SLOTS):
        raw,white = win.library.store.load(slot)
        if raw!=sample or white:
            return 6
        win.library.buttons[slot].click()
        if win.library.current()!=slot:
            return 7
        if win.width_opt.value()!=DEFAULT_WIDTH_MM[slot]:
            return 8
        win.place(QPointF(130+index*150,390))
    win.tabs[1].click()
    win.apply_btn.click()
    win.next_btn.click()
    app.processEvents()
    if win.page!=1 or len(win.doc.marks)!=4:
        return 3
    if win.seam or not win.can_stamp or sum(m.seam for m in win.doc.marks)!=1:
        return 9
    win.place(QPointF(165,385))
    win.escape()
    win.place(QPointF(345,385))
    if len(win.doc.marks)!=5 or win.doc.marks[-1].seam or win.can_stamp:
        return 10
    dest = folder/"example-output.pdf"
    win.write_copy(dest,"PDF")
    output = Document(dest)
    try:
        if output.pages!=3 or raster(output,1,1).width()<100:
            return 4
    finally:
        output.close()
    win.doc.saved = win.doc.marks
    win.close()
    return 0


if __name__=="__main__":
    sys.exit(main())

