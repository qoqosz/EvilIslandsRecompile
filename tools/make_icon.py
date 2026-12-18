#!/usr/bin/env python3
"""Make the app icon (resources/icon.png) from the artwork (resources/icon.jpeg).

  .venv/bin/python tools/make_icon.py [artwork] [out.png]

The artwork is a rounded tile on a white background with a baked-in
shadow, in a JPEG (no transparency). This finds the tile (its edges along
the middle row and column), crops just inside them (the JPEG leaves a
bright ring at the edge), scales the tile to macOS's icon grid (an 824 px
tile centred on a 1024 px canvas), cuts it with a rounded-square mask a
little inside the art's own corners, and puts a soft shadow under it on a
transparent canvas. Art that reaches past the tile's corners (the
dragon's tail) is kept: outside the tile, bright coloured pixels stay,
with an alpha from their saturation and the white background taken back
out of their colour, while the grey baked-in shadow and the art's own
dark tile rim go. The build turns the
PNG into the bundle's .icns
(cmake/extract_icon.py). Needs Pillow and numpy (requirements.txt).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANVAS = 1024
TILE = 824          # Apple's macOS icon grid: 100 px margin at 1024
EXPONENT = 5.0      # superellipse |x|^n + |y|^n = 1: corners inside the art's
INSET = 4           # px cut off each side of the found tile (JPEG edge ring)
SHADOW = (0.30, 12, 12)  # opacity, blur radius, y offset (px at 1024)
SAT = (24, 96)      # max-min channel spread: background below, art above
BRIGHT = (100, 150)  # brightest channel: the tile's dark warm rim below, art above


def tile_box(gray):
    """Left, top, right, bottom (exclusive) of the dark tile on white."""
    h, w = gray.shape
    edges = []
    for line in (gray[h // 2, :], gray[:, w // 2]):
        dark = np.where(line < 180)[0]
        if len(dark) < len(line) // 4:
            sys.exit("no tile found: expected a dark tile on a light background")
        edges.append((int(dark[0]), int(dark[-1]) + 1))
    (l, r), (t, b) = edges
    return l, t, r, b


def squircle_mask(size, supersample=4):
    """Antialiased superellipse filling a size x size square."""
    n = size * supersample
    c = (np.arange(n) + 0.5) / n * 2 - 1
    x, y = np.meshgrid(c, c)
    inside = (np.abs(x) ** EXPONENT + np.abs(y) ** EXPONENT) <= 1.0
    m = inside.reshape(size, supersample, size, supersample).mean(axis=(1, 3))
    return Image.fromarray((m * 255 + 0.5).astype(np.uint8), "L")


def overhang(rgb):
    """Alpha and un-blended colour for coloured art on a white background."""
    a = rgb.astype(np.float32)
    sat = a.max(axis=2) - a.min(axis=2)
    alpha = np.clip((sat - SAT[0]) / (SAT[1] - SAT[0]), 0.0, 1.0)
    alpha *= np.clip((a.max(axis=2) - BRIGHT[0]) / (BRIGHT[1] - BRIGHT[0]), 0.0, 1.0)
    safe = np.maximum(alpha, 1e-3)[..., None]
    fg = np.clip((a - (1.0 - alpha[..., None]) * 255.0) / safe, 0, 255)
    return alpha, fg


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "resources/icon.jpeg")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "resources/icon.png")
    art = Image.open(src).convert("RGB")
    l, t, r, b = tile_box(np.asarray(art.convert("L")))
    if abs((r - l) - (b - t)) > 4:
        sys.exit("tile is not square: %dx%d" % (r - l, b - t))
    tile = art.crop((l + INSET, t + INSET, r - INSET, b - INSET))
    tile = np.asarray(tile.resize((TILE, TILE), Image.LANCZOS))
    inside = np.asarray(squircle_mask(TILE), np.float32) / 255.0
    over, fg = overhang(tile)
    over = np.maximum(over - inside, 0.0)   # only what the tile mask drops
    alpha = inside + over
    w = (over / np.maximum(alpha, 1e-3))[..., None]
    rgb = tile * (1.0 - w) + fg * w
    mask = Image.fromarray((alpha * 255 + 0.5).astype(np.uint8), "L")
    tile = Image.fromarray(np.dstack([rgb, alpha * 255]).round().astype(np.uint8), "RGBA")

    off = (CANVAS - TILE) // 2
    opacity, blur, dy = SHADOW
    shadow_alpha = Image.new("L", (CANVAS, CANVAS), 0)
    shadow_alpha.paste(mask, (off, off + dy))
    shadow_alpha = shadow_alpha.filter(ImageFilter.GaussianBlur(blur))
    shadow_alpha = shadow_alpha.point(lambda v: int(v * opacity + 0.5))
    icon = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    icon.putalpha(shadow_alpha)
    icon.alpha_composite(tile, (off, off))
    icon.save(out, optimize=True)
    print("tile %d,%d-%d,%d (%dx%d) -> %s, %dx%d tile on %dx%d" %
          (l, t, r, b, r - l, b - t, os.path.relpath(out), TILE, TILE, CANVAS, CANVAS))


if __name__ == "__main__":
    main()
