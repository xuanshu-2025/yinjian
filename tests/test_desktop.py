# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Exercise real, hidden Qt widgets and file I/O without any display automation."""
import os
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'.build-deps'),str(ROOT/'src')]
if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtCore import Qt, QUrl, QPoint, QPointF, QMimeData
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from PIL import Image, ImageDraw
from pypdf import PdfReader
from pdf_checks import render_pdf
from main import MainWindow, STYLE, PUBLIC, FORMATS, SealStore, launch
from notices import NoticeDialog, BRAND, BRAND_IMAGE, SCOPE, confirm_export

LEFT = Qt.MouseButton.LeftButton
NO = Qt.KeyboardModifier.NoModifier


class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
        self.seal = self.path/'公章 测试样本.png'
        self.source = self.path/'文件副本.pdf'
        self.source.write_bytes((PUBLIC/'example.pdf').read_bytes())
        img = Image.new("RGB",(600,600),"white")
        brush = ImageDraw.Draw(img)
        for i,color in enumerate(["red","green","blue"]):
            brush.rectangle((60+i*160,60,219+i*160,539),fill=color)
        img.save(self.seal)
        self.win = MainWindow(SealStore(self.path/'seals'))
        self.win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen,True)
        self.win.resize(1280,800)
        self.win.show()
        self.flush()
        self.errors = []
        self.warn = patch.object(QMessageBox,"warning",side_effect=lambda *args:self.errors.append(args[2]))
        self.warn.start()

    def flush(self):
        for i in range(3):
            self.app.processEvents()

    def tearDown(self):
        self.warn.stop()
        self.win.doc.saved = self.win.doc.marks
        self.win.close()
        self.win.deleteLater()
        self.tmp.cleanup()
        self.assertFalse(self.errors)

    def drop(self,path,widget):
        win = self.win
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(str(path))])
        pt = widget.mapTo(win,widget.rect().center())
        enter = QDragEnterEvent(pt, Qt.DropAction.CopyAction, data,LEFT,NO)
        QApplication.sendEvent(win,enter)
        self.assertTrue(enter.isAccepted())
        drop = QDropEvent(QPointF(pt),Qt.DropAction.CopyAction,data,LEFT,NO)
        QApplication.sendEvent(win,drop)
        self.assertTrue(drop.isAccepted())
        self.flush()

    def test_click_drag_page_turn_and_export(self):
        win = self.win
        self.assertTrue(win.doc.sample)
        self.drop(self.source,win.canvas)
        self.assertIsNone(win.active)
        self.assertFalse(win.doc.marks)
        self.drop(self.seal,win.card)
        self.assertTrue(win.active)
        win.next_btn.click()
        self.assertEqual(win.page,1)
        win.zoom_in.click()
        self.flush()
        canvas = win.canvas
        view = canvas.viewport()
        v = canvas.verticalScrollBar()
        v.setValue(88)
        pt = view.rect().center()
        pos = canvas.doc_point(QPointF(pt))
        QTest.mouseClick(view,LEFT,NO,pt)
        one, = win.doc.marks
        self.assertEqual(one.page if hasattr(one,'page') else one.start,1)
        self.assertAlmostEqual(one.x,pos.x())
        self.assertAlmostEqual(one.y,pos.y())
        QTest.mousePress(view, LEFT, NO, pt)
        target = pt+QPoint(42,35)
        QTest.mouseMove(view,target)
        QTest.mouseRelease(view,LEFT,NO,target)
        self.flush()
        moved, = win.doc.marks
        self.assertAlmostEqual(moved.x-one.x,42/canvas.scale)
        self.assertAlmostEqual(moved.y-one.y,35/canvas.scale)
        win.undo_btn.click()
        self.assertEqual(win.doc.marks,(one,))
        win.redo_btn.click()
        self.assertEqual(win.doc.marks,(moved,))
        win.width_opt.field.setValue(32)
        win.rotation.slider.setValue(-27)
        win.opacity.slider.setValue(89)
        self.assertEqual(win.doc.marks[0].angle,-27)
        win.remove_btn.click()
        self.assertFalse(win.doc.marks)
        win.undo_btn.click()
        self.assertEqual(len(win.doc.marks),1)
        win.prev_btn.click()
        self.assertEqual(win.page,0)
        real = self.path/'签章结果.pdf'
        with patch("main.confirm_export",return_value=True), \
                patch.object(QFileDialog,'getSaveFileName',return_value=(str(real), FORMATS['PDF'])):
            win.save_btn.click()
        self.assertTrue(real.exists())
        self.assertEqual(self.source.read_bytes(),(PUBLIC/'example.pdf').read_bytes())
        pdf = PdfReader(real)
        self.assertEqual(len(pdf.pages),3)
        self.assertIn("服务费用",pdf.pages[1].extract_text())
        x,y = round(moved.x),round(moved.y)
        r,g,b = render_pdf(real,1).getpixel((x,y))
        self.assertGreater(g,max(r,b)+45)
        with self.assertRaises(ValueError):
            win.write_copy(self.source,'PDF')

    def test_seam_over_range(self):
        win = self.win
        win.load_seal(self.seal)
        win.load_doc(self.source)
        self.assertEqual(win.names[win.active],self.seal.name)
        win.tabs[1].click()
        win.position.slider.setValue(34)
        win.apply_btn.click()
        self.flush()
        m, = win.doc.marks
        self.assertTrue(m.seam)
        self.assertEqual((m.start,m.end),(0,2))
        self.assertAlmostEqual(m.y,.34)
        self.assertFalse(win.apply_btn.isVisible())
        self.assertTrue(win.tabs[0].isChecked())
        dest = self.path/'骑缝.pdf'
        win.write_copy(dest,"PDF")
        self.assertEqual(len(PdfReader(dest).pages),3)
        for i in range(3):
            r,g,b = render_pdf(dest,i).getpixel((583,286))
            self.assertEqual(max(range(3),key=lambda j:(r,g,b)[j]),i)
        piece = m.piece(win.doc,win.page)
        pos = win.canvas.rect_on_screen().topLeft()+QPointF(piece["x"],piece["y"])*win.canvas.scale
        QTest.mouseClick(win.canvas.viewport(),LEFT,NO,pos.toPoint())
        self.assertEqual(win.selected,m.key)
        win.sides[0].click()
        win.first.setValue(2)
        win.position.set(61)
        self.assertEqual(win.page,1)
        self.assertFalse(win.doc.marks[0].right)
        win.write_copy(dest,"PDF")
        self.assertEqual(render_pdf(dest,0).getpixel((8,514)),(255,255,255))
        self.assertEqual(render_pdf(dest,1).getpixel((8,514)),(255,0,0))
        self.assertEqual(render_pdf(dest,2).getpixel((50,514)),(0,0,255))
        win.clear_btn.click()
        self.assertFalse(win.doc.marks)
        win.undo_btn.click()
        self.assertTrue(win.doc.marks[0].seam)

    def test_image_output_and_real_controls(self):
        win = self.win
        src = self.path/'空白照片.jpg'
        Image.new("RGB",(1260,880),"white").save(src)
        with patch.object(QFileDialog,'getOpenFileName',side_effect=[(str(src),''),(str(self.seal),'')]):
            win.open_btn.click()
            win.upload_btn.click()
        self.flush()
        self.assertFalse(win.tabs[1].isEnabled())
        self.assertTrue(win.toggle.isChecked())
        self.assertGreater(win.width_opt.field.lineEdit().width(),60)
        self.assertGreater(win.pageno.lineEdit().width(),30)
        view = win.canvas.viewport()
        QTest.mouseClick(view,LEFT,NO,view.rect().center())
        win.toggle.click()
        self.assertFalse(win.toggle.isChecked())
        m, = win.doc.marks
        for kind in ('PNG','JPEG','PDF'):
            out = self.path/('盖章图片.'+kind.lower())
            win.write_copy(out,kind)
            if kind=='PDF':
                self.assertEqual(len(PdfReader(out).pages),1)
            else:
                with Image.open(out) as img:
                    self.assertEqual(img.size,(1260,880))
                    self.assertGreater(img.getpixel((round(m.x),round(m.y)))[1],100)

    def test_flip_undo_and_layout(self):
        win = self.win
        win.resize(1000,640)
        win.tabs[1].click()
        self.flush()
        self.assertTrue(win.apply_btn.isVisibleTo(win))
        pt = win.apply_btn.mapTo(win,win.apply_btn.rect().center())
        self.assertTrue(win.rect().contains(pt))
        win.toggle_pages()
        self.assertTrue(win.left.isHidden())
        win.toggle_pages()
        win.fit_btn.click()
        self.flush()
        self.assertEqual(win.canvas.verticalScrollBar().maximum(),0)
        win.pageno.setValue(3)
        win.pageno.editingFinished.emit()
        self.assertEqual(win.page,2)
        self.assertFalse(win.next_btn.isEnabled())

    def test_disclosures_and_brand(self):
        win = self.win
        if BRAND_IMAGE.is_file():
            self.assertIn(BRAND,win.windowTitle())
        self.assertTrue(win.notice_btn.isVisible())
        self.assertIn(SCOPE,win.windowTitle())
        self.assertIn("使用说明",win.notice_btn.text())
        win.resize(1000,640)
        self.flush()
        self.assertTrue(win.scope.isVisible())
        dialog = NoticeDialog(win)
        tabs = {dialog.tabs.tabText(i):dialog.tabs.widget(i) for i in range(dialog.tabs.count())}
        self.assertEqual(set(tabs),{"使用说明","风险提示","使用许可","品牌说明","第三方组件"})
        for title,term in [("使用说明","骑缝章"),("风险提示","完整的印章"),
                           ("使用许可","禁止商用"),("品牌说明","玄枢Ai")]:
            body = tabs[title]
            self.assertTrue(body.isReadOnly())
            self.assertIn(term,body.toPlainText())
        self.assertEqual(tabs["使用许可"].toPlainText().strip(),(ROOT/"LICENSE").read_text("utf8").strip())
        self.assertIn("pypdfium2",dialog.components.toPlainText())
        for term in ("LGPL-3.0.txt","pypdf-7.4.2.txt","PDFium-152.0.7947.0-freetype.txt"):
            i = dialog.selector.findText(term)
            self.assertGreater(i,0)
            dialog.selector.setCurrentIndex(i)
            self.assertGreater(len(dialog.components.toPlainText()),200)
            self.assertNotIn("\ufffd",dialog.components.toPlainText())
        dialog.close()
        with patch.object(QMessageBox,'exec',return_value=0):
            self.assertFalse(confirm_export(win))
        box = win.findChildren(QMessageBox)[-1]
        self.assertEqual(box.defaultButton().text(),'取消')
        self.assertIn('完整印章',box.informativeText())
        self.assertIn('禁止商用',box.informativeText())

    def test_consent_requires_an_explicit_choice(self):
        gate = NoticeDialog(startup=True)
        gate.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen,True)
        gate.show()
        self.flush()
        self.assertFalse(gate.proceed.isEnabled())
        self.assertFalse(gate.consent.isChecked())
        gate.accept()
        self.assertTrue(gate.isVisible())
        gate.consent.click()
        self.assertTrue(gate.proceed.isEnabled())
        gate.consent.click()
        self.assertFalse(gate.proceed.isEnabled())
        gate.consent.click()
        QTest.keyClick(gate,Qt.Key.Key_Escape)
        self.assertEqual(gate.result(),NoticeDialog.DialogCode.Rejected)
        gate = NoticeDialog(startup=True)
        gate.consent.click()
        gate.proceed.click()
        self.assertEqual(gate.result(),NoticeDialog.DialogCode.Accepted)

    def test_rejecting_startup_skips_command_line_file_and_library(self):
        with patch.object(NoticeDialog,"exec",return_value=NoticeDialog.DialogCode.Rejected), \
                patch("main.MainWindow") as window:
            self.assertEqual(launch(self.app,[str(self.source)]),0)
            window.assert_not_called()

    def test_export_checks_every_copy_including_repeated_exports(self):
        win = self.win
        out = self.path/'result.pdf'
        win.load_doc(self.source)
        win.load_seal(self.seal)
        win.tabs[1].click()
        win.apply_btn.click()
        with patch('main.confirm_export',side_effect=[False,True,True,True,False]) as check, \
                patch.object(QFileDialog,'getSaveFileName',return_value=(str(out),FORMATS['PDF'])) as pick:
            self.assertFalse(win.save())
            self.assertFalse(out.exists())
            pick.assert_not_called()
            self.assertTrue(win.save())
            self.assertTrue(win.save())
            self.assertEqual(check.call_count,3)
            win.load_seal(self.seal)
            win.tabs[1].click()
            win.apply_btn.click()
            self.assertTrue(win.save())
            self.assertEqual(check.call_count,4)
            win.load_doc(self.source)
            win.place(QPointF(100,200))
            self.assertFalse(win.save())
            self.assertEqual(check.call_count,5)

    def test_demo_has_no_real_company_or_brand_overlay(self):
        win = self.win
        for data in (win.doc.data,win.doc.export(win.pngs,'PDF')):
            pdf = PdfReader(BytesIO(data))
            self.assertFalse(pdf.metadata and pdf.metadata.author)
            for page in pdf.pages:
                text=page.extract_text()
                self.assertIn("仅供演示",text)
                self.assertNotIn("有限公司",text)
                self.assertNotIn(BRAND,text)
            self.assertFalse(len(pdf.attachments))
        self.assertNotIn(BRAND_IMAGE.name,win.names.values())
        self.assertEqual(set(win.pngs),{"example"})
        win.load_seal(self.seal)
        self.assertNotIn("example",win.images)
        self.assertEqual(win.doc.saved,())
        win.place(QPointF(240,310))
        with patch.object(QMessageBox,"exec",return_value=0):
            self.assertFalse(win.confirm_leave())


if __name__=="__main__":
    unittest.main()

