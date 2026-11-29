"""Gives every Live TV channel a logo the TV can actually show, and writes live/logos.json {channel name: url}.

Why: 53 of 139 logos did not load on the TV. Most pointed at Wikipedia, which answers "429 Too Many Requests" to
apps, and a few were SVG files the TV can't draw. Order of preference:
  1. the open tv-logo/tv-logos project (clean transparent PNGs, 1,380 US channels) via jsDelivr's CDN
  2. the logo we already had, if it is a PNG/JPG/WebP that loads
  3. a one-time copy of that logo (Wikipedia's PNG rendering for SVGs), saved in this repo under live/logos/
     and served from jsDelivr, so nothing depends on Wikipedia afterwards
build_channels.py applies logos.json on every run. Re-run this script by hand when channels are added:
    python3 live/logos.py
"""
import json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TVLOGOS = "https://cdn.jsdelivr.net/gh/tv-logo/tv-logos@main/countries/united-states/"
OURS = "https://cdn.jsdelivr.net/gh/Overtaked00/nuvio-tiles@main/live/logos/"
UA = "iGuaniLogoFetcher/1.0 (personal TV app; one-time logo copy)"

ALIAS = {
    "nat geo": "national-geographic", "nat geo wild": "national-geographic-wild", "a&e": "a-and-e",
    "investigation discovery": "investigation-discovery", "id": "investigation-discovery",
    "tcm": "turner-classic-movies", "own": "oprah-winfrey-network", "we tv": "we-tv", "trutv": "tru-tv",
    "logo": "logo-tv", "cbs news 24/7": "cbs-news-24-7", "e!": "e-entertainment", "espn news": "espnews",
    "espn 2": "espn-2", "espn2": "espn-2", "mgm+": "mgm-plus", "crime + investigation": "crime-and-investigation",
    "the weather channel": "weather-channel", "c-span": "c-span-1", "fs1": "fox-sports-1", "fs2": "fox-sports-2",
    "golf channel": "nbc-golf-channel", "fox 2 detroit": "fox-2-wjbk", "abc 7 detroit": "abc-7-wxyz",
    "cbs 62 detroit": "cbs-news-detroit", "science channel": "discovery-science", "disney junior": "disney-jr",
    "pbs kids": "pbs-kids-dot-icon", "hbo 2": "hbo-2-hd", "hbo signature": "hbo-signature-hd",
    "hbo zone": "hbo-zone-hd", "usa": "usa-network", "cbs": "cbs-logo-white",
    "abc news live": "abc-news",                     # its own file is refused by the CDN (403)
}


def fold(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def slug(s):
    s = fold(s).lower().replace("&", " and ").replace("+", " plus ")
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s)).strip("-")


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()


def tvlogos_names():
    """File list of the tv-logos repo from GitHub (one API call; uses GITHUB_TOKEN when set, e.g. in Actions)."""
    h = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request("https://api.github.com/repos/tv-logo/tv-logos/git/trees/main?recursive=1", headers=h)
    tree = json.loads(urllib.request.urlopen(req, timeout=60).read())["tree"]
    pre = "countries/united-states/"
    return {t["path"][len(pre):-4] for t in tree if t["path"].startswith(pre) and t["path"].endswith(".png")}


def tvlogo_for(name, names):
    cands = [ALIAS[name.lower()]] if name.lower() in ALIAS else []
    s = slug(name)
    cands += [s, s.replace("-channel", ""), s + "-channel", s.replace("-network", ""), s + "-network",
              s.replace("-tv", ""), s + "-tv"]
    for c in cands:
        for v in (c + "-us", c + "-hz-us", c + "-color-us"):
            if v in names:
                return TVLOGOS + v + ".png"
    return None


def wiki_png(url):
    """A Wikipedia/Wikimedia logo -> its 330 px PNG rendering (a standard size, so it is pre-made)."""
    u = urllib.parse.urlparse(url)
    if "wikimedia.org" not in u.netloc:
        return url
    path = u.path
    m = re.match(r"(/wikipedia/[^/]+)/thumb/(\w/\w\w/[^/]+)/", path)
    if m:
        base, file = m.group(1), m.group(2)
    else:
        m = re.match(r"(/wikipedia/[^/]+)/(\w/\w\w/[^/]+)$", path)
        if not m:
            return url
        base, file = m.group(1), m.group(2)
    fname = file.split("/")[-1]
    suffix = ".png" if fname.lower().endswith(".svg") else ""
    return f"https://upload.wikimedia.org{base}/thumb/{file}/330px-{fname}{suffix}"


def main():
    guide = json.loads(get("https://nuvio-sports.nuvio-cw.workers.dev/live/guide.json")[2])
    channels = [c for c in (guide["channels"] if isinstance(guide, dict) else guide) if not c.get("live")]
    names = tvlogos_names()
    os.makedirs(os.path.join(HERE, "logos"), exist_ok=True)
    out, report = {}, {"tv-logos": 0, "kept": 0, "copied": 0, "none": []}
    for c in channels:
        name, cur = c["name"], c.get("logo") or ""
        t = tvlogo_for(name, names)
        if t:
            out[name] = t; report["tv-logos"] += 1; continue
        if cur and "wikimedia.org" not in cur and "wikia" not in cur and not cur.lower().split("?")[0].endswith(".svg"):
            try:
                st, ct, body = get(cur)
                if st == 200 and "svg" not in ct and len(body) > 500:
                    out[name] = cur; report["kept"] += 1; continue
            except Exception:
                pass
        src = wiki_png(cur) if cur else None
        if src:
            try:
                time.sleep(2)                                   # polite: one request every 2 s
                st, ct, body = get(src)
                if st == 200 and "svg" not in ct and len(body) > 500:
                    ext = ".jpg" if "jpeg" in ct else ".webp" if "webp" in ct else ".png"
                    fn = slug(name) + ext
                    open(os.path.join(HERE, "logos", fn), "wb").write(body)
                    out[name] = OURS + fn; report["copied"] += 1; continue
            except Exception as e:
                print("  copy failed:", name, e, file=sys.stderr)
        report["none"].append(name)
    json.dump(out, open(os.path.join(HERE, "logos.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
