"""Makes the animated slideshow tiles (animated WebP) shown when a tile is selected.

Run from the nuvio folder:  uv run --with pillow python make_slideshows.py
Reads src/big_<service>.png (logos) and src/slides/<service>_0..3.jpg (show art),
writes images/slideshow_<service>.webp.
"""
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageStat

W, H = 640, 360
SERVICES = ["netflix", "hulu", "disney", "max", "prime", "apple", "paramount", "peacock", "crunchyroll"]
WHITE = {"apple", "max", "disney", "paramount", "prime"}  # dark logos made white


def whiten(im):
    w = Image.new("RGBA", im.size, (255, 255, 255, 255))
    w.putalpha(im.getchannel("A"))
    return w


def cover(bg):
    r = max(W / bg.width, H / bg.height)
    bg = bg.resize((int(bg.width * r) + 1, int(bg.height * r) + 1), Image.LANCZOS)
    x, y = (bg.width - W) // 2, (bg.height - H) // 2
    return bg.crop((x, y, x + W, y + H))


shade = Image.new("RGBA", (W, H))
d = ImageDraw.Draw(shade)
for y in range(H):
    d.line([(0, y), (W, y)], fill=(0, 0, 0, int(100 + 60 * abs(y - H / 2) / (H / 2))))

for n in SERVICES:
    logo = Image.open(f"src/big_{n}.png").convert("RGBA")
    logo = logo.crop(logo.getbbox())
    if n in WHITE:
        logo = whiten(logo)
    logo.thumbnail((int(W * 0.62), int(H * 0.36)), Image.LANCZOS)
    pos = ((W - logo.width) // 2, (H - logo.height) // 2)
    sh = Image.new("RGBA", logo.size, (0, 0, 0, 0))
    sh.putalpha(logo.getchannel("A").point(lambda v: int(v * 0.7)))
    glow = Image.new("RGBA", (W, H))
    glow.paste(sh, (pos[0] + 2, pos[1] + 4), sh)
    glow = glow.filter(ImageFilter.GaussianBlur(6))

    slides = []
    for i in range(4):
        bg = cover(Image.open(f"src/slides/{n}_{i}.jpg").convert("RGB"))
        if ImageStat.Stat(bg.convert("L")).mean[0] > 110:  # tame very bright art
            bg = ImageEnhance.Brightness(bg).enhance(0.55)
        t = Image.alpha_composite(bg.convert("RGBA"), shade)
        t = Image.alpha_composite(t, glow)
        t.alpha_composite(logo, pos)
        slides.append(t.convert("RGB"))

    frames, durations = [], []
    for i, s in enumerate(slides):
        frames.append(s)
        durations.append(1800)  # hold each show ~2 s
        nxt = slides[(i + 1) % len(slides)]
        for k in range(1, 6):  # short crossfade
            frames.append(Image.blend(s, nxt, k / 6))
            durations.append(70)
    frames[0].save(f"images/slideshow_{n}.webp", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, quality=72, method=4)
    print("made", n, flush=True)
