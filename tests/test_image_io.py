# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Pixel checks for the local image workflow, without opening a window."""

from io import BytesIO
import unittest

from pypdf import PdfReader
from PIL import Image

from pdf_checks import render_pdf
from src.image_io import export_stamped_image, load_image, prepare_seal


def encode(im, fmt="PNG", **opts):
    out = BytesIO()
    im.save(out, format=fmt, **opts)
    return out.getvalue()


def mark(**values):
    return dict(page=0, imageId="A", x=32, y=24, width=24, height=12,
                rotation=0, opacity=1) | values


class TestImageIO(unittest.TestCase):
    def test_formats_and_orientation(self):
        src = Image.new("RGB", (18, 10), "teal")
        for fmt in ("JPEG", "PNG", "BMP", "WEBP", "TIFF"):
            with self.subTest(fmt=fmt):
                im = load_image(encode(src, fmt))
                self.assertEqual((im.mode, im.size), ("RGBA", (18, 10)))
        exif = Image.Exif()
        exif[274] = 6
        im = load_image(encode(src, "JPEG", exif=exif))
        self.assertEqual(im.size, (10, 18))
        self.assertFalse(im.info)

    def test_invalid_images(self):
        with self.assertRaises(ValueError):
            load_image(b"damaged")
        page = Image.new("RGB", (20, 20))
        with self.assertRaisesRegex(ValueError, "多帧"):
            load_image(encode(page, "TIFF", save_all=True, append_images=[page]))
        with self.assertRaisesRegex(ValueError, "可见"):
            prepare_seal(encode(Image.new("RGB", (80, 80), "white")))

    def test_remove_paper_respects_color_and_alpha(self):
        im = Image.new("RGBA", (22, 16), "white")
        im.putpixel((4, 3), (217, 16, 51, 255))
        im.putpixel((12, 11), (17, 22, 225, 155))
        im.putpixel((8, 7), (255, 165, 165, 255))
        src = encode(im)
        cut = load_image(prepare_seal(src))
        self.assertEqual(cut.size, (9, 9))
        self.assertEqual(cut.getpixel((0, 0)), (217, 16, 51, 255))
        self.assertEqual(cut.getpixel((8, 8)), (17, 22, 225, 155))
        self.assertEqual(cut.getpixel((3, 3))[3], 0)
        self.assertTrue(0 < cut.getpixel((4, 4))[3] < 255)
        flat = Image.new("RGB", cut.size, "white")
        flat.paste(cut, mask=cut.getchannel("A"))
        self.assertLessEqual(abs(flat.getpixel((4, 4))[1] - 165), 1)
        uncut = load_image(prepare_seal(src, remove_white=False))
        self.assertEqual(uncut.tobytes(), im.tobytes())
        wide = prepare_seal(encode(Image.new("RGB", (5000, 500), "red")))
        self.assertLessEqual(load_image(wide).width, 2048)

    def test_rotate_and_clip(self):
        original = Image.new("RGBA", (64, 48))
        split = Image.new("RGB", (24, 12), "red")
        split.paste("blue", (12, 0, 24, 12))
        images = {"A": encode(split)}
        stamped = load_image(export_stamped_image(
            original, images, [mark(rotation=90, opacity=0.5)], "PNG"))
        self.assertEqual(stamped.getbbox(), (26, 12, 38, 36))
        self.assertEqual(stamped.getpixel((32, 14)), (255, 0, 0, 128))
        self.assertEqual(stamped.getpixel((32, 32)), (0, 0, 255, 128))
        self.assertIsNone(original.getbbox())
        clipped = load_image(export_stamped_image(
            original, images, [mark(x=0, y=0), mark(x=-90)], "PNG"))
        self.assertEqual(clipped.getbbox(), (0, 0, 12, 6))
        self.assertEqual(clipped.getpixel((3, 3)), (0, 0, 255, 255))
        angled = load_image(export_stamped_image(
            original, images, [mark(rotation=45)], "PNG"))
        self.assertEqual(angled.getpixel((27, 19))[:3], (255, 0, 0))
        self.assertEqual(angled.getpixel((37, 29))[:3], (0, 0, 255))

    def test_export_jpeg_and_pdf(self):
        original = Image.new("RGBA", (96, 192))
        images = {"A": encode(Image.new("RGB", (120, 120), "red"))}
        marks = [mark(x=48, y=96, width=48, height=48)]
        jpeg = load_image(export_stamped_image(original, images, marks, "JPEG"))
        self.assertEqual(jpeg.size, original.size)
        self.assertEqual(jpeg.getpixel((0, 0)), (255, 255, 255, 255))
        self.assertGreater(jpeg.getpixel((48, 96))[0], 250)
        self.assertLess(jpeg.getpixel((48, 96))[1], 5)
        data = export_stamped_image(original, images, marks, "PDF")
        pdf = PdfReader(BytesIO(data))
        self.assertEqual(len(pdf.pages), 1)
        self.assertEqual(tuple(pdf.pages[0].cropbox), (0, 0, 72, 144))
        pix = render_pdf(data, dpi=96)
        self.assertEqual(pix.size, original.size)
        self.assertEqual(pix.getpixel((48, 96)), (255, 0, 0))
        self.assertEqual(pix.getpixel((0, 0)), (255, 255, 255))


if __name__ == "__main__":
    unittest.main()
