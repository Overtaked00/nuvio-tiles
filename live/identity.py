"""Identity check for iGuani Live TV: does each link really show ITS channel?

The health check only knows a link answers. A mislabelled feed (e.g. "FOX News" that is really CNN) answers fine.
This grabs one small frame from every working link (ffmpeg, a few seconds each), fingerprints it (64-bit dHash),
and compares links taken within the same minutes:
  - links of the SAME channel showing the same thing agree with each other;
  - a link whose picture matches ANOTHER channel's link (near-identical frame) but none of its own channel's links
    is marked  sources[key].wrong = "<other channel>"  in health.json -> build_guide drops it, health stops counting it.
Also flags two channels whose links resolve to the same upstream stream URL.
Writes live/identity.json (per-link hash + verdict) and, with --sheet DIR, a contact sheet of every frame for a human look.
Usage: python3 live/identity.py [--top] [--sheet DIR]      (needs ffmpeg; run occasionally, not every hour)
"""
import concurrent.futures as cf, datetime, json, os, re, subprocess, sys, tempfile, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import health as H
from lineup import TOP

SAME = 24        # 256-bit dHash distance <= SAME: same picture (allowing encoding / scaling / a second of delay)

def frame(url, headers, out_png, skip=0):
    hh = "".join(f"{k}: {v}\r\n" for k, v in headers.items() if k != "User-Agent")
    cmd = ["ffmpeg", "-v", "error", "-y", "-rw_timeout", "12000000", "-user_agent", headers.get("User-Agent", H.UA)] + \
          (["-headers", hh] if hh else []) + ["-i", url] + (["-ss", str(skip)] if skip else []) + \
          ["-frames:v", "1", "-vf", "scale=160:90", out_png]
    try:
        subprocess.run(cmd, capture_output=True, timeout=40)
        return os.path.exists(out_png) and os.path.getsize(out_png) > 0
    except Exception:
        return False

def dhash(png):
    """256-bit difference hash from a 17x16 grayscale thumbnail (ffmpeg does the scaling, no Python image library)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", png, "-vf", "scale=17:16,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, timeout=20).stdout
    if len(raw) < 272:
        return None
    bits = 0
    for r in range(16):
        for c in range(16):
            bits = (bits << 1) | (raw[r * 17 + c] > raw[r * 17 + c + 1])
    return bits

def flat(png):
    """A dark / one-colour / low-detail frame (fade, plain ad card) says nothing about identity."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", png, "-vf", "scale=32:18,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, timeout=20).stdout
    if not raw:
        return True
    mean = sum(raw) / len(raw)
    sd = (sum((x - mean) ** 2 for x in raw) / len(raw)) ** 0.5
    return sd < 28 or mean < 30

def inner(u):
    """A proxied link (…/manifest.m3u8?url=<real>) is judged by the real address inside it."""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(u or "").query).get("url")
    return q[0] if q else (u or "")

def ham(a, b):
    return bin(a ^ b).count("1")

