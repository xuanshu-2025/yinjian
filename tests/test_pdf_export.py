# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
import math
import unittest
from io import BytesIO

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    DecodedStreamObject, DictionaryObject, NameObject, NumberObject, RectangleObject,
)

from pdf_checks import blank_pdf, pdf_bytes, render_pdf
from src.pdf_export import export_stamped_pdf


WHITE = (255, 255, 255)
TOP = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (0, 0, 0)]
BOTTOM = [WHITE, (255, 0, 255), (0, 255, 255), (255, 255, 0)]


def _seal():
    # Asymmetric pattern makes a reversed strip or rotated stamp easy to detect.
    image = Image.new("RGBA", (4, 2))
    image.putdata([*TOP, (0, 0, 0, 0), *BOTTOM[1:]])
    data = BytesIO()
    image.resize((80, 40), Image.Resampling.NEAREST).save(data, format="PNG")
    return data.getvalue()


IMAGES = {"seal": _seal()}
MARK = dict(page=0, imageId="seal", width=80, height=40, x=70, y=76)


def _add_text(page):
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F0"): font})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F0 11 Tf 84 232 Td (Original text) Tj ET")
    page.replace_contents(stream)


class PdfExportTests(unittest.TestCase):
    def test_rotated_cropped_pages_and_transparency(self):
        marks = []
        sizes = [(320,220), (220,320), (320,220), (440,640)]
        writer = PdfWriter()
        for number, rotation in enumerate([0, 90, 180, 270]):
            page = writer.add_blank_page(width=400, height=300)
            page.cropbox = RectangleObject((24, 32, 344, 252))
            _add_text(page)
            page.rotate(rotation)
            if number == 3:
                page[NameObject("/UserUnit")] = NumberObject(2)
            base = dict(MARK, page=number)
            marks.extend([
                dict(base, x=sizes[number][0] - 10, y=170, slice=dict(index=number, count=4)),
                dict(base, rotation=90),
                dict(base, x=140, opacity=0.5),
            ])
        source = pdf_bytes(writer)

        result = export_stamped_pdf(source, IMAGES, marks)
        doc = PdfReader(BytesIO(result))
        before = PdfReader(BytesIO(source))
        self.assertEqual(len(doc.pages), 4)
        refs = set()
        for number, page in enumerate(doc.pages):
            with self.subTest(page=number):
                original = before.pages[number]
                self.assertEqual(page.mediabox, original.mediabox)
                self.assertEqual(page.rotation, original.rotation)
                self.assertEqual(page.cropbox, original.cropbox)
                self.assertEqual(page.user_unit, original.user_unit)
                self.assertEqual(page.extract_text().strip(), "Original text")
                refs.update(item.indirect_reference.idnum for item in page.images)
                pix = render_pdf(result, number)
                self.assertEqual(pix.size, sizes[number])
                self.assertEqual(pix.getpixel((pix.width - 10, 160)), TOP[number])
                self.assertEqual(pix.getpixel((pix.width - 10, 180)), BOTTOM[number])
                self.assertEqual(pix.getpixel((pix.width - 23, 160)), WHITE)
                for col in range(4):
                    self.assertEqual(pix.getpixel((80, 46 + col * 20)), TOP[col])
                    self.assertEqual(pix.getpixel((60, 46 + col * 20)), BOTTOM[col])
                r, g, b = pix.getpixel((110, 66))
                self.assertGreaterEqual(r, 253)
                self.assertAlmostEqual(g, 127, delta=2)
                self.assertEqual(g, b)
        self.assertEqual(len(refs), 2)  # One per opacity, shared across all pages.

    def test_non_integer_angles(self):
        writer = PdfWriter()
        for rotation in [0, 90, 180, 270]:
            writer.add_blank_page(width=200, height=180).rotate(rotation)
        source = pdf_bytes(writer)
        angles = [-31.5, 47.25, 105.5, -9.75]
        marks = [dict(MARK, page=i, rotation=a) for i, a in enumerate(angles)]
        result = export_stamped_pdf(source, IMAGES, marks)
        pages = PdfReader(BytesIO(result)).pages
        with Image.open(BytesIO(IMAGES["seal"])) as original:
            expected = original.tobytes()
        for number, angle in enumerate(angles):
            self.assertEqual(pages[number].images[0].image.convert("RGBA").tobytes(), expected)
            pix = render_pdf(result, number)
            radians = math.radians(angle)
            c, s = math.cos(radians), math.sin(radians)
            for col, color in enumerate(TOP):
                x = -30 + col * 20
                px, py = 70 + c * x + s * 10, 76 + s * x - c * 10
                # PDFium rounds rotated soft masks by up to two RGB levels.
                sample = pix.getpixel((round(px), round(py)))
                for actual, channel in zip(sample, color, strict=True):
                    self.assertAlmostEqual(actual, channel, delta=2)

    def test_seven_slices_reassemble_even_when_pixel_width_is_indivisible(self):
        source = blank_pdf([(200, 100)] * 8)
        base = dict(MARK, width=140, height=70, y=50)
        marks = [dict(base, page=i, x=190, slice=dict(index=i, count=7)) for i in range(7)]
        marks.append(dict(base, page=7, x=70))
        result = export_stamped_pdf(source, IMAGES, marks)
        whole = render_pdf(result, 7)
        for i in range(7):
            part = render_pdf(result, i)
            for y in (23, 69):
                self.assertEqual(part.getpixel((178, y)), WHITE)
                for x in (1, 8, 12, 18):
                    self.assertEqual(part.getpixel((180 + x, y)), whole.getpixel((i * 20 + x, y)))

    def test_empty_and_invalid_marks(self):
        source = blank_pdf([(595, 842)])
        self.assertEqual(export_stamped_pdf(source, {}, []), source)
        for invalid in (
            dict(imageId="missing"), dict(page=-1), dict(page=1),
            dict(slice=dict(index=2, count=2)), dict(opacity=1.1), dict(width=0),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                export_stamped_pdf(source, IMAGES, [{**MARK, **invalid}])

    def test_second_export_preserves_existing_artwork_and_original_transforms(self):
        writer = PdfWriter()
        page = writer.add_blank_page(300, 250)
        stream = DecodedStreamObject()
        # An un-restored page transform may not move newly added stamps.
        stream.set_data(b"1 0 0 1 10 100 cm 0 0 1 rg 0 0 20 20 re f")
        page.replace_contents(stream)
        first = export_stamped_pdf(pdf_bytes(writer), IMAGES, [MARK])
        other_ink = BytesIO()
        Image.new("RGB", (32, 32), "green").save(other_ink, "PNG")
        second = export_stamped_pdf(first, {"seal": other_ink.getvalue()}, [dict(MARK, x=200)])
        pix = render_pdf(second)
        self.assertEqual(pix.getpixel((20, 140)), (0, 0, 255))
        self.assertEqual(pix.getpixel((40, 66)), TOP[0])
        self.assertEqual(pix.getpixel((200, 76)), (0, 128, 0))


if __name__ == "__main__":
    unittest.main()
