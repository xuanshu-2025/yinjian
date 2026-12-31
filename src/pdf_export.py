# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Lossless PDF image objects, seam clipping and placement in displayed points."""

from collections import defaultdict
from io import BytesIO
from math import cos, isfinite, radians, sin

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NullObject, NumberObject,
)


def _write(writer):
    result = BytesIO()
    writer.write(result)
    return result.getvalue()


def _image_object(writer, image, mask=None):
    """Register an RGB image or an 8-bit grayscale soft mask, without JPEG loss."""
    stream = DecodedStreamObject()
    stream.set_data(image.tobytes())
    stream.update({
        NameObject("/Type"): NameObject("/XObject"),
        NameObject("/Subtype"): NameObject("/Image"),
        NameObject("/Width"): NumberObject(image.width),
        NameObject("/Height"): NumberObject(image.height),
        NameObject("/BitsPerComponent"): NumberObject(8),
        NameObject("/ColorSpace"): NameObject("/DeviceGray" if image.mode == "L" else "/DeviceRGB"),
    })
    if mask is not None:
        stream[NameObject("/SMask")] = mask
    return writer._add_object(stream.flate_encode())


def _seal_object(writer, png, opacity):
    with Image.open(BytesIO(png), formats=("PNG",)) as source:
        rgba = source.convert("RGBA")
    alpha = rgba.getchannel("A")
    if opacity != 1:
        alpha = alpha.point(lambda value: round(value * opacity))
    mask = _image_object(writer, alpha) if alpha.getextrema()[0] < 255 else None
    return _image_object(writer, rgba.convert("RGB"), mask)


def _numbers(*values):
    # PDF numbers must be plain decimals. Do not emit exponent notation for tiny values.
    if not all(map(isfinite, values)):
        raise ValueError("印章位置、尺寸或角度无效。")
    return " ".join(f"{v:.10f}".rstrip("0").rstrip(".") for v in values)


def page_geometry(page):
    """Return the visible box in user space, points per unit, and clockwise rotation."""
    crop, media = page.cropbox, page.mediabox
    left = max(float(crop.left), float(media.left))
    bottom = max(float(crop.bottom), float(media.bottom))
    right = min(float(crop.right), float(media.right))
    top = min(float(crop.top), float(media.top))
    unit = float(page.user_unit)
    rotation = page.rotation % 360
    if (not all(map(isfinite, (left, bottom, right, top, unit)))
            or left >= right or bottom >= top or unit <= 0 or rotation % 90):
        raise ValueError("PDF 页面的裁剪区域、单位或旋转角度无效。")
    return left, bottom, right, top, unit, rotation


def _command(name, mark, geometry):
    left, bottom, right, top, unit, rotation = geometry
    x, y = mark["x"] / unit, mark["y"] / unit
    width, height = mark["width"] / unit, mark["height"] / unit
    angle = mark.get("rotation", 0)
    if not isfinite(angle) or width <= 0 or height <= 0:
        raise ValueError("印章尺寸或角度无效。")

    # Map the visible top-left origin to PDF user space before page rotation.
    if rotation == 90:
        x, y = left + y, bottom + x
    elif rotation == 180:
        x, y = right - x, bottom + y
    elif rotation == 270:
        x, y = right - y, top - x
    else:
        x, y = left + x, top - y

    center, clip = width / 2, ""
    if (part := mark.get("slice")) is not None:
        index, count = part["index"], part["count"]
        if type(index) is not int or type(count) is not int or not 0 <= index < count:
            raise ValueError("骑缝章的分页范围无效。")
        angle = 0
        # Clip the original at fractional page boundaries. No rounding to image pixels.
        strip = width / count
        center = (index + 0.5) * strip
        clip = _numbers(-strip / 2, -height / 2, strip, height) + " re W n\n"

    turn = radians(rotation - angle)
    c, s = cos(turn), sin(turn)
    move = _numbers(c, s, -s, c, x, y)
    scale = _numbers(width, 0, 0, height, -center, -height / 2)
    return f"q\n{move} cm\n{clip}{scale} cm\n{name} Do\nQ\n"


def _add_stream(writer, data):
    stream = DecodedStreamObject()
    stream.set_data(data)
    return writer._add_object(stream)


def _overlay(writer, page, commands):
    # Preserve original streams, including ones shared with other pages. Isolate
    # the original painting state so transforms and clipping do not move a stamp.
    contents = ArrayObject()
    previous = page.get("/Contents")
    if previous is not None and not isinstance(previous.get_object(), NullObject):
        original = previous.get_object()
        contents.append(_add_stream(writer, b"q\n"))
        contents.extend(original if isinstance(original, ArrayObject) else [previous])
        commands = "\nQ\n" + commands
    contents.append(_add_stream(writer, commands.encode("ascii")))
    page[NameObject("/Contents")] = contents


def _page_images(page):
    # Detach these two dictionaries only. Fonts and unrelated resources stay shared.
    resources = DictionaryObject(page["/Resources"]) if "/Resources" in page else DictionaryObject()
    images = DictionaryObject(resources["/XObject"]) if "/XObject" in resources else DictionaryObject()
    resources[NameObject("/XObject")] = images
    page[NameObject("/Resources")] = resources
    return images


def export_rgb_pdf(image: Image.Image, ppi: float) -> bytes:
    """Create a one-page PDF from a composited RGB image, at its original pixel size."""
    writer = PdfWriter()
    width, height = image.width * 72 / ppi, image.height * 72 / ppi
    page = writer.add_blank_page(width, height)
    _page_images(page)[NameObject("/Picture")] = _image_object(writer, image)
    _overlay(writer, page, f"q\n{_numbers(width, 0, 0, height, 0, 0)} cm\n/Picture Do\nQ\n")
    return _write(writer)


def export_stamped_pdf(original: bytes, images: dict[str, bytes], marks: list[dict]) -> bytes:
    """Place stamps in screen order. Page numbers and slice indices are zero-based.

    Positions are centers in displayed points, measured from the visible top left.
    Width and height describe the complete stamp, including for a slice.
    """
    if not marks:
        return original
    reader = PdfReader(BytesIO(original))
    if reader.is_encrypted:
        raise ValueError("请先解锁加密 PDF。")
    by_page = defaultdict(list)
    for mark in marks:
        number = mark["page"]
        if type(number) is not int or not 0 <= number < len(reader.pages):
            raise ValueError("印章所在页不存在。")
        if not images.get(mark["imageId"]):
            raise ValueError("找不到对应的印章图片。")
        if not 0 <= mark.get("opacity", 1) <= 1:
            raise ValueError("印章透明度无效。")
        by_page[number].append(mark)

    writer = PdfWriter(clone_from=reader)
    writer.pdf_header = max(writer.pdf_header, "%PDF-1.4")  # /SMask
    objects = {}
    for number, page_marks in by_page.items():
        page = writer.pages[number]
        geometry = page_geometry(page)
        resources = _page_images(page)
        names, commands = {}, []
        index = 0
        for mark in page_marks:
            key = image_id, opacity = mark["imageId"], mark.get("opacity", 1)
            if key not in objects:
                objects[key] = _seal_object(writer, images[image_id], opacity)
            if key not in names:
                while f"/YinJian{index}" in resources:
                    index += 1
                names[key] = NameObject(f"/YinJian{index}")
                resources[names[key]] = objects[key]
            commands.append(_command(names[key], mark, geometry))
        _overlay(writer, page, "".join(commands))
    return _write(writer)
