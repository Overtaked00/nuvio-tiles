"""Live TV guide for iGuani -> guide.json (published to the live-data branch by update-live-guide.yml).

Per channel: lineup fields, sources ORDERED by reliability (health.json history; dead ones dropped), status/links/quality
from the health check, and programmes now -> +14 h from epg.pw (US) and Pluto's own guide for Pluto channels.
Programme pictures come from TMDB by title (cached in title_images.json so titles are looked up once), falling back
to the channel logo. Self-healing: if the new guide fails validation, the script exits 2 and nothing is published.
Usage: python3 live/build_guide.py [epg.pw.xml.gz|""] [out.json]
"""
import concurrent.futures as cf, datetime, gzip, io, json, os, re, sys, urllib.parse, urllib.request
from xml.etree import ElementTree as ET
import socket
socket.setdefaulttimeout(90)   # 2026-12-02 18:00 UTC run hung 10 min on a stalled download; normally the step takes ~8 s

HERE = os.path.dirname(os.path.abspath(__file__))
EPG_URL = "https://epg.pw/xmltv/epg_US.xml.gz"
PLUTO_EPG = "https://i.mjh.nz/PlutoTV/us.xml.gz"
# Reference guide used only to check epg.pw's clock. On 2026-11-30 epg.pw's times were 8 h late (China time labelled
# +0000), so every "now playing" was wrong. calibrate() measures the shift on a few big channels and undoes it.
REF_EPG = "https://epgshare01.online/epgshare01/epg_ripper_US2.xml.gz"
REF_ANCHORS = {"ESPN": "ESPN.HD.us2", "ESPN2": "ESPN2.HD.us2", "TLC": "TLC.HD.(US).us2", "ESPN News": "ESPNEWS.HD.us2", "CNN": "CNN.HD.us2", "FOX News": "Fox.News.Channel.HD.us2", "Food Network": "Food.Network.HD.us2"}
HOURS = 24   # a full day ahead, so search and reminders see tonight and tomorrow morning
TMDB_KEY = os.environ.get("TMDB_API_KEY", "")
GENERIC = re.compile(r"^(paid programming|news|local news|sign off|to be announced|tba|programming|off air|.*infomercial.*)$", re.I)
UA = {"User-Agent": "Mozilla/5.0"}

def ts(s):
    d = datetime.datetime.strptime(s[:14], "%Y%m%d%H%M%S")
    off = s[15:].strip() if len(s) > 15 else "+0000"
    sign = 1 if off.startswith("+") else -1
    d -= sign * datetime.timedelta(hours=int(off[1:3] or 0), minutes=int(off[3:5] or 0))
    return d.replace(tzinfo=datetime.timezone.utc)

def iso(d): return d.isoformat().replace("+00:00", "Z")

def open_gz(src, url):
    if src:
        return gzip.open(src)
    return gzip.GzipFile(fileobj=io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()))

def read_programmes(fh, want_ids=None, want_names=None, lo=None, hi=None):
    """{key: [prog]}; key = channel id (want_ids) or display-name (want_names)."""
    names, out = {}, {}
    for ev, el in ET.iterparse(fh, events=("end",)):
        if el.tag == "channel":
            names[el.get("id")] = el.findtext("display-name") or ""
        elif el.tag == "programme":
            cid = el.get("channel")
            key = cid if want_ids is not None and cid in want_ids else (names.get(cid) if want_names is not None and names.get(cid) in want_names else None)
            if key:
                st, en = ts(el.get("start")), ts(el.get("stop"))
                if en > lo and st < hi:
                    icon = el.find("icon"); sub = el.findtext("sub-title"); desc = (el.findtext("desc") or "").strip()
                    out.setdefault(key, []).append({"start": iso(st), "end": iso(en), "title": (el.findtext("title") or "").strip(),
                        "sub": sub.strip() if sub else None, "desc": desc[:220] or None,
                        "img": icon.get("src") if icon is not None else None,
                        "isNew": el.find("new") is not None or el.find("premiere") is not None})
            el.clear()
        elif el.tag == "channel":
            el.clear()
    return out

def calibrate(byepg, chans, lo, hi):
    """Hours to add to epg.pw times so they agree with the reference guide (0 if they already agree or can't tell)."""
    import collections
    want = {v: k for k, v in REF_ANCHORS.items()}
    ref = read_programmes(open_gz(None, REF_EPG), want_ids=set(want), lo=lo, hi=hi)
    diffs = collections.Counter()
    for c in chans:
        rid = REF_ANCHORS.get(c["name"])
        if not rid or not c.get("epg"):
            continue
        rstarts = {}
        for p in ref.get(rid, []):
            rstarts.setdefault(p["title"], []).append(datetime.datetime.fromisoformat(p["start"].replace("Z", "+00:00")))
        for p in byepg.get(c["epg"], []):
            st = datetime.datetime.fromisoformat(p["start"].replace("Z", "+00:00"))
            for r in rstarts.get(p["title"], []):
                h = round((r - st).total_seconds() / 1800) / 2
                if abs(h) <= 14: diffs[h] += 1
    if not diffs:
        print("   epg clock check: no anchor matches, leaving times as they are"); return 0
    best, n = diffs.most_common(1)[0]
    print(f"   epg clock check: shift {best:+} h ({n} matching shows; all: {dict(diffs.most_common(4))})")
    return best if n >= 4 else 0

