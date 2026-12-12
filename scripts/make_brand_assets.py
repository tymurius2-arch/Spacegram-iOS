#!/usr/bin/env python3
"""Generate Spacegram brand assets into a Swiftgram/Telegram-iOS source tree.

Usage: make_brand_assets.py <telegram-ios source dir> [--preview <dir>]

Writes (overwriting the Swiftgram originals):
  * alternative app icons   Telegram/Telegram-iOS/SG*.alticon/SG*@2x|@3x.png
  * primary app icon        Telegram/Telegram-iOS/DefaultAppIcon.xcassets/.../Swiftgram.png
                            Telegram/Telegram-iOS/Swiftgram.icon (icon composer: svg + fill)
  * app badges              Swiftgram/SGAppBadgeAssets/Images.xcassets/*, TelegramUI Components/AppBadge
  * settings row icons      Swiftgram/SGSettingsUI/Images.xcassets/Swiftgram*.imageset
"""
import json
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spacegram_logo as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "assets", "fonts", "Poppins-Bold.ttf")

WHITE = (255, 255, 255, 255)
BLACK = (0, 0, 0, 255)
VIOLET_STARS = None  # default palette in spacegram_logo


def hexc(s, a=255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


# --------------------------------------------------------------------------- backgrounds

def solid(size, c):
    return Image.new("RGBA", (size, size) if isinstance(size, int) else size, c)


def gradient(size, c1, c2, angle=90):
    """Linear gradient from c1 to c2. angle: 90 = top->bottom, 0 = left->right, 45 = diagonal."""
    w, h = (size, size) if isinstance(size, int) else size
    n = max(w, h) * 2
    mask = Image.linear_gradient("L").resize((n, n), Image.BILINEAR).rotate(angle - 90, resample=Image.BILINEAR)
    left, top = (n - w) // 2, (n - h) // 2
    mask = mask.crop((left, top, left + w, top + h))
    return Image.composite(solid((w, h), c2), solid((w, h), c1), mask)


def radial(size, inner, outer):
    w, h = (size, size) if isinstance(size, int) else size
    mask = Image.radial_gradient("L").resize((w, h), Image.BILINEAR)  # 0 centre -> 255 edge
    return Image.composite(solid((w, h), outer), solid((w, h), inner), mask)


# --------------------------------------------------------------------------- layers

def planet_layer(size, line, fill, scale=1.0, cx=0.5, cy=0.5):
    return L.draw_logo(size, background=None, stars=False, scale=scale, cx=cx, cy=cy, line=line, fill=fill)


def stars_layer(size, colors=None, count=40, seed=7, scale=1.0, cx=0.5, cy=0.5, big=False):
    S = size * L.SS
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    def avoid(x, y):
        return math.hypot(x - cx * S, y - cy * S) < 0.30 * S * scale

    L.draw_stars(layer, seed=seed, count=count, colors=colors, avoid=avoid)
    return layer.resize((size, size), Image.LANCZOS)


def glow(layer, color, radius, strength=1.0):
    """Coloured glow behind a layer (uses its alpha-visible white lines)."""
    lum = layer.convert("L")
    mask = lum.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, int(v * strength)))
    g = Image.new("RGBA", layer.size, color)
    g.putalpha(mask)
    return g


def compose(bg, *layers):
    out = bg.copy().convert("RGBA")
    for lay in layers:
        out = Image.alpha_composite(out, lay)
    return out


# --------------------------------------------------------------------------- icon variants

