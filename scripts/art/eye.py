# /// script
# dependencies = ["pillow", "pymupdf"]
# ///
"""Rebuild the eye with fontconfig and DejaVu Sans: uv run scripts/art/eye.py [output-folder]."""

import sys
from functools import cache
from io import BytesIO
from itertools import pairwise
from math import cos, sin, tau
from pathlib import Path
from random import Random
from subprocess import check_output

import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 680
INK, PAPER, RED = "#161311", "#faf7f0", "#b76c61"
HAN = "目見眼時代言不機心知行問何意道書年史令人力手文光界正中生今前後事風共國明東西無有思"
TYPE = "φΩϕΘλπΨξωΣβΔЖЯБДФЛЗЧЮЫШЄЗЉБΛГ∑ℵ∞≠⊗⊕±≤≥∂∇√¼¾§%&@!?Ж₪ÆøĐßRZUQBNXYAFGV3K57984"
LIGHT = "⠑⠫⠲⠇⠛⠋⠕⠎⠼⠜⠢⠙⠟⠚⠷⠍⠣⠪⠐⠨⠄⠦⠉⠝⠜⠲⠶(›∫؟حجذرمكدهاشعخقنלתשכאביגדךנ⟨⟩∕∫∂√"
VEIN = "∂ξφλεσπ∫√∴⠣⠚⠢⠪⠇"
HEAVY = "ЖФДЮШЩФЫΘΨΩΦΣϴæß¶‰&@8BQMWRNЖФ" + HAN

# Use actual font coverage, not the fallback box returned by FreeType for missing letters.
sans = pymupdf.Font(fontfile=check_output(["fc-match", "-f", "%{file}", "DejaVu Sans"], text=True))
cjk = pymupdf.Font("china-s")
fonts = {c: cjk if c in HAN else sans for c in set(HAN + LIGHT + TYPE + HEAVY + VEIN)}
missing = [c for c, font in fonts.items() if not font.has_glyph(ord(c))]
assert not missing, missing
faces = {font: ImageFont.truetype(BytesIO(font.buffer), 128) for font in (sans, cjk)}


