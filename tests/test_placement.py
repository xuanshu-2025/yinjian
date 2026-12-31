# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Regression cases for physical widths and button-only seam stamping."""
from io import BytesIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'.build-deps'), str(ROOT/'src')]
if sys.platform != 'win32':
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, NumberObject, RectangleObject
from pdf_checks import blank_pdf, pdf_bytes, render_pdf
from PIL import Image
from PySide6.QtCore import Qt, QPointF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from main import MainWindow, STYLE
from model import Document, PT_MM
from preview import raster
from seal_store import SealStore


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.pdf = self.root/'sample.pdf'
        self.pdf.write_bytes(blank_pdf([(600,800)]*3))
        self.win = MainWindow(SealStore(self.root/'seals'))
        self.win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen,True)
        self.win.resize(1280,800)
        self.win.show()
        self.win.load_doc(self.pdf)
        self.app.processEvents()
        self.samples = {}
        for slot,color in {'company':'red','finance':'blue','legal':'green'}.items():
            buf = BytesIO()
            Image.new('RGB',(200,200),color).save(buf,'PNG')
            self.samples[slot] = buf.getvalue()

    def tearDown(self):
        self.win.doc.saved = self.win.doc.marks
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()

    def choose(self,slot):
        self.win.library.activate(slot,self.samples[slot],False)

    def test_rotated_preview_and_reopen_with_custom_units(self):
        writer = PdfWriter()
        page = writer.add_blank_page(400,300)
        page.cropbox = RectangleObject((24,32,344,252))
        page.rotate(90)
        page[NameObject('/UserUnit')] = NumberObject(2)
        source = self.root/'rotated.pdf'
        source.write_bytes(pdf_bytes(writer))
        self.win.load_doc(source)
        self.assertEqual(self.win.doc.size(0),(440,640))
        self.choose('company')
        self.win.place(QPointF(220,330))
        target = self.root/'stamped.pdf'
        self.win.write_copy(target,'PDF')
        self.win.load_doc(target)
        self.assertFalse(self.win.doc.marks)
        pix = raster(self.win.doc,0,1)
        self.assertEqual((pix.width(),pix.height()),(440,640))
        self.assertEqual(pix.pixelColor(220,330).getRgb()[:3],(255,0,0))
        self.assertEqual(pix.pixelColor(280,330).getRgb()[:3],(255,255,255))

    def test_reject_encrypted_before_preview(self):
        writer = PdfWriter()
        writer.add_blank_page(300,400)
        writer.encrypt("test-document")
        path = self.root/'encrypted.pdf'
        path.write_bytes(pdf_bytes(writer))
        with self.assertRaisesRegex(ValueError,'加密'):
            Document(path)

    def test_image_widths_use_source_dpi_or_96(self):
        win = self.win
        src = self.root/'sheet.png'
        sheet = Image.new('RGB',(1200,1000),'white')
        sheet.save(src,dpi=(254,254))
        win.load_doc(src)
        for i,(slot,px) in enumerate([('company',400),('legal',200),('finance',380)]):
            self.choose(slot)
            self.assertEqual(win.width_opt.value(),px)
            win.place(QPointF(210+390*i,400))
        self.assertEqual([m.width for m in win.doc.marks],[400,200,380])
        for kind in ('PNG','JPEG'):
            with Image.open(BytesIO(win.doc.export(win.pngs,kind))) as output:
                self.assertAlmostEqual(output.info['dpi'][0],254,delta=.1)
                self.assertEqual(output.size,sheet.size)
        page = PdfReader(BytesIO(win.doc.export(win.pngs,'PDF'))).pages[0]
        self.assertAlmostEqual(page.cropbox.width*page.user_unit/PT_MM,120,delta=.01)
        win.doc.saved = win.doc.marks
        sheet.save(src)
        win.load_doc(src)
        self.assertEqual(win.width_opt.value(),round(38*96/25.4))

    def test_slot_widths_and_export(self):
        win=self.win
        sizes=[('company',40),('legal',20),('finance',38)]
        for i,(slot,mm) in enumerate(sizes):
            self.choose(slot)
            self.assertEqual(win.width_opt.value(),mm,slot)
            win.place(QPointF(125+i*170,180))
        self.assertEqual([round(m.width/PT_MM,3) for m in win.doc.marks],[40,20,38])
        # At 254 dpi one millimetre occupies ten pixels.
        im = render_pdf(win.doc.export(win.pngs,'PDF'),dpi=254)
        for i,(_,mm) in enumerate(sizes):
            x = round((125+i*170)/PT_MM*10)
            y = round(180/PT_MM*10)
            strip = im.crop((x-240,y,x+240,y+1))
            self.assertAlmostEqual(sum(c!=(255,255,255) for c in strip.get_flattened_data()),mm*10,delta=2)
        win.doc.saved=win.doc.marks
        win.load_doc(self.pdf)
        self.assertEqual(win.width_opt.value(),38)

    def test_custom_width_is_not_retroactive(self):
        win=self.win
        self.choose('legal')
        win.width_opt.set(24)
        win.place(QPointF(110,150))
        self.choose('finance')
        win.place(QPointF(340,150))
        self.assertAlmostEqual(win.doc.marks[0].width/PT_MM,24)
        self.assertAlmostEqual(win.doc.marks[1].width/PT_MM,38)
        win.select(win.doc.marks[0])
        self.assertEqual(win.width_opt.value(),24)
        win.place(QPointF(300,330))
        self.assertAlmostEqual(win.doc.marks[-1].width/PT_MM,24)

    def test_button_applies_one_group_then_returns_to_normal(self):
        win=self.win
        self.choose('finance')
        key=win.active
        win.rotation.set(15)
        win.tabs[1].click()
        win.first.setValue(2)
        win.position.set(63)
        win.apply_btn.click()
        seam,=win.doc.marks
        self.assertTrue(seam.seam)
        self.assertEqual((seam.start,seam.end,seam.y),(1,2,.63))
        self.assertEqual(win.page,1)
        self.assertFalse(win.seam)
        self.assertTrue(win.tabs[0].isChecked())
        self.assertIsNone(win.selected)
        self.assertFalse(win.apply_btn.isVisible())
        self.assertEqual(win.active,key)
        self.assertAlmostEqual(seam.width/PT_MM,38)
        self.assertEqual(seam.angle,0)
        win.apply_btn.click()  # a stray signal from the now hidden button
        for pos in (QPointF(150,220),QPointF(350,220)):
            win.place(pos)
        self.assertEqual([m.seam for m in win.doc.marks],[True,False,False])
        self.assertTrue(all(m.image==key for m in win.doc.marks))
        self.assertEqual(win.doc.marks[-1].angle,15)
        win.undo()
        win.undo()
        self.assertEqual(win.doc.marks,(seam,))
        win.undo()
        self.assertFalse(win.doc.marks)

    def test_canvas_never_adds_seam_in_settings_or_while_editing(self):
        win=self.win
        self.choose('legal')
        win.tabs[1].click()
        win.first.setValue(2)
        # Page 1 is outside the seam range but can still receive a normal mark.
        pt=QPointF(185,190)
        self.assertFalse(win.new_mark(pt,preview=True).seam)
        def click(point):
            self.app.processEvents()
            view=win.canvas
            pos=(view.rect_on_screen().topLeft()+point*view.scale).toPoint()
            QTest.mouseClick(view.viewport(),Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,pos)
        click(pt)
        self.assertEqual([m.seam for m in win.doc.marks],[False])
        win.tabs[1].click()
        win.position.set(30)
        win.apply_btn.click()
        seam=win.doc.marks[-1]
        self.assertTrue(seam.seam)
        win.select(seam)
        win.position.set(37)
        click(QPointF(340,150))
        self.assertEqual([m.seam for m in win.doc.marks],[False,True,False])
        self.assertAlmostEqual(win.doc.marks[1].y,.37)
        self.assertEqual(win.doc.marks[-1].image,seam.image)
        self.assertFalse(win.seam)

