"""Shared visual identity for diagrams, carousel slides and video cards (Pillow only)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = Path("C:/Windows/Fonts")

BG = (11, 18, 32)
PANEL = (17, 24, 39)
BORDER = (31, 41, 55)
TEXT = (229, 231, 235)
MUTED = (148, 163, 184)
AMBER = (245, 158, 11)
GREEN = (34, 197, 94)
RED = (239, 68, 68)
BLUE = (59, 130, 246)
PURPLE = (168, 85, 247)
ZONE_COLORS = {"enterprise": (59, 130, 246), "dmz": (168, 85, 247), "supervisory": (245, 158, 11),
               "control": (239, 68, 68), "engineering": (16, 185, 129), "other": (100, 116, 139)}


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    names = (["consolab.ttf", "consola.ttf"] if mono else
             ["segoeuib.ttf", "arialbd.ttf"] if bold else ["segoeui.ttf", "arial.ttf"])
    for n in names:
        p = FONTS / n
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def canvas(w: int, h: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    # subtle grid for an "engineering console" feel
    for x in range(0, w, 48):
        d.line([(x, 0), (x, h)], fill=(15, 23, 38))
    for y in range(0, h, 48):
        d.line([(0, y), (w, y)], fill=(15, 23, 38))
    return img, d


def wrap(d: ImageDraw.ImageDraw, text: str, f, max_w: int) -> list[str]:
    lines = []
    for para in text.split("\n"):
        words, cur = para.split(), ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= max_w:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def text_block(d, xy, text, f, fill=TEXT, max_w=1000, spacing=1.35) -> int:
    x, y = xy
    for line in wrap(d, text, f, max_w):
        d.text((x, y), line, font=f, fill=fill)
        y += int(f.size * spacing)
    return y


def shield(d: ImageDraw.ImageDraw, cx: int, cy: int, s: int, color=AMBER):
    pts = [(cx, cy - s), (cx + int(s * 0.85), cy - int(s * 0.6)), (cx + int(s * 0.8), cy + int(s * 0.2)),
           (cx, cy + s), (cx - int(s * 0.8), cy + int(s * 0.2)), (cx - int(s * 0.85), cy - int(s * 0.6))]
    d.polygon(pts, outline=color, width=max(3, s // 10))
    d.line([(cx - s // 3, cy), (cx - s // 10, cy + s // 4), (cx + s // 3, cy - s // 4)], fill=color,
           width=max(3, s // 9))


def brand_bar(d: ImageDraw.ImageDraw, w: int, h: int, label: str = "OTShield"):
    d.rectangle([0, 0, w, 6], fill=AMBER)
    shield(d, 48, h - 40, 16)
    d.text((76, h - 54), label, font=font(24, True), fill=AMBER)
    d.text((76 + d.textlength(label, font=font(24, True)) + 14, h - 50),
           "Industrial Network Segmentation & Security Validation", font=font(18), fill=MUTED)


def arrow(d, a, b, color, width=4, head=16):
    import math
    d.line([a, b], fill=color, width=width)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    p1 = (b[0] - head * math.cos(ang - 0.4), b[1] - head * math.sin(ang - 0.4))
    p2 = (b[0] - head * math.cos(ang + 0.4), b[1] - head * math.sin(ang + 0.4))
    d.polygon([b, p1, p2], fill=color)


def box(d, xy, title, sub="", color=AMBER, fill=PANEL, tf=None, sf=None):
    x0, y0, x1, y1 = xy
    d.rounded_rectangle(xy, radius=14, fill=fill, outline=color, width=3)
    tf = tf or font(26, True)
    sf = sf or font(19)
    tw = d.textlength(title, font=tf)
    d.text(((x0 + x1 - tw) / 2, y0 + 16), title, font=tf, fill=TEXT)
    if sub:
        yy = y0 + 16 + tf.size + 10
        for line in wrap(d, sub, sf, x1 - x0 - 24):
            lw = d.textlength(line, font=sf)
            d.text(((x0 + x1 - lw) / 2, yy), line, font=sf, fill=MUTED)
            yy += int(sf.size * 1.3)


def fit_image(img: Image.Image, w: int, h: int) -> Image.Image:
    im = img.copy()
    im.thumbnail((w, h), Image.LANCZOS)
    return im
