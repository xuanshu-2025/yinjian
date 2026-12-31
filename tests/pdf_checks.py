# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Generate test documents and measure their pixels independently of the UI."""
from contextlib import closing
from io import BytesIO
from pathlib import Path

import pypdfium2
from pypdf import PdfReader, PdfWriter


def pdf_bytes(writer):
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def blank_pdf(sizes):
    writer = PdfWriter()
    for width, height in sizes:
        writer.add_blank_page(width=width, height=height)
    return pdf_bytes(writer)


def render_pdf(data: bytes | Path, page=0, dpi=72):
    """Return an RGB image at physical resolution, including custom UserUnit."""
    if isinstance(data, Path):
        data = data.read_bytes()
    unit = float(PdfReader(BytesIO(data)).pages[page].user_unit)
    with pypdfium2.PdfDocument(data) as doc, closing(doc[page]) as sheet:
        with closing(sheet.render(scale=dpi * unit / 72, rev_byteorder=True)) as bitmap:
            return bitmap.to_pil().convert("RGB")