def icon_variant(name, size):
    """Return an RGBA square icon (opaque) for an alternative app icon."""
    S = size
    stars = None
    pl_line, pl_fill = WHITE, BLACK
    star_colors = None
    glow_spec = None
    scale = 1.0

    if name == "SGDefault":
        bg = solid(S, BLACK)
        stars = dict(count=40)
    elif name == "SGBlack":
        bg = solid(S, BLACK)
    elif name == "SGLegacy":
        bg = gradient(S, hexc("#2f80ed"), hexc("#1b4fb4"))
        pl_fill = hexc("#1b4fb4")
    elif name == "SGInverted":
        bg = solid(S, WHITE)
        pl_line, pl_fill = hexc("#6d28d9"), WHITE
    elif name == "SGWhite":
        bg = solid(S, WHITE)
        pl_line, pl_fill = BLACK, WHITE
    elif name == "SGNight":
        bg = gradient(S, hexc("#14174a"), hexc("#050818"))
        pl_fill = hexc("#080b24")
        pl_line = hexc("#e9d5ff")
        stars = dict(count=50, colors=[hexc("#c084fc"), hexc("#f0abfc"), hexc("#a5b4fc"), hexc("#ffffff")])
    elif name == "SGSky":
        bg = gradient(S, hexc("#7dd3fc"), hexc("#1d6fe0"))
        pl_fill = hexc("#1d6fe0")
    elif name == "SGTitanium":
        bg = gradient(S, hexc("#555a60"), hexc("#111214"))
        pl_line, pl_fill = hexc("#e5e7eb"), hexc("#16171a")
    elif name == "SGPro":
        bg = gradient(S, hexc("#6d28d9"), hexc("#f97316"), angle=35)
        pl_fill = hexc("#3b0a8c")
    elif name == "SGDay":
        bg = gradient(S, hexc("#f5efff"), hexc("#d9c8ff"))
        pl_line, pl_fill = hexc("#6d28d9"), hexc("#f1e8ff")
    elif name == "SGGold":
        bg = gradient(S, hexc("#2a2012"), hexc("#050403"))
        pl_line, pl_fill = hexc("#f5c76a"), hexc("#0b0804")
        stars = dict(count=26, colors=[hexc("#f5c76a"), hexc("#c99a3b")])
    elif name == "SGNeon":
        bg = solid(S, hexc("#0a0310"))
        pl_line, pl_fill = hexc("#ff6ad5"), hexc("#0a0310")
        glow_spec = (hexc("#ff2bd0"), 0.018, 1.7)
    elif name == "SGNeonBlue":
        bg = solid(S, hexc("#02060f"))
        pl_line, pl_fill = hexc("#5ee7ff"), hexc("#02060f")
        glow_spec = (hexc("#1ab8ff"), 0.018, 1.7)
    elif name == "SGGlass":
        bg = radial(S, hexc("#5b2a86"), hexc("#0c0414"))
        pl_line, pl_fill = hexc("#ffffff", 235), hexc("#1a0a2e", 255)
        glow_spec = (hexc("#c084fc"), 0.03, 1.0)
    elif name == "SGSparkling":
        bg = gradient(S, hexc("#2a1a6e"), hexc("#07041a"))
        pl_line, pl_fill = hexc("#ffffff"), hexc("#0a0626")
        stars = dict(count=90, colors=[hexc("#ffffff"), hexc("#c4b5fd"), hexc("#a78bfa"), hexc("#f0abfc")])
    elif name == "SGBeta":
        bg = gradient(S, hexc("#3a8bf0"), hexc("#154aa8"))
        pl_fill = hexc("#154aa8")
        # blueprint grid
        d = ImageDraw.Draw(bg)
        step = S // 8
        for i in range(1, 8):
            d.line((i * step, 0, i * step, S), fill=(255, 255, 255, 38), width=max(1, S // 256))
            d.line((0, i * step, S, i * step), fill=(255, 255, 255, 38), width=max(1, S // 256))
    else:
        raise KeyError(name)

    layers = []
    if stars:
        layers.append(stars_layer(S, **stars))
    pl = planet_layer(S, pl_line, pl_fill, scale=scale)
    if glow_spec:
        col, rad, strength = glow_spec
        layers.append(glow(planet_layer(S, WHITE, (0, 0, 0, 0)), col, S * rad, strength))
    layers.append(pl)
    img = compose(bg, *layers)
    if name == "SGBeta" and S >= 100:
        d = ImageDraw.Draw(img)
        f = ImageFont.truetype(FONT, int(S * 0.2))
        d.text((int(S * 0.06), int(S * 0.88)), "β", font=f, fill=WHITE, anchor="ls")
    return img.convert("RGBA")


ALT_ICONS = ["SGDefault", "SGBlack", "SGLegacy", "SGInverted", "SGWhite", "SGNight", "SGSky", "SGTitanium",
             "SGPro", "SGDay", "SGGold", "SGNeon", "SGNeonBlue", "SGGlass", "SGSparkling", "SGBeta"]

# --------------------------------------------------------------------------- badges (279x66 @3x)

BADGE_W, BADGE_H = 279, 66


def badge_variant(kind):
    W, H = BADGE_W * 4, BADGE_H * 4  # supersample
    text_color = WHITE
    stars = None
    pl_line, pl_fill = WHITE, BLACK
    if kind == "default":
        bg = gradient((W, H), hexc("#ff7a3d"), hexc("#e23a1e"), angle=0)
        bg = gradient((W, H), hexc("#14091f"), hexc("#050208"), angle=0)
        stars = dict(count=16)
        pl_fill = hexc("#050208")
    elif kind == "sky":
        bg = gradient((W, H), hexc("#4aa8ff"), hexc("#1d62d8"), angle=0)
        pl_fill = hexc("#1d62d8")
    elif kind == "night":
        bg = gradient((W, H), hexc("#14174a"), hexc("#050818"), angle=0)
        pl_fill = hexc("#080b24")
        text_color = hexc("#f1e8ff")
        stars = dict(count=22, colors=[hexc("#c084fc"), hexc("#f0abfc"), hexc("#a5b4fc")])
    elif kind == "titanium":
        bg = gradient((W, H), hexc("#4a4d52"), hexc("#0d0e10"), angle=90)
        pl_line, pl_fill = hexc("#e5e7eb"), hexc("#16171a")
        text_color = hexc("#d6d9de")
    elif kind == "pro":
        bg = gradient((W, H), hexc("#6d28d9"), hexc("#f97316"), angle=0)
        pl_fill = hexc("#3b0a8c")
    elif kind == "day":
        bg = gradient((W, H), hexc("#f8f2ff"), hexc("#dccaff"), angle=0)
        pl_line, pl_fill = hexc("#6d28d9"), hexc("#f1e8ff")
        text_color = hexc("#6d28d9")
    elif kind == "sparkling":
        bg = gradient((W, H), hexc("#2a1a6e"), hexc("#07041a"), angle=0)
        pl_fill = hexc("#0a0626")
        text_color = hexc("#f4ecff")
        stars = dict(count=34, colors=[hexc("#ffffff"), hexc("#c4b5fd"), hexc("#a78bfa")])
    else:
        raise KeyError(kind)

    img = bg.convert("RGBA")
    # stars: drawn across the pill
    if stars:
        # star field drawn on a 2x canvas and shrunk, so the stars stay tiny; keep them off the text area
        field = Image.new("RGBA", (W * 4, W * 4), (0, 0, 0, 0))
        L.draw_stars(field, seed=11, count=int(stars["count"] * 3), colors=stars.get("colors"))
        field = field.resize((W, W), Image.LANCZOS)
        slice_ = field.crop((0, int(W * 0.40), W, int(W * 0.40) + H))
        img = Image.alpha_composite(img, slice_)

    # planet icon on the left
    ps = int(H * 0.92)
    pl = L.draw_logo(ps, background=None, stars=False, scale=1.18, line=pl_line, fill=pl_fill)
    img.alpha_composite(pl, (int(H * 0.14), (H - ps) // 2))

    # text
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, int(H * 0.46))
    tx = int(H * 0.14) + ps + int(H * 0.02)
    d.text((tx, H // 2 + int(H * 0.02)), "SPACEGRAM", font=f, fill=text_color, anchor="lm")

    # pill mask + hairline border
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=H // 2, fill=255)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    edge = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle((1, 1, W - 2, H - 2), radius=H // 2, outline=(255, 255, 255, 40),
                                           width=3)
    out = Image.alpha_composite(out, edge)
    return out.resize((BADGE_W, BADGE_H), Image.LANCZOS)


BADGES = {
    "Swiftgram/SGAppBadgeAssets/Images.xcassets/SkyAppBadge.imageset/Sky@3x.png": "sky",
    "Swiftgram/SGAppBadgeAssets/Images.xcassets/NightAppBadge.imageset/Night@3-1.png": "night",
    "Swiftgram/SGAppBadgeAssets/Images.xcassets/TitaniumAppBadge.imageset/Titanium@3.png": "titanium",
    "Swiftgram/SGAppBadgeAssets/Images.xcassets/ProAppBadge.imageset/Pro@3.png": "pro",
    "Swiftgram/SGAppBadgeAssets/Images.xcassets/DayAppBadge.imageset/Day@3x.png": "day",
    "Swiftgram/SGAppBadgeAssets/Images.xcassets/SparklingAppBadge.imageset/Sparkling@3.png": "sparkling",
    "submodules/TelegramUI/Images.xcassets/Components/AppBadge.imageset/AppBadge@3x.png": "default",
}

# --------------------------------------------------------------------------- misc icons


def settings_row_icon(pro, size):
    if pro:
        bg = gradient(size, hexc("#7c3aed"), hexc("#f97316"), angle=35)
        img = compose(bg, planet_layer(size, WHITE, hexc("#4c1d95"), scale=1.15))
    else:
        bg = solid(size, BLACK)
        img = compose(bg, stars_layer(size, count=18, seed=3, scale=1.15), planet_layer(size, WHITE, BLACK, scale=1.15))
    return img


def context_menu_glyph(size):
    """Monochrome (tintable) planet glyph on transparent background."""
    return L.draw_logo(size, background=None, stars=False, scale=1.25, line=(0, 0, 0, 255), fill=(0, 0, 0, 0))


SVG_PLANET = None


def planet_svg(size=1024):
    """Planet + stars as a vector for the Icon Composer layer."""
    import random
    S = size
    cx = cy = S / 2
    r = 0.24 * S
    w = 0.034 * S
    a, b = 0.41 * S, 0.115 * S
    ring_w = 0.036 * S
    gap = 0.022 * S
    tilt = -22
    th = math.radians(143)
    nx, ny = a * math.cos(th), b * math.sin(th)
    nr = 0.046 * S
    rnd = random.Random(7)
    stars = []
    colors = ["#a855f7", "#8b5cf6", "#c084fc", "#7c3aed"]
    for _ in range(40):
        x, y = rnd.uniform(0.04, 0.96) * S, rnd.uniform(0.04, 0.96) * S
        if math.hypot(x - cx, y - cy) < 0.30 * S:
            continue
        rr = rnd.choice([0.004, 0.006, 0.008, 0.011, 0.014]) * S
        c = rnd.choice(colors)
        if rr > 0.009 * S:
            k = rr * 0.28
            pts = [(x, y - rr), (x + k, y - k), (x + rr, y), (x + k, y + k), (x, y + rr), (x - k, y + k),
                   (x - rr, y), (x - k, y - k)]
            stars.append('<polygon points="%s" fill="%s"/>' % (" ".join("%.1f,%.1f" % p for p in pts), c))
        else:
            stars.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (x, y, rr, c))
    clip_r = r + ring_w / 2 + gap
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">
<defs><clipPath id="near"><circle cx="0" cy="0" r="{clip_r:.1f}"/></clipPath></defs>
{chr(10).join(stars)}
<g transform="translate({cx} {cy}) rotate({tilt})" fill="none" stroke-linecap="round">
<path d="M {-a:.1f} 0 A {a:.1f} {b:.1f} 0 0 1 {a:.1f} 0" stroke="#fff" stroke-width="{ring_w:.1f}"/>
</g>
<circle cx="{cx}" cy="{cy}" r="{r - w / 2:.1f}" fill="#000" stroke="#fff" stroke-width="{w:.1f}"/>
<g transform="translate({cx} {cy}) rotate({tilt})" fill="none" stroke-linecap="round">
<path d="M {-a:.1f} 0 A {a:.1f} {b:.1f} 0 0 0 {a:.1f} 0" stroke="#000" stroke-width="{ring_w + 2 * gap:.1f}" clip-path="url(#near)"/>
<path d="M {-a:.1f} 0 A {a:.1f} {b:.1f} 0 0 0 {a:.1f} 0" stroke="#fff" stroke-width="{ring_w:.1f}"/>
<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{nr + gap:.1f}" fill="#000" stroke="none"/>
<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{nr - 0.007 * S:.1f}" fill="#000" stroke="#fff" stroke-width="{0.014 * S:.1f}"/>
</g>
</svg>
'''
    return svg


# --------------------------------------------------------------------------- writing


def save_png(img, path, mode="RGBA"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.convert(mode).save(path, optimize=True)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root = os.path.abspath(sys.argv[1])
    preview = None
    if "--preview" in sys.argv:
        preview = os.path.abspath(sys.argv[sys.argv.index("--preview") + 1])
        os.makedirs(preview, exist_ok=True)

    # alternative icons
    for name in ALT_ICONS:
        folder = os.path.join(root, "Telegram", "Telegram-iOS", name + ".alticon")
        for scale, px in (("@2x", 120), ("@3x", 180)):
            img = icon_variant(name, px * 4).resize((px, px), Image.LANCZOS)
            save_png(img, os.path.join(folder, name + scale + ".png"))
        if preview:
            save_png(icon_variant(name, 512), os.path.join(preview, name + ".png"))

    # primary icon: 1024 opaque png + icon composer package
    main_icon = icon_variant("SGDefault", 1024)
    save_png(main_icon, os.path.join(root, "Telegram", "Telegram-iOS", "DefaultAppIcon.xcassets",
                                     "AppIconLLC.appiconset", "Swiftgram.png"), "RGB")
    comp = os.path.join(root, "Telegram", "Telegram-iOS", "Swiftgram.icon")
    if os.path.isdir(comp):
        assets = os.path.join(comp, "Assets")
        for fn in os.listdir(assets):
            os.remove(os.path.join(assets, fn))
        with open(os.path.join(assets, "Planet.svg"), "w", encoding="utf-8") as f:
            f.write(planet_svg())
        jp = os.path.join(comp, "icon.json")
        data = json.load(open(jp, encoding="utf-8"))
        data["fill"] = {"linear-gradient": ["srgb:0.00000,0.00000,0.00000,1.00000",
                                            "srgb:0.00000,0.00000,0.00000,1.00000"],
                        "orientation": data["fill"]["orientation"] if isinstance(data.get("fill"), dict) else
                        {"start": {"x": 0.5, "y": 0}, "stop": {"x": 0.5, "y": 0.7}}}
        for grp in data.get("groups", []):
            for layer in grp.get("layers", []):
                layer["image-name"] = "Planet.svg"
                layer["name"] = "Planet"
                layer["glass"] = False
        json.dump(data, open(jp, "w", encoding="utf-8"), indent=2)

    # badges
    for rel, kind in BADGES.items():
        path = os.path.join(root, rel)
        if os.path.isdir(os.path.dirname(path)):
            save_png(badge_variant(kind), path)
            if preview:
                save_png(badge_variant(kind), os.path.join(preview, "badge_" + kind + ".png"))

    # settings row icons (png replaces the pdf, imageset json updated)
    sg = os.path.join(root, "Swiftgram", "SGSettingsUI", "Images.xcassets")
    for imageset, pro, px in (("SwiftgramSettings", False, 512), ("SwiftgramPro", True, 256)):
        d = os.path.join(sg, imageset + ".imageset")
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if fn.endswith(".pdf"):
                os.remove(os.path.join(d, fn))
        save_png(settings_row_icon(pro, px), os.path.join(d, imageset + ".png"))
        json.dump({"images": [{"filename": imageset + ".png", "idiom": "universal"}],
                   "info": {"author": "xcode", "version": 1}}, open(os.path.join(d, "Contents.json"), "w"), indent=2)
        if preview:
            save_png(settings_row_icon(pro, 256), os.path.join(preview, "row_" + imageset + ".png"))
    # mascot icon for the Plugins row
    d = os.path.join(sg, "SpacegramPlugins.imageset")
    os.makedirs(d, exist_ok=True)
    from PIL import ImageDraw as _Draw
    mascot_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "mascot.png")
    mascot = Image.open(mascot_path).convert("RGBA").resize((236, 236), Image.LANCZOS)
    shade = Image.linear_gradient("L").resize((256, 256))
    icon = Image.composite(Image.new("RGBA", (256, 256), (11, 6, 32, 255)), Image.new("RGBA", (256, 256), (58, 28, 113, 255)), shade)
    icon.alpha_composite(mascot, (10, 10))
    mask = Image.new("L", icon.size, 0)
    _Draw.Draw(mask).rounded_rectangle((0, 0, 255, 255), radius=68, fill=255)
    icon.putalpha(mask)
    save_png(icon, os.path.join(d, "SpacegramPlugins.png"))
    json.dump({"images": [{"filename": "SpacegramPlugins.png", "idiom": "universal"}],
               "info": {"author": "xcode", "version": 1}}, open(os.path.join(d, "Contents.json"), "w"), indent=2)
    d = os.path.join(sg, "SwiftgramContextMenu.imageset")
    if os.path.isdir(d):
        for fn in os.listdir(d):
            if fn.endswith(".pdf"):
                os.remove(os.path.join(d, fn))
        save_png(context_menu_glyph(60), os.path.join(d, "SwiftgramContextMenu.png"))
        json.dump({"images": [{"filename": "SwiftgramContextMenu.png", "idiom": "universal", "scale": "3x"}],
                   "info": {"author": "xcode", "version": 1}}, open(os.path.join(d, "Contents.json"), "w"), indent=2)
    print("brand assets written to", root)


if __name__ == "__main__":
    main()
