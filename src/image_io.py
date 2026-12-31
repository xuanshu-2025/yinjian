# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Read, prepare and stamp images in memory. Page coordinates are image pixels."""

import math
from io import BytesIO

from PIL import Image, ImageChops, ImageOps, UnidentifiedImageError

if __package__:
    from .pdf_export import export_rgb_pdf
else:
    from pdf_export import export_rgb_pdf


def image_ppi(image: Image.Image) -> float:
    """One scale for both axes keeps round seals round on paper."""
    try:
        x,y = map(float,image.info.get("dpi",()))
        if 10 <= x <= 9600 and math.isclose(x,y,rel_tol=.001):
            return x
    except (TypeError,ValueError,OverflowError):
        pass
    return 96


def load_image(data: bytes, *, retain_dpi=False) -> Image.Image:
    """Return an independent upright RGBA image without source EXIF metadata."""
    try:
        with Image.open(BytesIO(data), formats=("PNG", "JPEG", "WEBP", "BMP", "TIFF")) as src:
            if getattr(src, "n_frames", 1) != 1:
                raise ValueError("图片包含多帧或多页，请先另存为单张图片。")
            if src.width * src.height > 64_000_000:
                raise ValueError("图片超过 6400 万像素，请缩小后再导入。")
            image = ImageOps.exif_transpose(src).convert("RGBA")
            image.info.clear()
            if retain_dpi:
                ppi = image_ppi(src)
                image.info["dpi"] = (ppi,ppi)
            return image
    except Image.DecompressionBombError as exc:
        raise ValueError("图片分辨率过大，请缩小后再导入。") from exc
    except UnidentifiedImageError as exc:
        raise ValueError("无法识别图片，请使用 PNG、JPEG、WebP、BMP 或 TIFF 文件。") from exc
    except (OSError, SyntaxError) as exc:
        raise ValueError("图片数据损坏或不完整，无法读取。") from exc


def _png(image: Image.Image, **options) -> bytes:
    out = BytesIO()
    image.save(out, "PNG", **options)
    return out.getvalue()


def seal_source(data: bytes) -> bytes:
    """Keep the original background for reversible changes, but discard metadata."""
    image = load_image(data)
    image.thumbnail((4096, 4096), Image.Resampling.LANCZOS)
    return _png(image)


def _remove_paper(image: Image.Image) -> Image.Image:
    rgb = image.convert("RGB")
    r, g, b = rgb.split()
    # Near-white paper is transparent, while saturated ink keeps its color.
    darkest = ImageChops.darker(r, ImageChops.darker(g, b))
    ink = darkest.point(lambda v: min(255, max(0, round((245 - v) * 255 / 135))))

    # White-matted edges obey 255 - observed = coverage * (255 - ink_color).
    # Unpremultiply the inverted RGB in Pillow before restoring the source alpha.
    inv = Image.merge("RGBa", (*ImageOps.invert(rgb).split(), ink)).convert("RGBA")
    result = ImageOps.invert(inv.convert("RGB"))
    result.putalpha(ImageChops.multiply(ink, image.getchannel("A")))
    return result


def prepare_seal(data: bytes, remove_white: bool = True) -> bytes:
    """Return a transparent-edge-trimmed PNG, optionally removing white paper."""
    image = load_image(data)
    image.thumbnail((4096, 4096), Image.Resampling.LANCZOS)
    if remove_white:
        image = _remove_paper(image)
    box = image.getchannel("A").getbbox()
    if not box:
        raise ValueError("未找到可见的印章，请检查图片或关闭去白底。")
    image = image.crop(box)
    image.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    return _png(image)


def _stamp(canvas: Image.Image, seal: Image.Image, mark: dict) -> None:
    x, y = mark["x"], mark["y"]
    w, h = mark["width"], mark["height"]
    rotation, opacity = mark["rotation"], mark["opacity"]
    if (not all(math.isfinite(v) for v in (x, y, w, h, rotation, opacity))
            or min(w, h) <= 0 or not 0 <= opacity <= 1):
        raise ValueError("印章位置、尺寸、角度或透明度无效。")
    angle = math.radians(rotation % 360)
    c, s = math.cos(angle), math.sin(angle)
    dx = (w * abs(c) + h * abs(s)) / 2
    dy = (w * abs(s) + h * abs(c)) / 2
    left, top = max(0, math.floor(x - dx)), max(0, math.floor(y - dy))
    right, bottom = min(canvas.width, math.ceil(x + dx)), min(canvas.height, math.ceil(y + dy))
    if left >= right or top >= bottom or opacity == 0:
        return

    # Low-pass before shrinking. Inverse-map only the part visible on the page.
    sample = (min(seal.width, math.ceil(w)), min(seal.height, math.ceil(h)))
    if sample != seal.size:
        seal = seal.resize(sample, Image.Resampling.LANCZOS)
    sx, sy = seal.width / w, seal.height / h
    tx, ty = left - x, top - y
    layer = seal.transform(
        (right - left, bottom - top), Image.Transform.AFFINE,
        (c * sx, s * sx, (tx * c + ty * s + w / 2) * sx,
         -s * sy, c * sy, (ty * c - tx * s + h / 2) * sy),
        Image.Resampling.BICUBIC,
    )
    if opacity != 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: round(v * opacity)))
    canvas.alpha_composite(layer, dest=(left, top))


def export_stamped_image(
    original: Image.Image, images: dict[str, bytes], marks: list[dict], format: str
) -> bytes:
    """Composite onto a copy in placement order, retaining the original pixel size."""
    kind = format.upper()
    if kind not in ("PNG", "JPEG", "JPG", "PDF"):
        raise ValueError("请选择 PNG、JPEG 或 PDF 导出格式。")
    canvas = original.convert("RGBA")
    cache = {}
    for mark in marks:
        if mark["page"] != 0:
            raise ValueError("单张图片只有一页。")
        key = mark["imageId"]
        if key not in images:
            raise ValueError("找不到对应的印章图片。")
        if key not in cache:
            cache[key] = load_image(images[key])
        _stamp(canvas, cache[key], mark)
    ppi = image_ppi(original)
    if kind == "PNG":
        return _png(canvas,dpi=(ppi,ppi))

    flat = Image.new("RGB", canvas.size, "white")
    flat.paste(canvas, mask=canvas.getchannel("A"))
    if kind == "PDF":
        return export_rgb_pdf(flat, ppi)
    out = BytesIO()
    flat.save(out, "JPEG", quality=96, subsampling=0,dpi=(ppi,ppi))
    return out.getvalue()
