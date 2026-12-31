# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Draw the 印笺 desktop icon. Only Pillow is required."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SCALE = 4
N = 256 * SCALE
# A soft highlight toward the upper-left of the tile.
vertical = Image.linear_gradient("L")
gradient = Image.blend(vertical, vertical.rotate(90), 0.32).resize((N, N))
icon = Image.composite(Image.new("RGB", (N, N), "#3641ca"),
                       Image.new("RGB", (N, N), "#7480ff"), gradient)
alpha = Image.new("L", (N, N))
ImageDraw.Draw(alpha).rounded_rectangle((0, 0, N-1, N-1), radius=55*SCALE, fill=255)
icon.putalpha(alpha)
draw = ImageDraw.Draw(icon)

# Build one half of the grip and reflect it across the vertical center.
outline = [(128, 48)]


def curve(c1, c2, end):
    start = outline[-1]
    for k in range(1, 65):
        t = k / 64
        u = 1 - t
        outline.append(tuple(u**3*a + 3*u*u*t*b + 3*u*t*t*c + t**3*d
                             for a, b, c, d in zip(start, c1, c2, end)))


curve((108, 48), (96, 62), (96, 79))
curve((96, 96), (109, 104), (109, 121))
curve((109, 129), (104, 133), (95, 133))
outline.append((81, 133))
curve((66, 133), (56, 144), (56, 158))
outline.append((56, 172))
outline += [(256-x, y) for x, y in reversed(outline)]
draw.line([(round(x*SCALE), round(y*SCALE)) for x, y in outline],
          fill="white", width=14*SCALE, joint="curve")
draw.rounded_rectangle(tuple(p*SCALE for p in (62, 197, 194, 211)),
                       radius=7*SCALE, fill="white")

icon = icon.resize((256, 256), Image.Resampling.LANCZOS)
icon.save(ROOT / "icon.png", optimize=True)
sizes = [(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)]
icon.save(ROOT / "icon.ico", sizes=sizes)
