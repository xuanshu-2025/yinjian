# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Exercise the actual desktop controls with synthetic artwork and a temporary store."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'.build-deps'),str(ROOT/'src')]
if sys.platform != 'win32':
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from pdf_checks import blank_pdf, render_pdf
from PIL import Image, ImageDraw
from PySide6.QtCore import Qt, QPointF, QMimeData, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QApplication, QMessageBox
from main import MainWindow, STYLE, PUBLIC
from seal_store import SealStore, SLOTS
from seal_library import SaveDialog


@unittest.skipUnless(os.name=='nt','Requires Windows DPAPI')
class LibraryDesktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = SealStore(self.root/'测试印鉴库')
        self.files = {}
        self.colors = {'company':(202,15,45),'legal':(10,105,220),'finance':(0,127,51)}
        for slot,color in self.colors.items():
            img = Image.new("RGB",(140,130),"white")
            ImageDraw.Draw(img).rectangle((15,15,125,115),fill=color)
            self.files[slot] = self.root/(slot+'.png')
            img.save(self.files[slot])
        self.pdf = self.root/'待盖章.pdf'
        self.pdf.write_bytes(blank_pdf([(600,800)]*3))
        self.start()
        self.warn = patch.object(QMessageBox,"warning",return_value=0)
        self.messages = self.warn.start()
        self.addCleanup(self.warn.stop)

    def start(self):
        self.win = MainWindow(SealStore(self.store.root))
        self.win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen,True)
        self.win.resize(1280,800)
        self.win.show()
        self.lib = self.win.library
        self.app.processEvents()

    def stop(self):
        self.win.doc.saved = self.win.doc.marks
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()

    def tearDown(self):
        self.stop()
        self.messages.assert_not_called()

    def add(self,slot):
        with patch.object(self.win,'seal_path',return_value=self.files[slot]), \
             patch.object(SaveDialog,'exec',return_value=SaveDialog.Accepted):
            self.lib.buttons[slot].click()
        self.assertEqual(self.lib.current(),slot)
        self.assertTrue(self.store.exists(slot))

    def test_restart_switch_mix_and_render(self):
        for slot in SLOTS:
            self.add(slot)
        self.stop()
        for p in self.files.values():
            p.unlink()
        self.start()
        self.assertIsNone(self.lib.current())
        self.assertEqual(self.win.active,'example')
        self.win.load_doc(self.pdf)
        self.assertIsNone(self.win.active)
        for i,slot in enumerate(SLOTS):
            self.lib.buttons[slot].click()
            self.assertIsNone(self.win.selected)
            self.assertEqual(self.win.seal_name.text(),SLOTS[slot])
            self.assertTrue(self.lib.saved.isVisible())
            self.win.place(QPointF(120+i*180,260))
        self.lib.buttons['finance'].click()
        self.win.tabs[1].click()
        self.win.apply_btn.click()
        self.assertEqual(len({m.image for m in self.win.doc.marks}),3)
        out=self.root/'three.pdf'
        self.win.write_copy(out,'PDF')
        pix = render_pdf(out)
        for i,color in enumerate(self.colors.values()):
            self.assertEqual(pix.getpixel((120+i*180,260)),color)
        for page in range(3):
            self.assertEqual(render_pdf(out,page).getpixel((580,400)),self.colors['finance'])
        self.win.load_doc(PUBLIC/'example.pdf')
        self.lib.buttons['company'].click()
        self.assertEqual(self.lib.current(),'company')
        self.assertFalse(self.win.doc.marks)

    def test_temporary_then_explicit_save_or_cancel(self):
        self.assertFalse(self.lib.save_btn.isVisible())
        self.win.load_seal(self.files['legal'])
        self.assertTrue(self.lib.save_btn.isVisible())
        self.assertFalse(self.store.root.exists())
        with patch.object(SaveDialog,'exec',return_value=SaveDialog.Rejected):
            self.lib.save_btn.click()
        self.assertFalse(self.store.root.exists())
        def review(dialog):
            dialog.types[1].click()
            dialog.white.click()
            dialog.commit_btn.click()
            return dialog.result()
        with patch.object(SaveDialog,'exec',review):
            self.lib.save_btn.click()
        self.assertEqual(self.lib.current(),'legal')
        self.assertFalse(self.store.load('legal')[1])
        self.assertFalse(self.store.exists('company'))
        self.assertFalse(self.win.toggle.isChecked())
        self.win.toggle.click()
        self.assertFalse(self.store.load('legal')[1])
        self.assertTrue(self.lib.save_btn.isVisible())
        self.lib.buttons['legal'].click()
        self.assertFalse(self.win.toggle.isChecked())

    def test_cancel_replace_delete_and_undo_do_not_change_placed_art(self):
        self.add('company')
        self.win.place(QPointF(250,235))
        original = self.win.doc.marks[0]
        original_png = self.win.pngs[original.image]
        first = self.store.load('company')
        with patch.object(SaveDialog,'exec',return_value=SaveDialog.Accepted), \
             patch.object(self.win,'seal_path',return_value=self.files['legal']), \
             patch('seal_library.confirm_change',side_effect=[False,True,False,True]):
            self.lib.replace_btn.click()
            self.assertEqual(self.store.load('company'),first)
            self.lib.replace_btn.click()
            self.assertNotEqual(self.store.load('company'),first)
            self.win.place(QPointF(470,235))
            self.lib.delete_btn.click()
            self.assertTrue(self.store.exists('company'))
            self.lib.delete_btn.click()
        self.assertFalse(self.store.exists('company'))
        self.assertIsNone(self.win.active)
        self.assertEqual(len(self.win.doc.marks),2)
        self.assertEqual(self.win.pngs[original.image],original_png)
        self.win.undo()
        self.assertEqual(self.win.doc.marks,(original,))
        self.win.undo(True)
        self.assertEqual(len(self.win.doc.marks),2)
        self.assertFalse(self.store.exists('company'))
        self.win.write_copy(self.root/'original.pdf','PDF')
        pix = render_pdf(self.root/'original.pdf')
        self.assertEqual(pix.getpixel((250,235)),self.colors['company'])
        self.assertEqual(pix.getpixel((470,235)),self.colors['legal'])

    def test_drop_to_named_slot_and_use_on_image(self):
        source=self.root/'blank.png'
        Image.new('RGB',(600,800),'white').save(source)
        self.win.load_doc(source)
        self.app.processEvents()
        btn=self.lib.buttons['finance']
        pos=btn.mapTo(self.win,btn.rect().center())
        mime=QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.files['finance']))])
        params=(Qt.DropAction.CopyAction,mime,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier)
        drag=QDragEnterEvent(pos,*params)
        drop=QDropEvent(QPointF(pos),*params)
        with patch.object(SaveDialog,'exec',return_value=SaveDialog.Accepted):
            QApplication.sendEvent(self.win,drag)
            QApplication.sendEvent(self.win,drop)
        self.assertTrue(drop.isAccepted())
        self.assertEqual(self.lib.current(),'finance')
        self.win.place(QPointF(290,125))
        self.add('legal')
        self.win.place(QPointF(290,420))
        out=self.root/'two.png'
        self.win.write_copy(out,'PNG')
        with Image.open(out) as img:
            self.assertEqual(img.getpixel((290,125))[:3],self.colors['finance'])
            self.assertEqual(img.getpixel((290,420))[:3],self.colors['legal'])

    def test_save_failure_keeps_previous_slot_and_selection(self):
        self.add('company')
        old=self.store.load('company')
        self.win.load_seal(self.files['finance'])
        active=self.win.active
        with patch.object(self.lib.store,'save',side_effect=OSError('拒绝访问')), \
             patch.object(SaveDialog,'exec',return_value=SaveDialog.Accepted), \
             patch('seal_library.confirm_change',return_value=True):
            self.assertFalse(self.lib.import_slot('company',self.files['legal']))
        self.assertEqual(self.store.load('company'),old)
        self.assertEqual(self.win.active,active)
        self.messages.assert_called_once()
        self.messages.reset_mock()


if __name__=='__main__':
    unittest.main()

