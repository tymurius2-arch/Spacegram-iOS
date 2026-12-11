#!/usr/bin/env python3
"""Spacegram mascot: an original plush frog-duck hybrid holding a tiny planet.
Drawn from scratch with Pillow (no third-party artwork).

Usage: make_mascot.py <out.png> [size] [--bg]
  --bg  paint the violet space background (used for the settings-row icon)
"""
import math
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

SS = 3  # supersampling


def C(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


GREEN = C("#5fbf4a")
GREEN_D = C("#2f7d2a")
GREEN_L = C("#8fe06a")
BELLY = C("#d9f4a8")
OUTLINE = C("#1d4d1c")
BILL = C("#ffae2b")
BILL_D = C("#d97a08")
WHITE = C("#ffffff")
BLACK = C("#101820")
CHEEK = C("#ff8fa3", 150)


def ell(d, cx, cy, rx, ry, fill, outline=None, w=0):
    if outline and w:
        d.ellipse((cx - rx - w, cy - ry - w, cx + rx + w, cy + ry + w), fill=outline)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=fill)


def stitches(d, cx, cy, rx, ry, a0, a1, n, color, s):
    for i in range(n):
        a = math.radians(a0 + (a1 - a0) * i / max(1, n - 1))
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        tx, ty = -math.sin(a), math.cos(a)
        d.line((x - tx * s, y - ty * s, x + tx * s, y + ty * s), fill=color, width=max(2, int(s / 2.2)))


def draw_planet(d, cx, cy, r, w):
    # back ring
    ring = [(cx + 1.55 * r * math.cos(t) * math.cos(-0.35) - 0.45 * r * math.sin(t) * math.sin(-0.35),
             cy + 1.55 * r * math.cos(t) * math.sin(-0.35) + 0.45 * r * math.sin(t) * math.cos(-0.35))
            for t in [i * math.pi / 60 for i in range(60, 121)]]
    d.line(ring, fill=WHITE, width=int(w * 0.9), joint="curve")
    ell(d, cx, cy, r, r, C("#6d28d9"), WHITE, w)
    ell(d, cx - r * 0.25, cy - r * 0.3, r * 0.45, r * 0.3, C("#8b5cf6"))
    front = [(cx + 1.55 * r * math.cos(t) * math.cos(-0.35) - 0.45 * r * math.sin(t) * math.sin(-0.35),
              cy + 1.55 * r * math.cos(t) * math.sin(-0.35) + 0.45 * r * math.sin(t) * math.cos(-0.35))
             for t in [i * math.pi / 60 for i in range(0, 61)]]
    d.line(front, fill=BLACK, width=int(w * 1.9), joint="curve")
    d.line(front, fill=WHITE, width=int(w * 0.9), joint="curve")


def mascot(size=1024, bg=False, seed=5):
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    k = S / 1000.0

    if bg:
        # violet space gradient + stars
        g = Image.linear_gradient("L").resize((S, S))
        top, bottom = C("#3a1c71"), C("#0b0620")
        back = Image.composite(Image.new("RGBA", (S, S), bottom), Image.new("RGBA", (S, S), top), g)
        img.alpha_composite(back)
        d = ImageDraw.Draw(img)
        rnd = random.Random(seed)
        for _ in range(46):
            x, y = rnd.uniform(0.03, 0.97) * S, rnd.uniform(0.03, 0.97) * S
            r = rnd.choice([2, 3, 4, 6]) * k
            d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice([C("#c4b5fd"), C("#ffffff"), C("#a78bfa")]))

    ow = int(11 * k)

    # shadow
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((250 * k, 880 * k, 760 * k, 945 * k), fill=(0, 0, 0, 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14 * k)))
    d = ImageDraw.Draw(img)

    # feet (webbed, duck-like, orange)
    for fx in (365, 600):
        pts = [(fx - 70, 905), (fx - 40, 850), (fx + 40, 850), (fx + 75, 905), (fx + 40, 925), (fx, 905), (fx - 38, 925)]
        pts = [(x * k, y * k) for x, y in pts]
        d.polygon(pts, fill=BILL, outline=BILL_D)
        d.line(pts + [pts[0]], fill=BILL_D, width=int(7 * k), joint="curve")

    # body
    ell(d, 500 * k, 640 * k, 235 * k, 255 * k, GREEN, OUTLINE, ow)
    ell(d, 500 * k, 700 * k, 150 * k, 170 * k, BELLY)
    stitches(d, 500 * k, 640 * k, 218 * k, 238 * k, 25, 155, 14, GREEN_D, 15 * k)

    # arms hugging the planet
    ell(d, 300 * k, 690 * k, 70 * k, 105 * k, GREEN, OUTLINE, ow)
    ell(d, 700 * k, 690 * k, 70 * k, 105 * k, GREEN, OUTLINE, ow)

    # head (wide, frog-like)
    ell(d, 500 * k, 365 * k, 285 * k, 215 * k, GREEN, OUTLINE, ow)
    ell(d, 500 * k, 410 * k, 210 * k, 140 * k, GREEN_L)
    stitches(d, 500 * k, 365 * k, 268 * k, 198 * k, 200, 340, 16, GREEN_D, 14 * k)

    # frog eye bumps
    for ex in (345, 655):
        ell(d, ex * k, 215 * k, 95 * k, 90 * k, GREEN, OUTLINE, ow)
        ell(d, ex * k, 222 * k, 70 * k, 68 * k, WHITE)
        ell(d, (ex + (8 if ex < 500 else -8)) * k, 232 * k, 38 * k, 40 * k, BLACK)
        ell(d, (ex + (8 if ex < 500 else -8) - 12) * k, 215 * k, 12 * k, 12 * k, WHITE)
        ell(d, (ex + (8 if ex < 500 else -8) + 12) * k, 248 * k, 6 * k, 6 * k, WHITE)

    # cheeks
    ell(d, 270 * k, 420 * k, 42 * k, 28 * k, CHEEK)
    ell(d, 730 * k, 420 * k, 42 * k, 28 * k, CHEEK)

    # duck bill (flat, orange) over the frog mouth line
    bill = [(330, 400), (500, 372), (670, 400), (700, 445), (655, 500), (500, 520), (345, 500), (300, 445)]
    bill = [(x * k, y * k) for x, y in bill]
    d.polygon(bill, fill=BILL)
    d.line(bill + [bill[0]], fill=BILL_D, width=int(9 * k), joint="curve")
    ell(d, 430 * k, 430 * k, 13 * k, 9 * k, BILL_D)
    ell(d, 570 * k, 430 * k, 13 * k, 9 * k, BILL_D)
    d.line([(350 * k, 478 * k), (500 * k, 492 * k), (650 * k, 478 * k)], fill=BILL_D, width=int(7 * k), joint="curve")

    # little tuft (duck feather)
    for dx in (-18, 0, 18):
        d.line([(500 * k, 160 * k), ((500 + dx * 1.2) * k, (110 - abs(dx) * 0.5) * k)], fill=OUTLINE, width=int(12 * k))
    d.line([(500 * k, 160 * k), (500 * k, 100 * k)], fill=GREEN_L, width=int(5 * k))

    # planet in the arms
    draw_planet(d, 500 * k, 700 * k, 100 * k, 9 * k)
    ell(d, 300 * k, 700 * k, 50 * k, 70 * k, GREEN)
    ell(d, 700 * k, 700 * k, 50 * k, 70 * k, GREEN)

    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    out = sys.argv[1]
    size = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 1024
    mascot(size, bg="--bg" in sys.argv).save(out)
    print("saved", out)
