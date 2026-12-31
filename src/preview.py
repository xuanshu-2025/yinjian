# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Native page view. Preview and export consume the same Mark.piece geometry."""
from collections import OrderedDict
from contextlib import closing
import math
from time import monotonic

from PySide6.QtCore import Qt, QRectF, QPointF, QSize, Signal, QTimer
from PySide6.QtGui import QImage, QPainter, QColor, QPen, QPainterPath, QBrush
from PySide6.QtWidgets import QAbstractScrollArea, QFrame, QWidget

from model import clamp
from ui import ACCENT, MID, TINT, MUTED, WHITE, POINT, C, font, pic

AA = QPainter.RenderHint.Antialiasing
SMOOTH = QPainter.RenderHint.SmoothPixmapTransform
NONE = Qt.PenStyle.NoPen
FULL = Qt.BrushStyle.NoBrush
LEFT = Qt.MouseButton.LeftButton


def raster(doc, page, ratio):
    w, h = doc.size(page)
    ratio = min(ratio, (13e6 / (w*h))**.5, 10000/max(w,h))
    if doc.pdf is not None:
        with closing(doc.pdf.get_page(page)) as source:
            # PDFium applies /Rotate and the visible crop, but not /UserUnit.
            width,height = source.get_size()
            scale = ratio*min(w/width,h/height)
            with closing(source.render(scale=scale,rev_byteorder=True,
                                       draw_annots=True,limit_image_cache=True)) as bitmap:
                # Qt's view of the native buffer must not outlive the bitmap.
                return QImage(memoryview(bitmap.buffer),bitmap.width,bitmap.height,
                              bitmap.stride,QImage.Format.Format_RGB888).copy()
    from PIL.Image import Resampling
    img = doc.image
    if ratio < 1:
        img = img.resize((max(1, round(w*ratio)), max(1, round(h*ratio))), Resampling.LANCZOS)
    return QImage(img.tobytes(), *img.size, img.width*4, QImage.Format.Format_RGBA8888).copy()


def part_width(piece):
    return piece['width']/piece.get('slice', {}).get('count', 1)


def stamp(p, piece, images, alpha=1):
    img = images[piece['imageId']]
    w, h = part_width(piece), piece['height']
    src = QRectF(img.rect())
    if cut := piece.get('slice'):
        sw = img.width()/cut['count']
        src = QRectF(sw*cut['index'], 0, sw, img.height())
    p.save()
    p.translate(piece['x'], piece['y'])
    p.rotate(piece['rotation'])
    p.setOpacity(alpha*piece['opacity'])
    p.drawImage(QRectF(-w/2, -h/2, w, h), img, src)
    p.restore()


def paper(p, r, shadow=4):
    p.setBrush(FULL)
    for i in range(shadow, 0, -1):
        p.setPen(QPen(QColor(32,46,75, max(1, round(22/i))), 1))
        p.drawRect(r.adjusted(-i, -i*.48, i, i*1.3))
    p.fillRect(r, QColor(WHITE))


