# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Document coordinates, page geometry, undo and export. No screen pixels in saved state."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from itertools import count

from pypdf import PdfReader
from pypdfium2 import PdfDocument

from image_io import load_image, export_stamped_image
from pdf_export import export_stamped_pdf, page_geometry

IDS = count(1)
PT_MM = 72 / 25.4


def clamp(val, low, high):
    return max(low, min(high, val))


def _open_pdf(data):
    """Derive physical page extents from exactly the same boxes as the writer."""
    sizes = []
    with PdfReader(BytesIO(data)) as reader:
        if reader.is_encrypted:
            raise ValueError("请先解锁加密的 PDF，再打开文件。")
        for page in reader.pages:
            left,bottom,right,top,unit,rotation = page_geometry(page)
            w,h = (right-left)*unit,(top-bottom)*unit
            if not math.isfinite(w+h) or min(w,h) <= 0:
                raise ValueError("无法读取页面尺寸。")
            sizes.append((h,w) if rotation in (90,270) else (w,h))
    if not sizes:
        raise ValueError("PDF 中没有可预览的页面。")
    pdf = PdfDocument(data)
    try:
        pdf.init_forms()
        if len(pdf) != len(sizes):
            raise ValueError("PDF 预览页数与文件结构不一致，请重新生成 PDF。")
        return pdf,sizes
    except Exception:
        pdf.close()
        raise


@dataclass(frozen=True)
class Mark:
    key: int
    image: str
    start: int
    width: float
    height: float
    x: float
    y: float
    angle: int = 0
    opacity: int = 100
    end: int | None = None
    right: bool = True

    @property
    def seam(self):
        return self.end is not None

    def covers(self, page):
        return self.start <= page <= (self.end if self.seam else self.start)

    def fit(self, doc):
        if self.seam:
            # Same physical width on every page, including mixed orientations.
            smallest_h, smallest_w = doc.range_limits(self.start, self.end)
            f = min(1, smallest_h / self.height, smallest_w * (self.end-self.start+1) / self.width)
            return replace(self, width=self.width*f, height=self.height*f,
                           y=clamp(self.y, 0, 1), angle=0)
        w, h = doc.size(self.start)
        a = math.radians(self.angle)
        c, s = abs(math.cos(a)), abs(math.sin(a))
        dx = (self.width*c + self.height*s) / 2
        dy = (self.height*c + self.width*s) / 2
        f = min(1, w / (2*dx), h / (2*dy))
        return replace(self, width=self.width*f, height=self.height*f,
                       x=clamp(self.x, dx*f, w-dx*f), y=clamp(self.y, dy*f, h-dy*f))

    def piece(self, doc, page):
        if not self.covers(page):
            return None
        info = dict(page=page, imageId=self.image, x=self.x, y=self.y,
                    width=self.width, height=self.height, rotation=self.angle,
                    opacity=self.opacity / 100)
        if self.seam:
            w, h = doc.size(page)
            strips = self.end - self.start + 1
            half = self.width / (2*strips)
            info.update(x=w-half if self.right else half,
                        y=clamp(self.y*h, self.height/2, h-self.height/2),
                        slice=dict(index=page-self.start, count=strips))
        return info


class Document:
    def __init__(self, path: Path, sample=False):
        self.path = path
        self.sample = sample
        self.data = path.read_bytes()
        self.pdf = self.image = None
        if self.data[:1024].find(b"%PDF-") >= 0 or path.suffix.lower() == ".pdf":
            self.pdf,self.sizes = _open_pdf(self.data)
        else:
            self.image = load_image(self.data, retain_dpi=True)
            self.sizes = [self.image.size]
        self.pages = len(self.sizes)
        self.range_limits = lru_cache(maxsize=8)(self._limits)
        self.marks = ()
        self.undo_stack = []
        self.redo_stack = []
        self.saved = self.marks
        self._last_group = None

    def close(self):
        if self.pdf is not None:
            self.pdf.close()
        if self.image is not None:
            self.image.close()
        self.pdf = self.image = None
        self.data = b""
        self.range_limits.cache_clear()

    def size(self, page):
        return self.sizes[page]

    def _limits(self, start, end):
        limits = [self.size(i) for i in range(start, end+1)]
        return min(h for w, h in limits), min(w for w, h in limits)

    @property
    def unit(self):
        return PT_MM if self.pdf is not None else 1

    def find(self, key):
        return next((m for m in self.marks if m.key == key), None)

    def commit(self, marks, group=None):
        updated = tuple(marks)
        if self.marks == updated:
            return
        if group is None or group != self._last_group or not self.undo_stack:
            self.undo_stack = self.undo_stack[-79:] + [self.marks]
        self.redo_stack.clear()
        self._last_group = group
        self.marks = updated

    def put(self, mark, group=None):
        if self.find(mark.key):
            self.commit((mark if m.key == mark.key else m for m in self.marks), group)
        else:
            self.commit(self.marks+(mark,), group)

    def undo(self, redo=False):
        pop, push = self.undo_stack, self.redo_stack
        if redo:
            pop, push = push, pop
        if pop:
            push.append(self.marks)
            self.marks = pop.pop()
            self._last_group = None

    def export(self, images, fmt):
        pieces = [m.piece(self, page) for m in self.marks
                  for page in range(m.start, (m.end if m.seam else m.start)+1)]
        if self.pdf is not None:
            return export_stamped_pdf(self.data, images, pieces)
        return export_stamped_image(self.image, images, pieces, fmt)