def main():
    top_only = "--top" in sys.argv
    sheet = sys.argv[sys.argv.index("--sheet") + 1] if "--sheet" in sys.argv else None
    chans = json.load(open(os.path.join(HERE, "channels.json")))["channels"]
    if top_only:
        chans = [c for c in chans if c["num"] in TOP]
    hp = os.path.join(HERE, "health.json")
    health = json.load(open(hp)) if os.path.exists(hp) else {"sources": {}}
    tmp = sheet or tempfile.mkdtemp()
    os.makedirs(tmp, exist_ok=True)
    jobs = [(c, s) for c in chans for s in c["sources"]]

    def one(job):
        c, s = job
        key, ok, pu = H.test_source(s, True)
        if not ok[0] or not pu:
            return c["num"], key, None, None, None
        png = os.path.join(tmp, f"{c['num']}_{abs(hash(key)) % 10**8}.png")
        if not frame(pu[0], pu[1], png):
            return c["num"], key, None, None, pu[0]
        return c["num"], key, ("flat" if flat(png) else dhash(png)), png, pu[0]

    with cf.ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, jobs))
    name = {c["num"]: c["name"] for c in chans}
    host = lambda u: urllib.parse.urlparse(inner(u)).netloc
    jobd = {H.src_key(s): (c, s) for c, s in jobs}

    def slates(rows):
        """Pictures that are not a channel: one picture on 3+ channels, or on 2 channels via the same host."""
        bad = set()
        for n, k, h, png, u in rows:
            near = [(n2, u2) for n2, k2, h2, _, u2 in rows if n2 != n and ham(h, h2) <= SAME]
            if len({x for x, _ in near}) >= 2 or any(host(u2) == host(u) for _, u2 in near):
                bad.add(k)
        return bad

    got = [r for r in res if r[2] is not None]
    slate = slates([r for r in got if r[2] != "flat"]) | {r[1] for r in got if r[2] == "flat"}
    # a loading / "connecting" card may give way to the channel: look again 8 s in
    def again(r):
        n, k, h, png, u = r
        c, s = jobd[k]
        key, ok, pu = H.test_source(s, True)
        png2 = png.replace(".png", "_8s.png")
        if pu and frame(pu[0], pu[1], png2, skip=8):
            return n, k, ("flat" if flat(png2) else dhash(png2)), png2, pu[0]
        return r
    with cf.ThreadPoolExecutor(6) as ex:
        retried = {r[1]: r for r in ex.map(again, [r for r in got if r[1] in slate])}
    got = [retried.get(r[1], r) for r in got]
    blank = {r[1] for r in got if r[2] == "flat"}          # still black / blank 8 s later: not showing the channel
    got = [r for r in got if r[2] != "flat"]
    slate = slates(got) | blank

    verdict = {}
    for n, k, h, png, u in res:
        if k in blank:
            verdict[k] = {"num": n, "slate": True, "blank": True, "png": os.path.basename(png or "")}
    for n, k, h, png, u in got:
        v = {"num": n, "hash": f"{h:064x}", "png": os.path.basename(png)}
        if k in slate:
            v["slate"] = True
        else:
            own = [ham(h, h2) for n2, k2, h2, _, _ in got if n2 == n and k2 != k and k2 not in slate]
            near_other = [n2 for n2, k2, h2, _, u2 in got if n2 != n and k2 not in slate and ham(h, h2) <= SAME and host(u2) != host(u)]
            if near_other and not any(d <= SAME for d in own):
                v["looks_like"] = sorted({name[x] for x in near_other})
        verdict[k] = v
    # the same upstream stream (ignoring tokens) under two different channels: it belongs to the more specific one
    # ("NBC" vs "NBC News NOW", "CBS" vs "CBS News 24/7", "FOX" vs "LiveNOW from FOX")
    path = lambda u: re.sub(r"[?#].*$", "", inner(u) or "")
    seen = {}
    for n, k, h, png, u in res:
        if u:
            seen.setdefault(path(u), {})[n] = k
    shared = {p: sorted(name[x] for x in ns) for p, ns in seen.items() if len(ns) > 1}
    words = lambda t: set(re.findall(r"[a-z0-9]+", t.lower()))
    for p, ns in seen.items():
        for a in ns:
            for b in ns:
                if a != b and words(name[a]) < words(name[b]) | {"livenow", "from"} and len(name[a]) < len(name[b]):
                    verdict.setdefault(ns[a], {"num": a})["looks_like"] = [name[b]]

    srcs = health.setdefault("sources", {})
    wrong, slated = {}, {}
    for k, v in verdict.items():
        e = srcs.setdefault(k, {"hist": []})
        e.pop("wrong", None); e.pop("slate", None)          # re-judged every run
        if v.get("looks_like"):
            e["wrong"] = ", ".join(v["looks_like"])
            wrong.setdefault(name[v["num"]], []).append((k[:80], v["looks_like"]))
        elif v.get("slate"):
            e["slate"] = True
            slated.setdefault(name[v["num"]], []).append(k[:80])
    json.dump(health, open(hp, "w"), separators=(",", ":"))
    now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    json.dump({"updated": now, "links": verdict, "shared_upstream": shared, "wrong": wrong, "slate": slated},
              open(os.path.join(HERE, "identity.json"), "w"), indent=1)
    if sheet:
        rows = sorted(got, key=lambda x: (x[0], x[1]))
        with open(os.path.join(sheet, "index.html"), "w") as f:
            f.write("<body style='background:#111;color:#ddd;font:12px sans-serif'>")
            cur = None
            for n, k, h, png, u in rows:
                if n != cur:
                    f.write(f"<h3>{n} {name[n]}</h3>"); cur = n
                bad = verdict[k].get("looks_like") or (["slate"] if verdict[k].get("slate") else None)
                f.write(f"<figure style='display:inline-block;margin:4px;{'outline:3px solid red' if bad else ''}'>"
                        f"<img src='{os.path.basename(png)}' width=160><figcaption>{k[:28]}{' ≈ ' + ', '.join(bad) if bad else ''}</figcaption></figure>")
    print(json.dumps({"links_checked": len(res), "frames": len(got), "wrong": wrong, "slate": slated, "shared_upstream": shared}, indent=1))

if __name__ == "__main__":
    main()
