"""Sharp, full-screen hero videos for iGuani's streaming-service tiles.

iGuani shows the hero across the whole screen (no zoom on these videos), so each video is a 1920x1080
slideshow of the service's 5 most popular current shows, made from full-size TMDB backgrounds without
title text (at least 1920 px wide), each filling the whole frame. 6 s per show, 1 s crossfade, seamless
30 s loop, no sound. Output: images/hero_<service>_wide.mp4 (+ _wide.jpg still = first frame)

Run from the nuvio folder:  TMDB_API_KEY=... python3 make_hero_videos_hd.py [netflix ...]
"""
import os
import subprocess
import sys
import tempfile
import urllib.request

from PIL import Image

from update_hero import SERVICES, get   # same "what counts as this service's show" rules as the tile hero

ORIGINAL = "https://image.tmdb.org/t/p/original"
VW, VH = 1920, 620          # the hero area on the TV is ~3.1:1 (full width, top part of the screen)
SHOWS, EACH, FADE, FPS = 5, 6, 1, 25
TOP_BIAS = 0    # (unused now) crops keep the top; see full_frame


def shows_for(rule, n):
    import datetime
    params = dict(sort_by="popularity.desc", include_adult="false", language="en-US",
                  without_genres="10762|10763|10764|10766|10767", with_type="2|4", **{"vote_count.gte": 20})
    today = datetime.date.today()
    if "networks" in rule:
        params.update(with_networks=rule["networks"], with_original_language="en",
                      **{"air_date.gte": (today - datetime.timedelta(days=365)).isoformat()})
    else:
        params.update(watch_region="US", with_watch_providers=rule["providers"], with_watch_monetization_types="flatrate",
                      **{"air_date.gte": (today - datetime.timedelta(days=90)).isoformat()})
    out = []
    for page in (1, 2):
        for s in get("/discover/tv", page=page, **params).get("results", []):
            if len(out) >= n:
                return out
            imgs = [i for i in get(f"/tv/{s['id']}/images", include_image_language="null").get("backdrops", [])
                    if i.get("width", 0) >= 1920]
            if imgs:
                imgs.sort(key=lambda i: (i.get("vote_average", 0), i.get("width", 0)), reverse=True)
                out.append((s["name"], imgs[0]["file_path"]))
    return out


def faces_in(im):
    """Face boxes (x, y, w, h) in a PIL image; empty when OpenCV isn't available or none are found."""
    try:
        import cv2, numpy as np
    except ImportError:
        return []
    g = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2GRAY)
    found = []
    for name in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
        det = cv2.CascadeClassifier(cv2.data.haarcascades + name)
        found += [tuple(map(int, f)) for f in det.detectMultiScale(g, 1.1, 6, minSize=(im.width // 30, im.width // 30))]
    return found


def full_frame(src, dst):
    """Fill the wide hero frame. Best practice: a crop made for this shape, placed around the faces
    (with room above the head) so nobody's head is cut; with no faces found, keep mostly the top."""
    im = Image.open(src).convert("RGB")
    r = max(VW / im.width, VH / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x = (im.width - VW) // 2
    extra = im.height - VH
    # Keep the very top by default (heads sit near the top of almost all show art, and drawn or
    # back-row faces aren't always detected). Only slide the crop down when the detected faces sit
    # low in the picture, and never so far that the highest head gets cut.
    y = 0
    faces = faces_in(im)
    if faces and extra > 0:
        top = min(fy - fh * 0.45 for _, fy, _, fh in faces)
        bottom = max(fy + fh * 1.3 for _, fy, _, fh in faces)
        y = max(0, min(extra, round(bottom - VH), round(top)))
    im.crop((x, y, x + VW, y + VH)).save(dst, quality=95)
    return len(faces)


def make(slug):
    picks = shows_for(SERVICES[slug], SHOWS)
    if len(picks) < 2:
        print(slug, "not enough full-size pictures, skipped"); return
    tmp = tempfile.mkdtemp()
    pics = []
    for i, (name, path) in enumerate(picks):
        raw = f"{tmp}/raw{i}.jpg"
        with urllib.request.urlopen(ORIGINAL + path, timeout=60) as r, open(raw, "wb") as fh:
            fh.write(r.read())
        full_frame(raw, f"{tmp}/{i}.jpg")
        pics.append(f"{tmp}/{i}.jpg")
    seq = pics + pics[:1]                          # end on the first picture -> seamless loop
    clip = EACH + FADE
    args = ["ffmpeg", "-v", "error", "-y"]
    for p in seq:
        args += ["-loop", "1", "-t", str(clip), "-i", p]
    parts = [f"[{i}:v]fps={FPS},trim=duration={clip},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[v{i}]" for i in range(len(seq))]
    last = "v0"
    for i in range(1, len(seq)):
        parts.append(f"[{last}][v{i}]xfade=transition=fade:duration={FADE}:offset={i * EACH}[x{i}]")
        last = f"x{i}"
    loop_len = (len(seq) - 1) * EACH
    parts.append(f"[{last}]trim=start={FADE}:duration={loop_len},setpts=PTS-STARTPTS[out]")
    args += ["-filter_complex", ";".join(parts), "-map", "[out]", "-c:v", "libx264", "-preset", "slow", "-crf", "20",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", f"images/hero_{slug}_wide.mp4"]
    subprocess.run(args, check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.5", "-i", f"images/hero_{slug}_wide.mp4", "-frames:v", "1",
                    "-q:v", "2", f"images/hero_{slug}_wide.jpg"], check=True)
    print(slug, f"{loop_len}s:", ", ".join(n for n, _ in picks))


if __name__ == "__main__":
    for s in sys.argv[1:] or list(SERVICES):
        make(s)