def shift_progs(byepg, hours, lo, hi):
    if not hours:
        return {k: [p for p in v if p["end"] > iso(lo) and p["start"] < iso(hi)] for k, v in byepg.items()}
    d = datetime.timedelta(hours=hours)
    mv = lambda t: iso(datetime.datetime.fromisoformat(t.replace("Z", "+00:00")) + d)
    out = {}
    for k, v in byepg.items():
        ps = [{**p, "start": mv(p["start"]), "end": mv(p["end"])} for p in v]
        out[k] = [p for p in ps if p["end"] > iso(lo) and p["start"] < iso(hi)]
    return out

def tmdb_image(title):
    """A landscape picture for a show/film title (TV first, then movies)."""
    if not TMDB_KEY:
        return ""
    for kind in ("tv", "movie"):
        try:
            u = f"https://api.themoviedb.org/3/search/{kind}?api_key={TMDB_KEY}&language=en-US&query={urllib.parse.quote(title)}"
            r = json.load(urllib.request.urlopen(u, timeout=15)).get("results") or []
            for x in r[:3]:
                if re.sub(r"\W", "", (x.get("name") or x.get("title") or "").lower()) == re.sub(r"\W", "", title.lower()):
                    p = x.get("backdrop_path") or x.get("poster_path")
                    if p:
                        return "https://image.tmdb.org/t/p/w780" + p
        except Exception:
            pass
    return ""

def score(h):
    hist = (h or {}).get("hist") or []
    return round(sum(hist) / len(hist), 2) if hist else 0.5

from health import src_key, foreign, spanish_ok
from lineup import DEMOTE, FOREIGN

def validate(g, prev_count):
    assert isinstance(g.get("channels"), list) and len(g["channels"]) >= 80, "too few channels"
    assert prev_count == 0 or len(g["channels"]) >= 0.8 * prev_count, "channel count dropped >20%"
    for c in g["channels"]:
        for k in ("num", "name", "cat", "sources", "programs", "status"):
            assert k in c, f"channel {c.get('num')} missing {k}"
        assert c["sources"], f"channel {c['num']} has no sources"

