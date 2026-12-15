"""Build the embedded glyph atlas (src/atlas.b64) for the plugin.

    python tools/make_atlas.py [path/to/DejaVuSansCondensed-Bold.ttf]

Text glyphs: DejaVu Sans Condensed Bold, rasterised with Pillow.
Icons: drawn here with cairo (original shapes, no third-party artwork).
Needs: pip install pillow cairocffi (plus the cairo library itself).

Output: src/atlas.b64          base64 of zlib of: 4-byte LE json length + json + alpha blob
        src/atlas_preview.png  contact sheet for visual inspection (not used by the build)

The committed src/atlas.b64 was made with Pillow 13.0.0. Another Pillow or FreeType version can
rasterise glyphs slightly differently, which changes the bytes of the built plugin.
"""
import base64
import json
import math
import os
import struct
import sys
import zlib

import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
SIZES = [12, 15, 24]
CHARS = "0123456789.:- hmdsgkc$\u20ac\u00a3\u00a5"
ICON_CLOCK, ICON_HEIGHT, ICON_SPOOL, ICON_LAYERS = "\ue000", "\ue001", "\ue002", "\ue003"


def text_glyph(font, ch):
    """Return (advance, xoff, yoff, w, h, alpha bytes); offsets relative to the baseline origin."""
    adv = int(round(font.getlength(ch)))
    pad = font.size * 2
    img = Image.new("L", (pad * 2, pad * 2), 0)
    ImageDraw.Draw(img).text((pad, pad), ch, font=font, fill=255, anchor="ls")
    box = img.getbbox()
    if box is None:
        return adv, 0, 0, 0, 0, b""
    crop = img.crop(box)
    return adv, box[0] - pad, box[1] - pad, crop.width, crop.height, crop.tobytes()


def icon_glyph(kind, F):
    """Draw an icon for font size F. Box is B x B, vertically centred on the cap height."""
    cap = 0.729 * F
    B = int(round(0.86 * F))
    lw = max(1.3, 0.12 * F)
    surf = cairo.ImageSurface(cairo.FORMAT_A8, B, B)
    c = cairo.Context(surf)
    c.set_source_rgba(0, 0, 0, 1)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_width(lw)
    m = B / 2.0
    if kind == ICON_CLOCK:
        r = m - lw / 2 - 0.2
        c.arc(m, m, r, 0, 2 * math.pi)
        c.stroke()
        c.move_to(m, m - 0.58 * r)
        c.line_to(m, m)
        c.line_to(m + 0.46 * r, m + 0.10 * r)
        c.stroke()
    elif kind == ICON_HEIGHT:
        # arrow pointing up from a base line
        base_y = B - lw / 2 - 0.2
        c.move_to(0.14 * B, base_y)
        c.line_to(0.86 * B, base_y)
        c.stroke()
        c.move_to(m, base_y)
        c.line_to(m, 0.34 * B)
        c.stroke()
        c.move_to(m, 0.03 * B)
        c.line_to(m + 0.27 * B, 0.40 * B)
        c.line_to(m - 0.27 * B, 0.40 * B)
        c.close_path()
        c.fill()
    elif kind == ICON_SPOOL:
        ring = max(1.6, 0.17 * F)
        c.set_line_width(ring)
        c.arc(m, m, m - ring / 2 - 0.2, 0, 2 * math.pi)
        c.stroke()
        c.arc(m, m, max(0.9, 0.11 * B), 0, 2 * math.pi)
        c.fill()
    elif kind == ICON_LAYERS:
        bar = max(1.4, 0.15 * B)
        c.set_line_width(bar)
        for i, frac in enumerate((0.20, 0.50, 0.80)):
            y = frac * B
            c.move_to(0.12 * B + bar / 2, y)
            c.line_to(0.88 * B - bar / 2, y)
            c.stroke()
    surf.flush()
    stride = surf.get_stride()
    buf = bytes(surf.get_data())
    alpha = b"".join(buf[y * stride:y * stride + B] for y in range(B))
    # vertical placement: centre of box on centre of the cap height
    yoff = -int(round(cap / 2.0 + B / 2.0))
    adv = B + int(round(0.22 * F))
    return adv, 0, yoff, B, B, alpha


def build():
    header = {}
    blob = bytearray()
    for F in SIZES:
        font = ImageFont.truetype(FONT, F)
        glyphs = {}
        for ch in CHARS:
            adv, xo, yo, w, h, a = text_glyph(font, ch)
            glyphs[ch] = [adv, xo, yo, w, h, len(blob)]
            blob += a
        for ic in (ICON_CLOCK, ICON_HEIGHT, ICON_SPOOL, ICON_LAYERS):
            adv, xo, yo, w, h, a = icon_glyph(ic, F)
            glyphs[ic] = [adv, xo, yo, w, h, len(blob)]
            blob += a
        header[str(F)] = {"cap": int(round(0.729 * F)), "glyphs": glyphs}
    js = json.dumps(header, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    raw = struct.pack("<I", len(js)) + js + bytes(blob)
    return header, bytes(blob), base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def preview(header, blob, path):
    scale = 4
    samples = ["\ue000 12h 34m", "\ue001 123.4mm", "\ue002 1.23kg", "$12.34", "\ue003 250", "45s 6d 0.85m \u20ac\u00a3\u00a5 c:-"]
    W, H = 300, 40 * len(SIZES) * 2 + 20
    img = Image.new("RGB", (W, H), (46, 51, 72))
    px = img.load()
    y = 30
    for F in SIZES:
        g = header[str(F)]["glyphs"]
        for row in (samples[:3], samples[3:]):
            x = 8
            for s in row:
                for ch in s:
                    adv, xo, yo, w, h, off = g[ch]
                    for j in range(h):
                        for i in range(w):
                            a = blob[off + j * w + i]
                            if a:
                                X, Y = x + xo + i, y + yo + j
                                if 0 <= X < W and 0 <= Y < H:
                                    r0, g0, b0 = px[X, Y]
                                    px[X, Y] = ((r0 * (255 - a) + 214 * a) // 255, (g0 * (255 - a) + 219 * a) // 255,
                                                (b0 * (255 - a) + 230 * a) // 255)
                    x += adv
                x += 10
            y += 34
    img.resize((W * scale, H * scale), Image.NEAREST).save(path)


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, "src")
    header, blob, b64 = build()
    with open(os.path.join(out_dir, "atlas.b64"), "w", encoding="ascii", newline="\n") as f:
        f.write(b64)
    preview(header, blob, os.path.join(out_dir, "atlas_preview.png"))
    print("glyphs per size:", len(header[str(SIZES[0])]["glyphs"]), "blob bytes:", len(blob), "b64 chars:", len(b64))
