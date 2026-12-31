# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Native pointer and wheel events on a hidden page view with synthetic data."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'.build-deps'),str(ROOT/'src')]
if sys.platform != 'win32':
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')

from pdf_checks import blank_pdf
from PIL import Image
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from main import MainWindow, SealStore, STYLE


class CanvasMotion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root/'pages.pdf').write_bytes(blank_pdf((600,h) for h in (950,850,780)))
        Image.new('RGB',(50,50),(200,0,0)).save(root/'ink.png')
        self.win = MainWindow(SealStore(root/'seals'))
        self.win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen,True)
        self.win.resize(1280,800)
        self.win.show()
        self.win.load_doc(root/'pages.pdf')
        self.win.load_seal(root/'ink.png')
        self.win.toast.hide()
        self.canvas = self.win.canvas
        self.v = self.canvas.viewport()
        self.bar = self.canvas.verticalScrollBar()
        self.app.processEvents()

    def tearDown(self):
        self.win.doc.saved = self.win.doc.marks
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()

    def move(self, pt):
        event = QMouseEvent(QEvent.Type.MouseMove,QPointF(pt),QPointF(self.v.mapToGlobal(pt)),
                            Qt.MouseButton.NoButton,Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier)
        self.app.sendEvent(self.v,event)
        self.app.processEvents()

    def wheel(self, delta=-120, mods=Qt.KeyboardModifier.NoModifier, pixels=0,
              phase=Qt.ScrollPhase.NoScrollPhase):
        pos = self.v.rect().center()
        event = QWheelEvent(QPointF(pos),QPointF(self.v.mapToGlobal(pos)),QPoint(0,pixels),
                            QPoint(0,delta),Qt.MouseButton.NoButton,mods,phase,False)
        self.app.sendEvent(self.v,event)
        self.app.processEvents()

    def assert_preview(self, pt):
        self.move(pt)
        self.assertEqual(self.canvas.hover,self.canvas.doc_point(QPointF(pt)))
        pix = self.v.grab()
        color = pix.toImage().pixelColor((QPointF(pt)*pix.devicePixelRatio()).toPoint())
        self.assertGreater(color.red(),color.green()+50)
        self.assertGreater(color.green(),60)  # Translucent ghost, never committed ink.

    def test_preview_after_repeated_placements_and_selection(self):
        middle = self.v.rect().center()
        left, right = middle-QPoint(210,40), middle+QPoint(210,40)
        for p in (left,right):
            self.assert_preview(p)
            QTest.mouseClick(self.v,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,p)
            self.assertIsNotNone(self.win.selected)
        self.move(left)
        self.assertIsNone(self.canvas.hover)
        QTest.mouseClick(self.v,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,left)
        self.assertEqual(self.win.selected,self.win.doc.marks[0].key)
        self.assert_preview(middle)
        self.win.set_hand(True)
        self.move(middle+QPoint(0,25))
        self.assertIsNone(self.canvas.hover)
        self.win.set_hand(False)
        self.assert_preview(middle)
        self.move(QPoint(1,1))
        self.assertIsNone(self.canvas.hover)
        self.assertEqual(len(self.win.doc.marks),2)

    def click(self, pt, button=Qt.MouseButton.LeftButton):
        QTest.mouseClick(self.v,button,Qt.KeyboardModifier.NoModifier,pt)
        self.app.processEvents()

    def drag(self,start,end):
        QTest.mousePress(self.v,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,start.toPoint())
        for i in range(1,6):
            self.move((start+(end-start)*(i/5)).toPoint())
        QTest.mouseRelease(self.v,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,end.toPoint())
        self.app.processEvents()

    def test_resize_rotate_and_undo_each_drag(self):
        center = QPointF(self.v.rect().center())
        self.click(center.toPoint())
        original, = self.win.doc.marks
        self.click(center.toPoint(),Qt.MouseButton.RightButton)
        self.click(center.toPoint())
        def handle(name):
            mark, = self.win.doc.marks
            return self.canvas.editor(mark.piece(self.win.doc,0),True)[1][name]
        start = handle('resize')
        self.drag(start,center+(start-center)*1.25)
        enlarged, = self.win.doc.marks
        self.assertAlmostEqual(enlarged.width/original.width,1.25,delta=.03)
        self.assertAlmostEqual(enlarged.height/original.height,1.25,delta=.03)
        self.assertAlmostEqual(self.win.width_opt.value(),enlarged.width/self.win.doc.unit)
        start = handle('rotate')
        self.drag(start,center+QPointF(center.y()-start.y(),0))
        rotated, = self.win.doc.marks
        self.assertAlmostEqual(rotated.angle,90,delta=1)
        self.assertEqual(self.win.rotation.value(),rotated.angle)
        self.assertFalse(self.win.can_stamp)
        self.win.undo()
        self.assertEqual(self.win.doc.marks,(enlarged,))
        self.win.undo()
        self.assertEqual(self.win.doc.marks,(original,))

    def test_delete_rotated_mark_across_empty_corner(self):
        center = QPointF(self.v.rect().center())
        self.click(center.toPoint())
        self.win.rotation.set(35)
        self.click(center.toPoint(),Qt.MouseButton.RightButton)
        mark, = self.win.doc.marks
        target = self.canvas.editor(mark.piece(self.win.doc,0),False)[1]['delete']
        for i in range(11):
            self.move((center+(target-center)*(i/10)).toPoint())
            self.assertEqual(self.canvas.hot_key,mark.key)
        self.click(target.toPoint())
        self.assertFalse(self.win.doc.marks)

    def test_hover_delete_seam_as_one_group(self):
        # Very narrow slices have a delete handle beyond the edge of the page.
        path = self.win.doc.path.with_name('many-pages.pdf')
        path.write_bytes(blank_pdf([(600,950)]*12))
        self.win.load_doc(path)
        self.canvas.zoom(mode='fit')
        self.win.tabs[1].click()
        self.win.apply_btn.click()
        self.app.processEvents()
        mark, = self.win.doc.marks
        part = mark.piece(self.win.doc,0)
        pos = self.canvas.rect_on_screen().topLeft()+QPointF(part['x'],part['y'])*self.canvas.scale
        self.click(pos.toPoint(),Qt.MouseButton.RightButton)
        target = self.canvas.editor(part,False)[1]['delete']
        for i in range(21):
            self.move((pos+(target-pos)*(i/20)).toPoint())
            self.assertEqual(self.canvas.hot_key,mark.key)
        self.click(target.toPoint())
        self.assertFalse(self.win.doc.marks)
        self.win.undo()
        self.assertEqual(self.win.doc.marks,(mark,))

    @patch('main.QFileDialog.getOpenFileName',return_value=('',''))
    def test_right_click_stops_placement_but_keeps_editing(self, picker):
        center = self.v.rect().center()
        blank = center+QPoint(215,40)
        self.click(center)
        first, = self.win.doc.marks
        self.click(blank,Qt.MouseButton.RightButton)
        self.move(blank)
        self.assertIsNone(self.canvas.hover)
        self.click(blank)
        self.assertEqual(self.win.doc.marks,(first,))
        self.move(center)
        self.click(center)
        self.assertEqual(self.win.selected,first.key)
        self.win.width_opt.set(32)
        self.win.rotation.set(24)
        changed, = self.win.doc.marks
        self.assertAlmostEqual(changed.width,32*self.win.doc.unit)
        self.assertEqual(changed.angle,24)
        self.move(blank)
        self.assertIsNone(self.canvas.hover)
        self.click(blank)
        self.assertEqual(self.win.doc.marks,(changed,))
        self.win.stamp_btn.click()
        self.assert_preview(blank)
        self.click(blank)
        self.assertEqual(len(self.win.doc.marks),2)
        picker.assert_not_called()

    @patch('main.QFileDialog.getOpenFileName',return_value=('',''))
    def test_hover_delete_unselected_mark_and_undo(self, picker):
        first = self.v.rect().center()-QPoint(135,0)
        second = first+QPoint(270,0)
        self.click(first)
        self.click(second)
        a,b = self.win.doc.marks
        self.assertEqual(self.win.selected,b.key)
        self.move(first)
        corner = (QPointF(first)+QPointF(a.width,-a.height)*self.canvas.scale/2).toPoint()
        self.move(corner)
        self.click(corner)
        self.assertEqual(self.win.doc.marks,(b,))
        # Hidden windows need the actual shortcut signal, not OS-level keystrokes.
        undo = next(k for k in self.win.keys if k.key().toString()=='Ctrl+Z')
        undo.activated.emit()
        self.assertEqual(self.win.doc.marks,(a,b))
        picker.assert_not_called()

    def test_wheel_turns_only_at_page_boundaries(self):
        self.assertGreater(self.bar.maximum(),0)
        self.wheel(120)
        self.assertEqual(self.win.page,0)
        self.wheel()
        self.assertGreater(self.bar.value(),0)
        self.assertEqual(self.win.page,0)
        self.bar.setValue(self.bar.maximum()-1)
        self.wheel()
        self.assertEqual(self.win.page,0)
        self.assertEqual(self.bar.value(),self.bar.maximum())
        self.wheel()
        self.assertEqual((self.win.page,self.win.pageno.value(),self.bar.value()),(1,2,0))
        self.assertEqual(self.canvas.hover,self.canvas.doc_point(QPointF(self.v.rect().center())))
        self.wheel(120)
        self.assertEqual(self.win.page,0)
        self.assertEqual(self.bar.value(),self.bar.maximum())
        self.win.goto(2)
        self.bar.setValue(self.bar.maximum())
        self.wheel()
        self.assertEqual(self.win.page,2)

    def test_fit_page_and_modifier_wheels(self):
        self.canvas.zoom(mode='fit')
        self.app.processEvents()
        self.assertEqual(self.bar.maximum(),0)
        self.wheel(-360)
        self.assertEqual(self.win.page,1)
        self.wheel()
        self.assertEqual(self.win.page,2)
        self.wheel(120)
        self.assertEqual(self.win.page,1)
        self.wheel(120,Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(self.win.page,1)
        old = self.canvas.scale
        self.wheel(120,Qt.KeyboardModifier.ControlModifier)
        self.assertGreater(self.canvas.scale,old)
        self.assertEqual(self.win.page,1)

    def test_high_resolution_wheel_and_touchpad_gesture(self):
        self.canvas.zoom(mode='fit')
        self.app.processEvents()
        for _ in range(3):
            self.wheel(-30)
        self.assertEqual(self.win.page,0)
        self.wheel(-30)
        self.assertEqual(self.win.page,1)
        for _ in range(4):
            self.wheel(-30)
        self.assertEqual(self.win.page,2)
        self.wheel(120)
        self.assertEqual(self.win.page,1)
        self.wheel(0,pixels=-5,phase=Qt.ScrollPhase.ScrollBegin)
        self.assertEqual(self.win.page,1)
        self.wheel(0,pixels=-60,phase=Qt.ScrollPhase.ScrollUpdate)
        self.assertEqual(self.win.page,2)
        self.wheel(0,pixels=80,phase=Qt.ScrollPhase.ScrollMomentum)
        self.assertEqual(self.win.page,2)
        self.wheel(0,phase=Qt.ScrollPhase.ScrollEnd)
        self.wheel(0,pixels=75,phase=Qt.ScrollPhase.ScrollBegin)
        self.assertEqual(self.win.page,1)
        self.wheel(0,pixels=80,phase=Qt.ScrollPhase.ScrollUpdate)
        self.assertEqual(self.win.page,1)