@cache
def glyph(c, size, stroke):
    if 0x2800 <= ord(c) < 0x2900:
        # Keep the full braille cell even for one-dot characters.
        mask = Image.new("L", (128, 128))
        dot = ImageDraw.Draw(mask)
        for i in range(6):
            if ord(c) & (1 << i):
                x, y = 36 + 56 * (i // 3), 18 + 46 * (i % 3)
                dot.ellipse((x - 10, y - 10, x + 10, y + 10), fill=255)
    else:
        mask = Image.new("L", (240, 240))
        ImageDraw.Draw(mask).text(
            (120, 120), c, font=faces[fonts[c]], anchor="mm", fill=255, stroke_width=stroke
        )
        mask = mask.crop(mask.getbbox())
    w, h = mask.size
    width = min(size, round(size * w / h * (1.2 if stroke else 0.95)))
    return mask.resize((width, min(size, round(size * h / w * 1.2))), Image.Resampling.LANCZOS)


def stamp(image, mark, x, y, ink):
    left, top = int(x) - mark.width // 2, int(y) - mark.height // 2
    image.paste(ink, (left, top, left + mark.width, top + mark.height), mark)


def glass():
    lens = Image.new("RGBA", (W, H))
    draw = ImageDraw.Draw(lens)
    for r, color in [
        (202, PAPER),
        (196, INK),
        (188, PAPER),
        (182, RED),
        (139, INK),
        (134, PAPER),
        (130, INK),
    ]:
        draw.ellipse((640 - r, 326 - r, 640 + r, 326 + r), fill=color)

    def polar(r, angle):
        return (round(640 + r * cos(angle)), round(326 + r * sin(angle)))

    angles = [i * tau / 6 + 0.15 for i in range(6)]
    draw.polygon([polar(64, a) for a in angles], fill="#050404")
    for a in angles:
        draw.line([polar(64, a), polar(130, a + 1.654)], fill=PAPER, width=7)
    draw.ellipse((581, 264, 636, 319), fill=PAPER)
    draw.ellipse((651, 249, 667, 265), fill=PAPER)

    # Let type spill from the lids through the rim onto a few aperture blades.
    rng = Random(1984)
    for i in range(42):
        a = tau * i / 42
        spill = i in (4, 5, 6, 14, 26, 27, 28, 29, 38)
        radii = (201, 182, 162, 139, 113) if spill else (160,)
        for r in radii:
            size = rng.randint(11, 17) if spill else rng.randint(14, 20)
            c = rng.choice(HAN + TYPE if r < 150 else HAN + TYPE + LIGHT)
            x, y = polar(r + rng.randint(-4, 4), a + rng.uniform(-0.026, 0.026))
            color = INK if r >= 182 else "#df8576" if r < 150 else PAPER
            stamp(lens, glyph(c, size, 2 if r < 150 else 1), x, y, color)
    # Branches thin towards the corners, with no continuous stroke behind the type.
    def vein(points, size):
        for (x, y), (end_x, end_y) in pairwise(points):
            n = round(abs(end_x - x) / (size + 2))
            for j in range(n):
                px = x + (end_x - x) * j / n
                py = y + (end_y - y) * j / n + rng.uniform(-2, 2)
                mark = glyph(rng.choice(VEIN), size, 0)
                stamp(lens, mark, px, py, "#c88e85" if size > 9 else "#d6aaa0")

    vein([(469, 271), (400, 254), (351, 275), (265, 261)], 12)
    vein([(394, 257), (353, 224), (319, 226)], 8)
    vein([(465, 408), (391, 383), (350, 396), (297, 390)], 10)
    vein([(821, 279), (874, 265), (922, 290), (1016, 269)], 11)
    vein([(915, 286), (957, 253), (990, 254)], 8)
    vein([(805, 411), (869, 385), (912, 403), (971, 382)], 12)
    vein([(870, 385), (908, 356), (951, 352)], 8)
    return lens


def lids(x, openness):
    u = max(0, 1 - (x / 538) ** 2)
    closed = 340 + 88 * u
    return closed - 322 * u * openness, closed + 117 * u * openness


def render(openness):
    frame = Image.new("RGBA", (W, H), INK + "00")

    def tile(x, y, size):
        cx, cy = x + size / 2, y + size / 2
        rng = Random(1991 + x + W * y)
        top, bottom = lids(cx - W / 2, openness)
        distance = max(top - cy, cy - bottom, abs(cx - W / 2) - 538)
        border = 43 if cy < (top + bottom) / 2 else 32
        if not openness:
            border = 39
        target = abs(distance) - border
        # Subdivide near the lid so dense text draws the contour without overprinting.
        minimum = 32 if rng.random() < 0.18 else 16
        if size > minimum and target < size * 0.72:
            for dx in (0, size // 2):
                for dy in (0, size // 2):
                    tile(x + dx, y + dy, size // 2)
            return
        if target < 0:
            alphabet, stroke = HEAVY, 5
        elif distance > 0:
            alphabet, stroke = (LIGHT if size >= 64 else TYPE + HAN + LIGHT), 0
        elif target < 36 and rng.random() < 0.35:
            alphabet, stroke = LIGHT, 0
        else:
            return
        c = rng.choice(alphabet)
        height = size - 1
        if target >= 0:
            # Thin whole glyphs along the open lid, not the rectangular canvas.
            upper, lower = lids(cx - W / 2, 1)
            gap = max(upper - cy, cy - lower, abs(cx - W / 2) - 538)
            if gap > rng.uniform(65, 226):
                return
            height = int(size * rng.uniform(0.48, 0.89))
            jitter = (size - height) / 2
            cx += rng.uniform(-jitter, jitter)
            cy += rng.uniform(-jitter, jitter)
        if not stroke and abs(cx - W / 2) > 550 and rng.random() < 0.44:
            return
        if min(cx, W - cx, cy, H - cy) < height / 2 + rng.uniform(7, 30):
            return
        mark = glyph(c, height, min(1, stroke) if c in HAN else stroke)
        stamp(frame, mark, cx, cy, INK)

    for y in range(20, H - 20, 128):
        for x in range(0, W, 128):
            tile(x, y, 128)
    # Back only the ink and sclera with paper, so dark-mode readers can still see the eye.
    paper = Image.new("RGBA", frame.size, PAPER)
    alpha = frame.getchannel("A").filter(ImageFilter.MaxFilter(9))
    draw = ImageDraw.Draw(alpha)
    for x in range(102, W - 102):
        top, bottom = lids(x - W / 2, openness)
        draw.line((x, top - 20, x, bottom + 20), fill=255)
    paper.putalpha(alpha.filter(ImageFilter.GaussianBlur(1.6)))
    frame = Image.alpha_composite(paper, frame)
    if openness:
        lens = glass()
        if openness < 1:
            draw = ImageDraw.Draw(lens)
            for x in range(W):
                top, bottom = lids(x - W / 2, openness)
                draw.line((x, 0, x, top + 39), fill=0)
                draw.line((x, bottom - 32, x, H), fill=0)
        frame.alpha_composite(lens)
    return frame


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "docs"
    for suffix, openness in [("", 1), ("_half", 0.47), ("_closed", 0)]:
        frame = render(openness).quantize(colors=256)
        frame.save(out / f"orwell_eye{suffix}.png", optimize=True)
