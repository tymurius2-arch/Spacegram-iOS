#!/usr/bin/env python3
"""Spacegram logo: white outline planet with a ring, optionally on a black starry background.

Importable: draw_logo(size, background=..., stars=True, ...) -> PIL.Image (RGBA)
"""
import math
import random
from PIL import Image, ImageDraw

SS = 4  # supersampling factor


def _star(draw, x, y, r, color):
    """Four-point sparkle."""
    k = r * 0.28
    pts = [(x, y - r), (x + k, y - k), (x + r, y), (x + k, y + k),
           (x, y + r), (x - k, y + k), (x - r, y), (x - k, y - k)]
    draw.polygon(pts, fill=color)


def draw_stars(img, seed=7, count=40, colors=None, avoid=None):
    S = img.size[0]
    draw = ImageDraw.Draw(img)
    rnd = random.Random(seed)
    colors = colors or [(168, 85, 247, 255), (139, 92, 246, 255), (192, 132, 252, 255), (124, 58, 237, 255)]
    placed = 0
    tries = 0
    while placed < count and tries < count * 40:
        tries += 1
        x = rnd.uniform(0.04, 0.96) * S
        y = rnd.uniform(0.04, 0.96) * S
        if avoid and avoid(x, y):
            continue
        r = rnd.choice([0.004, 0.006, 0.008, 0.011, 0.014]) * S
        c = rnd.choice(colors)
        if r > 0.012 * S:
            _star(draw, x, y, r, c)
        else:
            draw.ellipse((x - r, y - r, x + r, y + r), fill=c)
        placed += 1


def _ring_points(cx, cy, a, b, tilt, t0, t1, n=240):
    pts = []
    ct, st = math.cos(tilt), math.sin(tilt)
    for i in range(n + 1):
        th = t0 + (t1 - t0) * i / n
        ex, ey = a * math.cos(th), b * math.sin(th)
        pts.append((cx + ex * ct - ey * st, cy + ex * st + ey * ct))
    return pts


def _stamp(draw, pts, width, fill, keep=None):
    """Draw a smooth thick line by stamping discs along the path."""
    r = width / 2
    for (x, y) in pts:
        if keep is not None and not keep(x, y):
            continue
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def draw_planet(img, cx=0.5, cy=0.5, scale=1.0, line=(255, 255, 255, 255), fill=(0, 0, 0, 255),
                halo=(0, 0, 0, 255)):
    """Draw outline planet + ring on img (RGBA, already supersampled)."""
    S = img.size[0]
    d = ImageDraw.Draw(img)
    cx, cy = cx * S, cy * S
    r = 0.24 * S * scale          # planet radius (outer edge of the outline)
    w = 0.034 * S * scale          # outline thickness
    a = 0.41 * S * scale           # ring semi-major
    b = 0.115 * S * scale          # ring semi-minor
    tilt = math.radians(-22)
    ring_w = 0.036 * S * scale
    gap = 0.022 * S * scale

    # ring, back half (behind the planet): angles pi..2pi  (sin < 0)
    back = _ring_points(cx, cy, a, b, tilt, math.pi, 2 * math.pi, n=1200)
    _stamp(d, back, ring_w, line)

    # planet: outline circle with fill
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=line)
    r_in = r - w
    d.ellipse((cx - r_in, cy - r_in, cx + r_in, cy + r_in), fill=fill)

    # ring, front half (in front of the planet): angles 0..pi (sin > 0)
    front = _ring_points(cx, cy, a, b, tilt, 0.0, math.pi, n=1200)
    near = lambda x, y: math.hypot(x - cx, y - cy) < r + ring_w / 2 + gap
    _stamp(d, front, ring_w + 2 * gap, halo, keep=near)
    _stamp(d, front, ring_w, line)

    # small node on the ring (front-left)
    th = math.radians(143)
    ct, st = math.cos(tilt), math.sin(tilt)
    ex, ey = a * math.cos(th), b * math.sin(th)
    nx, ny = cx + ex * ct - ey * st, cy + ex * st + ey * ct
    nr = 0.046 * S * scale
    d.ellipse((nx - nr - gap, ny - nr - gap, nx + nr + gap, ny + nr + gap), fill=halo)
    d.ellipse((nx - nr, ny - nr, nx + nr, ny + nr), fill=line)
    ni = nr - 0.014 * S * scale
    d.ellipse((nx - ni, ny - ni, nx + ni, ny + ni), fill=fill)


def draw_logo(size=1024, background=(0, 0, 0, 255), stars=True, scale=1.0, cx=0.5, cy=0.5,
              line=(255, 255, 255, 255), fill=(0, 0, 0, 255), star_colors=None, star_seed=7,
              star_count=40):
    S = size * SS
    img = Image.new("RGBA", (S, S), background if background else (0, 0, 0, 0))
    if stars and background:
        def avoid(x, y):
            dx, dy = x - cx * S, y - cy * S
            return math.hypot(dx, dy) < 0.30 * S * scale
        draw_stars(img, seed=star_seed, count=star_count, colors=star_colors, avoid=avoid)
    draw_planet(img, cx=cx, cy=cy, scale=scale, line=line, fill=fill,
                halo=fill if fill[3] else (0, 0, 0, 255))
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "spacegram_logo.png"
    draw_logo(1024).save(out)
    print("saved", out)
