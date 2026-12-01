"""Language check of every individual Nuvio Sports ("ns") link, not just the first working one per channel.

Why: the TV gets each ns channel's whole link list live from nuviosports. Many of those links are foreign feeds of
the same brand: on 2026-11-30 "CNBC" had CNBC Arabia (Arabic) and CNBC Bazaar (Hindi); "Nat Geo" had Polish,
Bulgarian, Czech, Spanish and Turkish dubs. This job listens to each link (ffprobe tags + 20 s of speech, see
health.spoken_lang), keeps results in live/linklang.json for 3 days, and build_guide.py publishes the non-English
ones as guide.json "badLinks" (scheme://host/path keys), which the worker drops before the TV sees them.
Usage: python3 live/linklang.py [max_new=60]
"""
import concurrent.futures as cf, datetime, json, os, sys, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from health import NS, UA, audio_langs, spoken_lang, foreign

def link_key(u):
    p = urllib.parse.urlsplit(u)
    return f"{p.scheme}://{p.netloc}{p.path}"

def ns_links(nid):
    d = json.load(urllib.request.urlopen(urllib.request.Request(f"{NS}/stream/tv/{nid}.json", headers={"User-Agent": UA}), timeout=30))
    out = []
    for st in d.get("streams", []):
        if not st.get("url"): continue
        h = ((st.get("behaviorHints") or {}).get("proxyHeaders") or {}).get("request") or {}
        out.append((st["url"], {k: v for k, v in h.items() if k in ("Referer", "Origin", "User-Agent")}))
    return out

def main():
    cap = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    chans = json.load(open(os.environ.get("IGUANI_CHANNELS") or os.path.join(HERE, "channels.json")))["channels"]
    path = os.path.join(HERE, "linklang.json")
    db = json.load(open(path)) if os.path.exists(path) else {}
    ids = sorted({s["id"] for c in chans for s in c["sources"] if s["t"] == "ns"})
    links = {}
    def safe(i):
        try: return ns_links(i)
        except Exception: return []
    with cf.ThreadPoolExecutor(8) as ex:
        for lst in ex.map(safe, ids):
            for u, h in lst: links.setdefault(link_key(u), (u, h))
    # direct (iptv) sources too: on 2026-11-30 the CNBC ones were Arabic / Hindi and most Nat Geo ones dubbed
    for c in chans:
        for x in c["sources"]:
            if x["t"] == "iptv":
                h = {}
                if x.get("ref"): h["Referer"] = x["ref"]
                if x.get("ua"): h["User-Agent"] = x["ua"]
                links.setdefault(link_key(x["url"]), (x["url"], h))
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3)).isoformat()[:19] + "Z"
    todo = sorted([k for k in links if db.get(k, {}).get("at", "") < cutoff], key=lambda k: db.get(k, {}).get("at", ""))[:cap]
    def check(k):
        u, h = links[k]
        tags = audio_langs(u, h)
        sp = None if (tags and any(t in ("eng", "en") for t in tags)) else spoken_lang(u, h)
        return k, {"tags": tags, "spoken": sp, "at": datetime.datetime.now(datetime.timezone.utc).isoformat()[:19] + "Z"}
    with cf.ThreadPoolExecutor(4) as ex:
        for k, v in ex.map(check, todo):
            if v["tags"] is None and v["spoken"] is None:   # couldn't tell (dead / blocked here): try again next run
                continue
            db[k] = v
    db = {k: v for k, v in db.items() if k in links}
    json.dump(db, open(path, "w"), separators=(",", ":"))
    bad = [k for k, v in db.items() if foreign(v.get("tags"), v.get("spoken"))]
    print(f"{len(links)} links (ns + direct), {len(todo)} checked now, {len(db)} known, {len(bad)} non-English")

if __name__ == "__main__":
    main()
