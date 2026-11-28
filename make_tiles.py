"""Makes the streaming-service tiles (show art, darkened, with the service logo on top).

Run from the nuvio folder:  uv run --with pillow python make_tiles.py peacock [netflix ...]
Reads src/big_<service>.png (logo) and src/slides/<service>_0.jpg (art), writes images/tile_<service>.jpg (960x540).
Dark logos listed in WHITE are turned white; Peacock's logo is pre-processed (white letters, colored dots).
"""
import sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageStat

W, H = 960, 540
WHITE = {"apple", "max", "disney", "paramount", "prime"}


def whiten(im):
    w = Image.new("RGBA", im.size, (255, 255, 255, 255))
    w.putalpha(im.getchannel("A"))
    return w


def cover(bg):
    r = max(W / bg.width, H / bg.height)
    bg = bg.resize((int(bg.width * r) + 1, int(bg.height * r) + 1), Image.LANCZOS)
    x, y = (bg.width - W) // 2, (bg.height - H) // 2
    return bg.crop((x, y, x + W, y + H))


def make(n):
    bg = cover(Image.open(f"src/slides/{n}_0.jpg").convert("RGB"))
    if ImageStat.Stat(bg.convert("L")).mean[0] > 110:
        bg = ImageEnhance.Brightness(bg).enhance(0.55)
    bg = bg.filter(ImageFilter.GaussianBlur(2))
    shade = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(shade)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=(0, 0, 0, int(110 + 60 * abs(y - H / 2) / (H / 2))))
    t = Image.alpha_composite(bg.convert("RGBA"), shade)
    logo = Image.open(f"src/big_{n}.png").convert("RGBA")
    logo = logo.crop(logo.getbbox())
    if n in WHITE:
        logo = whiten(logo)
    logo.thumbnail((int(W * 0.62), int(H * 0.36)), Image.LANCZOS)
    pos = ((W - logo.width) // 2, (H - logo.height) // 2)
    sh = Image.new("RGBA", logo.size, (0, 0, 0, 0))
    sh.putalpha(logo.getchannel("A").point(lambda v: int(v * 0.7)))
    glow = Image.new("RGBA", (W, H))
    glow.paste(sh, (pos[0] + 3, pos[1] + 5), sh)
    t = Image.alpha_composite(t, glow.filter(ImageFilter.GaussianBlur(8)))
    t.alpha_composite(logo, pos)
    t.convert("RGB").save(f"images/tile_{n}.jpg", quality=88)
    print("made tile", n)


if __name__ == "__main__":
    for name in sys.argv[1:] or ["peacock"]:
        make(name)