class StampCard(QWidget):
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.img = None
        self.setFixedHeight(172)
        self.setToolTip("点击选择印章图片，或将图片拖到这里")
        self.setCursor(POINT)

    def mouseReleaseEvent(self, e):
        if e.button()==LEFT and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(AA|SMOOTH)
        r = QRectF(self.rect()).adjusted(1,1,-1,-1)
        path = QPainterPath()
        path.addRoundedRect(r,10,10)
        p.setClipPath(path)
        p.fillRect(r, QColor(WHITE))
        for y in range(0,self.height(),9):
            for x in range(y//9%2*9,self.width(),18):
                p.fillRect(x,y,9,9,QColor("#f4f6f9"))
        if self.img is not None:
            f = min((r.width()-32)/self.img.width(), (r.height()-26)/self.img.height())
            w,h = self.img.width()*f,self.img.height()*f
            p.drawImage(QRectF((self.width()-w)/2, (self.height()-h)/2, w, h),self.img)
        else:
            p.fillRect(r, QColor(249,250,255,192))
            p.drawPixmap(round(r.center().x())-15, round(r.center().y())-42, pic("image-plus",ACCENT,30))
            p.setPen(QColor(ACCENT))
            p.setFont(font(14,True))
            p.drawText(r.translated(0,11),C,"点击或拖入印章图片")
            p.setFont(font(12))
            p.setPen(QColor(MUTED))
            p.drawText(r.translated(0,36),C,"支持 PNG、JPG 等格式")
        p.setClipping(False)
        pen = QPen(QColor("#8995ed" if self.underMouse() else "#dce1eb"),1.2)
        if self.img is None:
            pen.setDashPattern([5,4])
        p.setPen(pen)
        p.drawPath(path)
        p.end()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()


class Thumbnails(QAbstractScrollArea):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setCursor(POINT)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cache = OrderedDict()
        self.row = 204
        self.verticalScrollBar().setSingleStep(50)

    def reset(self):
        self.cache.clear()
        self.verticalScrollBar().setValue(0)
        self.sync()

    def sync(self):
        v = self.verticalScrollBar()
        h = self.viewport().height()
        self.row = 190 if self.width() < 175 else 210
        v.setPageStep(h)
        v.setRange(0, max(0, self.host.doc.pages*self.row+10-h))
        top = self.host.page*self.row
        v.setValue(int(clamp(v.value(),top+self.row-h,top)))
        self.viewport().update()

    def resizeEvent(self, e):
        self.sync()

    def mousePressEvent(self, e):
        page = int((e.position().y()+self.verticalScrollBar().value())//self.row)
        if e.button()==LEFT and page < self.host.doc.pages:
            self.host.goto(page)

    def paintEvent(self, e):
        doc = self.host.doc
        view = self.viewport()
        p = QPainter(view)
        p.setRenderHints(AA|SMOOTH)
        p.fillRect(view.rect(),QColor(WHITE))
        scroll = self.verticalScrollBar().value()
        first = scroll//self.row
        for n in range(first, min(doc.pages, (scroll+view.height())//self.row+1)):
            sel = n==self.host.page
            top = n*self.row-scroll
            w, h = doc.size(n)
            f = min((self.row-46)/h, (view.width()-42)/w)
            r = QRectF((view.width()-w*f)/2, top+8+(self.row-46-h*f)/2,w*f,h*f)
            paper(p, r, 3)
            if n not in self.cache:
                try:
                    self.cache[n] = raster(doc, n, f*2)
                except Exception:
                    self.cache[n] = QImage()
                if len(self.cache)>30:
                    self.cache.popitem(last=False)
            p.drawImage(r,self.cache[n])
            p.save()
            p.translate(r.topLeft())
            p.scale(f, f)
            for m in doc.marks:
                if piece := m.piece(doc,n):
                    stamp(p,piece,self.host.images)
            p.restore()
            p.setBrush(FULL)
            p.setPen(QPen(QColor(ACCENT if sel else "#dce2ec"), 2 if sel else 1))
            p.drawRoundedRect(r.adjusted(-2,-2,2,2),3,3)
            p.setFont(font(14,sel,True))
            p.setPen(QColor(ACCENT if sel else MID))
            p.drawText(QRectF(0,top+self.row-32,view.width(),23), C, str(n+1))
        p.end()


class Canvas(QAbstractScrollArea):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("Canvas {background:#eef1f6;}")
        self.setMouseTracking(True)
        self.mode = "auto"
        self.factor = self.scale = 1
        self.pan = self.drag = self.hover = self.cached = None
        self.hot_key = None
        self.hand = False
        self.pad = 24
        self._wheel_total = 0.0
        self._wheel_time = 0.0
        self._gesture_turned = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.verticalScrollBar().setSingleStep(42)
        self.horizontalScrollBar().setSingleStep(42)

    def size(self):
        return self.host.doc.size(self.host.page)

    def rect_on_screen(self):
        w,h = (v*self.scale for v in self.size())
        x = max(self.pad, (self.viewport().width()-w)/2)-self.horizontalScrollBar().value()
        y = max(self.pad, (self.viewport().height()-h)/2)-self.verticalScrollBar().value()
        return QRectF(x,y,w,h)

    def doc_point(self, pos):
        return (pos-self.rect_on_screen().topLeft())/self.scale

    def reset(self):
        self.cached = self.drag = self.pan = self.hover = None
        self.hot_key = None
        self._wheel_total = 0.0
        self.sync()
        self.verticalScrollBar().setValue(0)
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().maximum()//2)

    def sync(self):
        w,h = self.size()
        room_x = max(1,self.width()-2*self.pad-10)
        room_y = max(1,self.height()-2*self.pad-2)
        base = 96/72 if self.host.doc.pdf is not None else 1
        if self.mode=="auto":
            self.factor = min(1, (room_x-12)/(w*base))
        if self.mode=="width":
            self.factor = room_x/(w*base)
        if self.mode=="fit":
            self.factor = min(room_x/w,room_y/h)/base
        # Qt's scrollbar range uses signed 32-bit pixel coordinates.
        self.scale = min(max(.00001,self.factor*base),(2**31-1-2*self.pad)/max(w,h))
        for bar, extent, room in [(self.verticalScrollBar(),h,self.viewport().height()),
                                   (self.horizontalScrollBar(),w,self.viewport().width())]:
            bar.setPageStep(room)
            bar.setRange(0,max(0, math.ceil(extent*self.scale)+self.pad*2-room))
        self.host.zoom_label.setText(f"{max(1,round(self.factor*100))}%")
        self.viewport().update()

    def zoom(self, fac=None, mode="fixed", pivot=None):
        center = pivot or QPointF(self.viewport().rect().center())
        pt = self.doc_point(center)
        self.mode = mode
        if fac:
            self.factor = clamp(fac, .01, 6)
        self.sync()
        if mode=="fixed":
            for bar, coord, target in ((self.verticalScrollBar(),pt.y(),center.y()),
                                        (self.horizontalScrollBar(),pt.x(),center.x())):
                bar.setValue(round(coord*self.scale+self.pad-target))
        self.hover = None
        self.viewport().update()

    def resizeEvent(self, event):
        self.sync()

    def wheelEvent(self, e):
        pixels = e.pixelDelta()
        delta = pixels if not pixels.isNull() else e.angleDelta()
        dy = delta.y()
        now = monotonic()
        phase = e.phase()
        if (phase in (Qt.ScrollPhase.ScrollBegin, Qt.ScrollPhase.ScrollEnd)
                or now - self._wheel_time > .35):
            self._wheel_total = 0.0
            self._gesture_turned = False
        self._wheel_time = now
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._wheel_total = 0.0
            if dy:
                self.zoom(self.factor*(1.15 if dy>0 else 1/1.15),pivot=e.position())
            e.accept()
        elif (not dy or abs(delta.x()) >= abs(dy) or e.modifiers() & Qt.KeyboardModifier.ShiftModifier
              or self.drag or self.pan):
            self._wheel_total = 0.0
            super().wheelEvent(e)
        else:
            bar = self.verticalScrollBar()
            edge = bar.minimum() if dy > 0 else bar.maximum()
            if bar.value() != edge:
                # Scroll normally until the page boundary. Do not also turn on this event.
                self._wheel_total = 0.0
                if pixels.isNull():
                    super().wheelEvent(e)
                else:
                    bar.setValue(bar.value()-dy)
            elif phase not in (Qt.ScrollPhase.ScrollEnd, Qt.ScrollPhase.ScrollMomentum):
                # One mouse notch, or an intentional touchpad movement at the edge.
                units = dy / (120 if pixels.isNull() else 60)
                if units*self._wheel_total < 0:
                    self._wheel_total = 0.0
                self._wheel_total += units
                discrete = phase == Qt.ScrollPhase.NoScrollPhase and pixels.isNull()
                page = self.host.page + (1 if dy<0 else -1)
                if (abs(self._wheel_total)>=.999 and (discrete or not self._gesture_turned)
                        and 0 <= page < self.host.doc.pages):
                    self.host.goto(page)
                    bar.setValue(bar.maximum() if dy>0 else bar.minimum())
                    self._gesture_turned = not discrete
            e.accept()
        if not self.drag and not self.pan:
            self._track_pointer(e.position())

    def scrollContentsBy(self, dx, dy):
        self.hover = self.hot_key = None
        self.viewport().update()

    def paintEvent(self, e):
        host = self.host
        p = QPainter(self.viewport())
        p.setRenderHints(AA|SMOOTH)
        p.fillRect(self.viewport().rect(),QColor("#eef1f6"))
        r = self.rect_on_screen()
        paper(p,r,7)
        dpr = self.devicePixelRatioF()
        resolution = round(self.scale * max(1.55, dpr),6)
        key = (host.page, resolution)
        if self.cached is None or self.cached[0]!=key:
            try:
                self.cached = key, raster(host.doc,host.page,resolution)
            except Exception:
                self.cached = key, QImage()
        img = self.cached[1]
        if img.isNull():
            p.setPen(QColor(MID))
            p.drawText(r, C, "无法预览此页，请检查文件")
        else:
            p.drawImage(r,img)
        p.save()
        p.setClipRect(r)
        p.translate(r.topLeft())
        p.scale(self.scale,self.scale)
        chosen = hot = None
        for mark in host.doc.marks:
            if piece := mark.piece(host.doc,host.page):
                stamp(p,piece,host.images)
                if host.selected == mark.key:
                    chosen = piece
                elif self.hot_key == mark.key:
                    hot = piece
        if self.hover is not None and host.can_stamp:
            preview = host.new_mark(self.hover, preview=True)
            if preview and (piece := preview.piece(host.doc,host.page)):
                stamp(p,piece,host.images,.45)
        p.restore()
        if not self.hand:
            if chosen:
                self.draw_editor(p,chosen,True)
            if hot:
                self.draw_editor(p,hot,False)
        p.end()

    def editor(self,piece,selected):
        """Screen-aligned, constant-size controls even for rotated or zoomed stamps."""
        center = self.rect_on_screen().topLeft()+QPointF(piece['x'],piece['y'])*self.scale
        rad = math.radians(piece['rotation'])
        c,s = abs(math.cos(rad)),abs(math.sin(rad))
        w,h = part_width(piece)*self.scale,piece['height']*self.scale
        rect = QRectF(0,0,max(34,w*c+h*s+6),max(34,w*s+h*c+6))
        rect.moveCenter(center)
        visible = rect.intersected(QRectF(self.viewport().rect()).adjusted(12,12,-12,-12))
        if visible.isEmpty():
            return rect,{}
        handles = {'delete':visible.topRight()}
        if selected and 'slice' not in piece:
            handles['resize'] = visible.bottomRight()
            handles['rotate'] = QPointF(visible.center().x(),max(12,visible.top()-18))
        return rect,handles

    def draw_editor(self,p,piece,selected):
        rect,handles = self.editor(piece,selected)
        if not handles:
            return
        p.setPen(QPen(QColor(ACCENT if selected else '#8F98DA'),1.25,Qt.PenStyle.DashLine))
        p.setBrush(FULL)
        p.drawRect(rect)
        if 'rotate' in handles:
            p.setPen(QPen(QColor(ACCENT),1))
            p.drawLine(handles['rotate'],QPointF(handles['rotate'].x(),max(12,rect.top())))
        for action,pt in handles.items():
            color = '#DF434E' if action=='delete' else ACCENT
            p.setPen(QPen(QColor(WHITE),1.5))
            p.setBrush(QColor(color))
            p.drawEllipse(pt,10.5,10.5)
            if action=='resize':
                p.setPen(QPen(QColor(WHITE),1.5))
                p.drawLine(pt-QPointF(4,4),pt+QPointF(4,4))
                for d in (-4,4):
                    end = pt+QPointF(d,d)
                    p.drawLine(end,pt+QPointF(0,d))
                    p.drawLine(end,pt+QPointF(d,0))
            else:
                name = 'x' if action=='delete' else 'rotate-cw'
                p.drawPixmap((pt-QPointF(7,7)).toPoint(),pic(name,WHITE,14))

    def handle_at(self,pos):
        for key in (self.hot_key,self.host.selected):
            if key is None:
                continue
            mark = self.host.doc.find(key)
            if not mark or not mark.covers(self.host.page):
                continue
            _, handles = self.editor(mark.piece(self.host.doc,self.host.page),key==self.host.selected)
            for action,pt in handles.items():
                if math.hypot(pos.x()-pt.x(),pos.y()-pt.y())<=12:
                    return action,mark
        return None,None

    def hit(self, point):
        for m in reversed(self.host.doc.marks):
            b = m.piece(self.host.doc,self.host.page)
            if not b:
                continue
            dx,dy = point.x()-b["x"],point.y()-b["y"]
            angle = math.radians(m.angle)
            x = dx*math.cos(angle)+dy*math.sin(angle)
            y = dy*math.cos(angle)-dx*math.sin(angle)
            if abs(x)<=part_width(b)/2+3/self.scale and abs(y)<=m.height/2+3/self.scale:
                return m
        # A rotated image does not fill its screen-aligned frame. Keep the
        # frame interactive as the pointer crosses a corner towards the ×.
        for key in (self.hot_key,self.host.selected):
            if key is None:
                continue
            m = self.host.doc.find(key)
            if m and m.covers(self.host.page):
                rect,_ = self.editor(m.piece(self.host.doc,self.host.page),key==self.host.selected)
                if rect.contains(self.rect_on_screen().topLeft()+point*self.scale):
                    return m
        return None

    def mousePressEvent(self, e):
        self.setFocus()
        self.hover = None
        host = self.host
        if e.button()==Qt.MouseButton.RightButton:
            host.escape()
            return
        if e.button()==Qt.MouseButton.MiddleButton or self.hand and e.button()==LEFT:
            self.pan = (e.position(), self.horizontalScrollBar().value(),
                        self.verticalScrollBar().value())
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if e.button()!=LEFT:
            return
        action,mark = self.handle_at(e.position())
        if action=='delete':
            host.remove_mark(mark.key)
            self.unsetCursor()
            return
        pt = self.doc_point(e.position())
        if action:
            self.drag = mark,pt,object(),action
            return
        if not self.rect_on_screen().contains(e.position()):
            host.select(None)
            return
        if mark := self.hit(pt):
            host.select(mark)
            self.drag = mark,pt,object(),'move'
            self.setCursor(Qt.CursorShape.SizeVerCursor if mark.seam else Qt.CursorShape.SizeAllCursor)
        else:
            host.place(pt)

    def mouseMoveEvent(self, e):
        host = self.host
        if self.pan:
            pos,x,y = self.pan
            diff = e.position()-pos
            self.horizontalScrollBar().setValue(round(x-diff.x()))
            self.verticalScrollBar().setValue(round(y-diff.y()))
            return
        if self.drag:
            pt = self.doc_point(e.position())
            m, start, group, action = self.drag
            if host.doc.find(m.key):
                if action=='move':
                    host.move_mark(m,pt-start,group)
                else:
                    host.reshape_mark(m,start,pt,action,group)
            return
        self._track_pointer(e.position())

    def _track_pointer(self, pos):
        host = self.host
        pt = self.doc_point(pos)
        inside = self.rect_on_screen().contains(pos)
        # A narrow seam slice can have its delete button over the page margin.
        hit = self.hit(pt) if inside or self.hot_key is not None else None
        action,mark = self.handle_at(pos)
        self.hover = self.hot_key = None
        if self.hand:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        elif action:
            self.hot_key = mark.key
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if action=='resize' else POINT)
        elif hit:
            self.hot_key = hit.key
            self.setCursor(Qt.CursorShape.SizeVerCursor if hit.seam else Qt.CursorShape.SizeAllCursor)
        elif inside:
            if host.can_stamp:
                self.hover = pt
            self.setCursor(Qt.CursorShape.CrossCursor if host.can_stamp else Qt.CursorShape.ArrowCursor)
        else:
            self.unsetCursor()
        self.viewport().update()

    def mouseReleaseEvent(self, e):
        self.drag = self.pan = None
        if self.hand:
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def leaveEvent(self, e):
        self.hover = self.hot_key = None
        self.viewport().update()
