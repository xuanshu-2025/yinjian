# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Draw a transparent sample badge using Noto Sans SC's variable TrueType font."""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


FONT = sys.argv[1] if len(sys.argv) > 1 else "C:/Windows/Fonts/NotoSansSC-VF.ttf"
OUTPUT = Path(__file__).resolve().parents[1] / "public" / "example.png"
DIM = 1536
C = DIM // 2
mask = Image.new("L", (DIM, DIM))
draw = ImageDraw.Draw(mask)


def circle(radius, width):
    draw.ellipse((C-radius, C-radius, C+radius, C+radius), outline=255, width=width)


def lettering(text, size, weight, tracking, y):
    font = ImageFont.truetype(FONT, size)
    font.set_variation_by_axes([weight])
    widths = [font.getlength(ch) for ch in text]
    x = C - (sum(widths) + (len(text)-1)*tracking) / 2
    top = min(font.getbbox(ch)[1] for ch in text)
    bottom = max(font.getbbox(ch)[3] for ch in text)
    for ch, advance in zip(text, widths):
        draw.text((round(x), round(y-(top+bottom)/2)), ch, fill=255, font=font)
        x += advance + tracking


circle(754, 47)
circle(666, 15)
for y in (C-360, C+360):
    for dx in (-86, 0, 86):
        r = 26 if not dx else 16
        draw.ellipse((C+dx-r, y-r, C+dx+r, y+r), fill=255)
    for direction in (-1, 1):
        x = C + direction * 248
        draw.rounded_rectangle((x-93, y-9, x+93, y+9), radius=9, fill=255)
lettering("仅供演示", 260, 800, 9, C-113)
lettering("SAMPLE", 157, 800, 48, C+162)

badge = Image.new("RGBA", mask.size, "#E23530")
badge.putalpha(mask)
OUTPUT.parent.mkdir(exist_ok=True)
badge.resize((768, 768), Image.Resampling.LANCZOS).save(OUTPUT, optimize=True)
