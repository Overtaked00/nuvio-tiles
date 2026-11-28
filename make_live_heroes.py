"""Hero art for the Live TV & Sports tiles, laid out like the streaming services' heroes:
a clean full-HD background (the tile's colours and glow, no text) + a transparent logo the app shows on the left.
Run from the nuvio folder: python3 make_live_heroes.py
  -> images/live_<key>_herobg.jpg (1920x1080) and images/live_<key>_logo.png (transparent)"""
from PIL import Image, ImageDraw, ImageFont
import make_live_tiles_hd as T

def logo_strip(key, logos):
    if not logos:   # "Live Now": a clean red dot + LIVE
        f = ImageFont.truetype(T.BLACK, 260)
        w = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength("LIVE", font=f))
        im = Image.new("RGBA", (w + 190, 300), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.ellipse([0, 95, 110, 205], fill=(255, 255, 255)); d.text((170, 150), "LIVE", font=f, fill="white", anchor="lm")
        return im.crop(im.getbbox())
    ims = [T.load_logo(n, w) for n, w in logos]
    h = 420
    ims = [i.resize((max(1, int(i.width * h / i.height)), h), Image.LANCZOS) for i in ims]
    gap = 90
    out = Image.new("RGBA", (sum(i.width for i in ims) + gap * (len(ims) - 1), h), (0, 0, 0, 0))
    x = 0
    for i in ims:
        out.alpha_composite(i, (x, 0)); x += i.width + gap
    if out.width > 1400:   # several logos: keep the strip a sensible width
        k = 1400 / out.width; out = out.resize((1400, int(h * k)), Image.LANCZOS)
    return out

for key, (label, sub, colors, logos, live, share) in T.TILES.items():
    strip = logo_strip(key, logos)
    bg = T.background(*colors).convert("RGBA")
    # big faded copy of the logo on the right half, so the picture isn't empty there
    k = min(760 / strip.width, 620 / strip.height)
    big = strip.resize((int(strip.width * k), int(strip.height * k)), Image.LANCZOS)
    big.putalpha(big.getchannel("A").point(lambda v: v * 38 // 100))
    bg.alpha_composite(big, (T.W - big.width - 170, (T.H - big.height) // 2 - 60))
    bg.convert("RGB").save(f"images/live_{key}_herobg.jpg", quality=92)
    strip.save(f"images/live_{key}_logo.png", optimize=True)
    print("made", key)