def main():
    src = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else None
    out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "guide.json")
    chans = json.load(open(os.path.join(HERE, "channels.json")))["channels"]
    hp = os.path.join(HERE, "health.json")
    health = json.load(open(hp)) if os.path.exists(hp) else {"channels": {}, "sources": {}}
    ip = os.path.join(HERE, "title_images.json")
    images = json.load(open(ip)) if os.path.exists(ip) else {}
    prev_count = 0
    if os.path.exists(out_path):
        try: prev_count = len(json.load(open(out_path)).get("channels", []))
        except Exception: pass

    now = datetime.datetime.now(datetime.timezone.utc)
    lo, hi = now - datetime.timedelta(hours=1), now + datetime.timedelta(hours=HOURS)
    progs = {}
    try:
        wide = datetime.timedelta(hours=15)
        byepg = read_programmes(open_gz(src, EPG_URL), want_ids={c["epg"] for c in chans if c.get("epg")}, lo=lo - wide, hi=hi + wide)
        try:
            shift = calibrate(byepg, chans, lo - wide, hi + wide)
        except Exception as e:
            print("!! epg clock check failed:", e); shift = 0
        byepg = shift_progs(byepg, shift, lo, hi)
        for c in chans:
            if c.get("epg"): progs[c["num"]] = byepg.get(c["epg"], [])
    except Exception as e:
        print("!! epg.pw failed:", e)
    try:
        need = {c["pluto"]: c["num"] for c in chans if c.get("pluto") and not progs.get(c["num"])}
        if need:
            bypl = read_programmes(open_gz(None, PLUTO_EPG), want_names=set(need), lo=lo, hi=hi)
            for name, num in need.items(): progs[num] = bypl.get(name, [])
    except Exception as e:
        print("!! pluto guide failed:", e)

    # pictures: TMDB by title, cached; new lookups capped per run
    for k in progs:
        seen, uniq = set(), []
        for p in sorted(progs[k], key=lambda p: p["start"]):
            if p["start"] not in seen: seen.add(p["start"]); uniq.append(p)
        progs[k] = uniq
    todo = sorted({p["title"] for ps in progs.values() for p in ps if not p.get("img") and p["title"] and not GENERIC.match(p["title"]) and p["title"] not in images})[:700]
    with cf.ThreadPoolExecutor(8) as ex:
        for t, img in zip(todo, ex.map(tmdb_image, todo)):
            images[t] = img
    json.dump(images, open(ip, "w"), separators=(",", ":"))

    hc, hs = health.get("channels", {}), health.get("sources", {})
    # individual links found to be non-English (live/linklang.py): direct ones are dropped here, ns ones by the worker
    lp = os.path.join(HERE, "linklang.json")
    ll = json.load(open(lp)) if os.path.exists(lp) else {}
    # links of the channels in Spanish, heard in Spanish: right there (the list is shared by link, so leave them out of it)
    split = lambda u: (lambda p: f"{p.scheme}://{p.netloc}{p.path}")(urllib.parse.urlsplit(u))
    es_links = {split(s["url"]) for c in chans if c["cat"] == "Spanish" for s in c["sources"] if s["t"] == "iptv"}
    bad = sorted(k for k, v in ll.items() if foreign(v.get("tags"), v.get("spoken"))
                 and not (k in es_links and spanish_ok(v.get("tags"), v.get("spoken"))))
    # plus links caught playing another country's version of the channel (live/feedcheck.py)
    fp = os.path.join(HERE, "feedcheck.json")
    fc = json.load(open(fp)).get("links", {}) if os.path.exists(fp) else {}
    bad = sorted(set(bad) | {k for k, v in fc.items() if v.get("wrong")})
    badset = set(bad)
    lkey = lambda u: (lambda p: f"{p.scheme}://{p.netloc}{p.path}")(urllib.parse.urlsplit(u))
    out = []
    for c in chans:
        ps = progs.get(c["num"], [])
        for p in ps:
            if not p.get("img"): p["img"] = images.get(p["title"]) or c.get("logo")
        # reliability order; a source that failed its last 6+ checks in a row is dropped (kept if it is the only one)
        dem = set(DEMOTE.get(c["name"], []))
        rank = lambda s: score(hs.get(src_key(s))) * (0.3 if (hs.get(src_key(s)) or {}).get("slate") else 1) - (2 if src_key(s) in dem else 0)
        srcs = sorted(c["sources"], key=lambda s: -rank(s))
        alive = [s for s in srcs if not (len((hs.get(src_key(s)) or {}).get("hist", [])) >= 6 and score(hs.get(src_key(s))) == 0)]
        # wrong language (every audio track tagged non-English) or caught playing a different channel: drop
        alive = [s for s in alive if not (s["t"] == "iptv" and lkey(s["url"]) in badset)]
        if c["name"] in FOREIGN:
            alive = [s for s in alive if src_key(s) not in dem] or alive
        alive = [s for s in alive if (not foreign((hs.get(src_key(s)) or {}).get("lang"), (hs.get(src_key(s)) or {}).get("spoken"))
                 or c["cat"] == "Spanish" and spanish_ok((hs.get(src_key(s)) or {}).get("lang"), (hs.get(src_key(s)) or {}).get("spoken"))) and not (hs.get(src_key(s)) or {}).get("wrong")]
        srcs = [{**s, "score": score(hs.get(src_key(s))),
                 **({"emb": hs[src_key(s)]["emb"]} if s["t"] == "dlhd" and (hs.get(src_key(s)) or {}).get("emb") else {}),
                 # measured by health.py from the video itself (real picture height, Mbps), not the name's "HD"/"4K"
                 **({"h": hs[src_key(s)]["h"]} if (hs.get(src_key(s)) or {}).get("h") else {}),
                 **({"mbps": hs[src_key(s)]["mbps"]} if (hs.get(src_key(s)) or {}).get("mbps") else {}),
                 **({"demoted": True} if src_key(s) in dem or (hs.get(src_key(s)) or {}).get("slate") else {})}
                for s in (alive or srcs[:1])]
        h = hc.get(str(c["num"]), {})
        out.append({"num": c["num"], "name": c["name"], "cat": c["cat"], "logo": c.get("logo"), "id": c["id"], "ids": c["ids"],
                    "sources": srcs, "status": h.get("status", "ok"), "links": h.get("links"), "quality": h.get("quality"),
                    "lastOk": h.get("lastOk"), "programs": ps})
    guide = {"updated": iso(now), "health": health.get("summary"), "badLinks": bad, "channels": out}
    try:
        validate(guide, prev_count)
    except AssertionError as e:
        print("!! guide invalid, NOT publishing:", e); sys.exit(2)
    json.dump(guide, open(out_path, "w"), separators=(",", ":"))
    with_prog = sum(1 for c in out if c["programs"])
    allp = [p for c in out for p in c["programs"]]
    real_img = sum(1 for c in out for p in c["programs"] if p["img"] and p["img"] != c.get("logo"))
    print(f"{len(out)} channels, {with_prog} with programmes, {len(allp)} programmes, "
          f"{round(100*real_img/max(1,len(allp)))}% with a show picture, {os.path.getsize(out_path)//1024} KB")

if __name__ == "__main__":
    main()
