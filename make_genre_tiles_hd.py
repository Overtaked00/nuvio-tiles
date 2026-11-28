"""Full-HD Genres and Franchises tiles: the original full-size TMDB background, a soft shade, and the big
white name in the middle (same look as the design's tiles, which were 660 px screenshots).
Run from the nuvio folder: python3 make_genre_tiles_hd.py   ->  images/<genre|franchise>_<key>_hd.jpg (1920x1080)"""
import io, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
TILES = {  # file stem: (label, TMDB backdrop id)  — same pictures as the design
    "genre_action": ("Action", "raph7qjAGTMXaIjVxt6ZDSXRzUr"), "genre_comedy": ("Comedy", "4bG49jVR7NrCNQjahDUsDqvIwle"),
    "genre_horror": ("Horror", "iYqSQaWDttQIQzsxg9xHyg0bttG"), "genre_scifi": ("Sci-Fi", "eZ239CUp1d6OryZEBPnO2n87gMG"),
    "genre_drama": ("Drama", "neeNHeXjMF5fXoCJRsOmkNGC7q"), "genre_fantasy": ("Fantasy", "577eXC8wFQT0eUrJcgznSiFPRmk"),
    "genre_anime": ("Anime", "nTvM4mhqNlHIvUkI1gVnW6XP7GG"), "genre_family": ("Family", "p5ozvmdgsmbWe0H8Xk7Rc8SCwAB"),
    "franchise_marvel": ("Marvel", "q3jHCb4dMfYF6ojikKuHd6LscxC"), "franchise_starwars": ("Star Wars", "ajztm40qDPqMONaSJhQ2PaNe2Xd"),
    "franchise_spiderverse": ("Spider-Verse", "kVd3a9YeLGkoeR50jGEXM6EqseS"), "franchise_dune": ("Dune", "eZ239CUp1d6OryZEBPnO2n87gMG"),
    "franchise_alien": ("Alien", "iYqSQaWDttQIQzsxg9xHyg0bttG"),
}

def make(stem, label, bd):
    raw = urllib.request.urlopen(f"https://image.tmdb.org/t/p/original/{bd}.jpg", timeout=60).read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    r = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((x, y, x + W, y + H)).convert("RGBA")
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 70))                      # soft overall shade so the name reads
    im.alpha_composite(shade)
    f = ImageFont.truetype(FONT, 190)
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(txt)
    d.text((W / 2, H / 2), label, font=f, fill=(0, 0, 0, 200), anchor="mm")
    im.alpha_composite(txt.filter(ImageFilter.GaussianBlur(22)))          # glow-shadow behind the name
    ImageDraw.Draw(im).text((W / 2, H / 2), label, font=f, fill="white", anchor="mm")
    im.convert("RGB").save(f"images/{stem}_hd.jpg", quality=90)

if __name__ == "__main__":
    for stem, (label, bd) in TILES.items():
        make(stem, label, bd); print("made", stem)
