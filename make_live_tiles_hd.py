"""Makes the Live TV & Sports tiles: brand color + recognizable logo(s) + name + LIVE/CHANNELS badge.

Run from the nuvio folder:  uv run --with pillow python make_live_tiles.py
Reads logos from src/livelogos/*.png (TMDB network/company logos, ICC logo from Wikimedia Commons),
writes images/live_<key>_hd.jpg (1920x1080, full HD; also used as the big hero picture).
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
SRC = "src/livelogos/"
BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
BLACK = "/System/Library/Fonts/Supplemental/Arial Black.ttf"

# key: (label, sublabel, (top color, bottom color), [logos], live?, logo height as share of tile)
# a logo entry is (file, whiten?) — dark logos are turned white so they show on dark tiles
TILES = {
    "live":    ("Live Now", "Every live event right now", ("#d7262f", "#3a0306"), [], True, 0),
    "nfl":     ("NFL", "Every game, live", ("#0b3a8c", "#011a44"), [("nfl.png#shield", False)], True, .46),
    "nba":     ("NBA", "Every game, live", ("#1d428a", "#08183a"), [("nba.png", False)], True, .48),
    "fight":   ("UFC · Boxing · PPV", "Fight nights & pay-per-view", ("#1a1a1a", "#000000"), [("ufc.png", False)], True, .26),
    "wwe":     ("WWE", "Raw · SmackDown · PLEs", ("#2a0a0e", "#000000"), [("wwe.png", False)], True, .42),
    "f1":      ("F1 & Motorsport", "F1 · MotoGP · racing", ("#e10600", "#5a0200"), [("f1.png", True)], True, .17),
    "soccer":  ("Soccer", "MLS · EPL · LaLiga · more", ("#0f4a2b", "#03170c"), [("mls.png", False), ("skysports.png", False)], True, .34),
    "nhl":     ("NHL", "Every game, live", ("#2b2b2b", "#050505"), [("nhlprod.png", False)], True, .46),
    "cricket": ("Cricket", "Every live match", ("#1f2f8f", "#070d33"), [("icc.png", True)], True, .2),
    "news":    ("News", "CNN · FOX News · NBC News", ("#1c2533", "#05080d"), [("cnn.png", False), ("foxnews.png", False), ("nbcnews.png", True)], False, .2),
    "free":    ("Free TV Channels", "Pluto · Tubi · Roku", ("#2b1f4f", "#0b0718"), [("pluto.png", True), ("tubi.png", False), ("roku.png", True)], False, .17),
    "kids":    ("Kids", "Cartoons & family", ("#ff8a00", "#7a2c00"), [("cartoon.png", True), ("nick.png", True)], False, .22),
    "movies":  ("Movies 24/7", "Non-stop movie channels", ("#3d0b0b", "#0a0202"), [("tcm.png", True)], False, .34),
    "india":   ("India · JioHotstar", "Indian channels & cricket", ("#0b1f6e", "#030822"), [("jiohotstar.png", True)], False, .3),
}


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def background(top, bottom):
    a, b = hexrgb(top), hexrgb(bottom)
    bg = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    # soft spotlight behind the logo
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * .18, -H * .15, W * .82, H * .75], fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(180))
    return Image.composite(Image.new("RGB", (W, H), (255, 255, 255)), bg, glow.point(lambda v: v // 3))


def load_logo(name, whiten):
    file, _, part = name.partition("#")
    im = Image.open(SRC + file).convert("RGBA")
    im = im.crop(im.getbbox())
    if part == "shield":  # NFL Network logo: keep just the shield on the left
        # the shield is the first solid blob from the left; stop at the first fully empty column after it
        a = im.getchannel("A")
        cols = [any(a.getpixel((x, y)) > 20 for y in range(0, im.height, 2)) for x in range(im.width)]
        end = next((x for x in range(int(im.height * .5), im.width) if not cols[x]), im.height)
        im = im.crop((0, 0, end, im.height))
        im = im.crop(im.getbbox())
    if whiten:
        white = Image.new("RGBA", im.size, (255, 255, 255, 255))
        white.putalpha(im.getchannel("A"))
        im = white
    return im


def shadowed(canvas, im, pos):
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    a = Image.new("RGBA", im.size, (0, 0, 0, 150))
    a.putalpha(im.getchannel("A").point(lambda v: v * 150 // 255))
    sh.paste(a, (pos[0] + 6, pos[1] + 12), a)
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(20)))
    canvas.alpha_composite(im, pos)


def badge(d, x, y, text, live):
    f = ImageFont.truetype(BLACK, 48)
    w = d.textlength(text, font=f) + (88 if live else 56)
    d.rounded_rectangle([x, y, x + w, y + 80], 16, fill=(229, 9, 20) if live else (245, 245, 248))
    if live:
        d.ellipse([x + 28, y + 28, x + 52, y + 52], fill=(255, 255, 255))
    d.text((x + (68 if live else 28), y + 12), text, font=f, fill=(255, 255, 255) if live else (20, 20, 24))


def make(key, label, sub, colors, logos, live, share, show_badge=True, out=None):
    img = background(*colors).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    area_top, area_bottom = 140, H - 300  # logos sit above the label
    if not logos:  # "Live Now": big LIVE mark
        f = ImageFont.truetype(BLACK, 300)
        tw = d.textlength("LIVE", font=f)
        cx = (W - tw - 140) / 2
        d.ellipse([cx, 300, cx + 100, 400], fill=(255, 255, 255))
        d.text((cx + 140, 170), "LIVE", font=f, fill=(255, 255, 255))
    else:
        ims = [load_logo(n, w) for n, w in logos]
        h = int(H * share)
        ims = [im.resize((max(1, int(im.width * h / im.height)), h), Image.LANCZOS) for im in ims]
        gap = 100
        total = sum(i.width for i in ims) + gap * (len(ims) - 1)
        if total > W * .86:  # too wide: scale all down together
            k = W * .86 / total
            ims = [i.resize((max(1, int(i.width * k)), max(1, int(i.height * k))), Image.LANCZOS) for i in ims]
            total = sum(i.width for i in ims) + gap * (len(ims) - 1)
        x = (W - total) // 2
        for i in ims:
            shadowed(img, i, (x, area_top + (area_bottom - area_top - i.height) // 2))
            x += i.width + gap
    # bottom fade + text
    fade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fade)
    for y in range(H - 380, H):
        fd.line([(0, y), (W, y)], fill=(0, 0, 0, int(170 * (y - (H - 380)) / 380)))
    img.alpha_composite(fade)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((80, H - 264), label, font=ImageFont.truetype(BOLD, 108), fill=(255, 255, 255))
    d.text((84, H - 132), sub, font=ImageFont.truetype(BOLD, 52), fill=(225, 225, 232))
    if show_badge:
        badge(d, 72, 60, "LIVE" if live else "CHANNELS", live)
    img = img.convert("RGB")
    if out:                                   # e.g. the no-LIVE-badge copy at the size Home uses (960x540)
        img.resize((960, 540), Image.LANCZOS).save(out, quality=90)
    else:
        img.save(f"images/live_{key}_hd.jpg", quality=90)


if __name__ == "__main__":
    for k, v in TILES.items():
        make(k, *v)
        # same tile without the LIVE badge: the Home row shows it while that sport has no game on
        # (nuvio-cw swaps live_<key>.jpg <-> live_<key>_off.jpg every 15 min)
        if v[4]:
            make(k, *v, show_badge=False, out=f"images/live_{k}_off.jpg")
        print("made", k)
