"""Health check for iGuani Live TV: tests every source of every channel, keeps a short history per source,
and writes live/health.json:
  sources[key] = {hist: [1,0,..] (last 12), ms, h (picture height), lastOk}
  channels[num] = {status: ok|degraded|off, links, quality, lastOk}
key = "ns:<id>" | "iptv:<url>" | "pluto:<id>".  status: ok = >=2 working sources, degraded = 1, off = 0.
Run hourly by .github/workflows/update-live-guide.yml (a GitHub runner) and by hand from a home Mac
(python3 live/health.py --home) — the home IP is the truth for links tied to the viewer's IP.
"""
import concurrent.futures as cf, datetime, json, os, re, sys, time, urllib.parse, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lineup import TOP

NS = "https://nuviosports.xyz"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36"
HIST = 12
TIMEOUT = 8

def fetch(url, headers=None, n=6000, timeout=TIMEOUT):
    t = time.time()
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})}), timeout=timeout)
    body = r.read(n)
    return r.status, body, int((time.time() - t) * 1000)

def check_url(url, headers=None):
    """(ok, ms, height). HLS: a playlist; a plain live stream: some MPEG-TS bytes."""
    try:
        st, body, ms = fetch(url, headers)
        txt = body.decode("utf-8", "ignore")
        if "#EXTM3U" in txt:
            hs = [int(x) for x in re.findall(r"RESOLUTION=\d+x(\d+)", txt)]
            return True, ms, max(hs) if hs else 0
        if body[:1] == b"G" or b"\x47" in body[:200]:          # MPEG-TS sync byte
            return True, ms, 0
        return False, ms, 0
    except Exception:
        return False, TIMEOUT * 1000, 0

_pluto = {}
def pluto_url(pid):
    if not _pluto:
        q = urllib.parse.urlencode({"appName": "web", "appVersion": "9.0.0", "deviceVersion": "132.0.0", "deviceModel": "web",
            "deviceMake": "chrome", "deviceType": "web", "clientID": str(uuid.uuid4()), "clientModelNumber": "1.0.0", "serverSideAds": "false"})
        b = json.load(urllib.request.urlopen(urllib.request.Request("https://boot.pluto.tv/v4/start?" + q, headers={"User-Agent": UA}), timeout=20))
        _pluto.update(jwt=b["sessionToken"], st=b["servers"]["stitcher"])
    return f"{_pluto['st']}/v2/stitch/hls/channel/{pid}/master.m3u8?jwt={_pluto['jwt']}&masterJWTPassthrough=true"

def test_source(s):
    if s["t"] == "iptv":
        h = {}
        if s.get("ref"): h["Referer"] = s["ref"]
        if s.get("ua"): h["User-Agent"] = s["ua"]
        return "iptv:" + s["url"], check_url(s["url"], h)
    if s["t"] == "pluto":
        try:
            return "pluto:" + s["id"], check_url(pluto_url(s["id"]))
        except Exception:
            return "pluto:" + s["id"], (False, TIMEOUT * 1000, 0)
    # ns: ask the source for today's links, then test the first few
    key = "ns:" + s["id"]
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(f"{NS}/stream/tv/{s['id']}.json", headers={"User-Agent": UA}), timeout=30))
    except Exception:
        return key, (False, 30000, 0)
    for st in [x for x in d.get("streams", []) if x.get("url")][:3]:
        h = ((st.get("behaviorHints") or {}).get("proxyHeaders") or {}).get("request") or {}
        ok = check_url(st["url"], {k: v for k, v in h.items() if k in ("Referer", "Origin", "User-Agent")})
        if ok[0]:
            return key, ok
    return key, (False, TIMEOUT * 1000, 0)

def main():
    home = "--home" in sys.argv
    chans = json.load(open(os.path.join(HERE, "channels.json")))["channels"]
    hp = os.path.join(HERE, "health.json")
    prev = json.load(open(hp)) if os.path.exists(hp) else {"sources": {}}
    jobs = {}
    for c in chans:
        for s in c["sources"]:
            jobs[json.dumps(s, sort_keys=True)] = s
    now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    results = {}
    with cf.ThreadPoolExecutor(12) as ex:
        for key, (ok, ms, h) in ex.map(test_source, jobs.values()):
            results[key] = (ok, ms, h)
    srcs = prev.get("sources", {})
    for key, (ok, ms, h) in results.items():
        e = srcs.get(key, {"hist": []})
        e["hist"] = (e["hist"] + [1 if ok else 0])[-HIST:]
        e["ms"], e["h"] = ms, h or e.get("h", 0)
        if ok: e["lastOk"] = now
        srcs[key] = e
    keys = set(results)
    srcs = {k: v for k, v in srcs.items() if k in keys}           # forget sources no longer in the lineup
    chan = {}
    for c in chans:
        ks = [k for k in (("iptv:" + s["url"]) if s["t"] == "iptv" else (s["t"] + ":" + s["id"]) for s in c["sources"])]
        working = [k for k in ks if results.get(k, (False,))[0]]
        hs = [srcs[k].get("h", 0) for k in working]
        hmax = max(hs) if hs else 0
        q = "1080p" if hmax >= 1000 else "720p" if hmax >= 700 else ("SD" if hmax else ("HD" if working else None))
        last = max([srcs[k].get("lastOk", "") for k in ks if k in srcs] or [""]) or None
        chan[str(c["num"])] = {"status": "ok" if len(working) >= 2 else "degraded" if working else "off",
                               "links": len(working), "quality": q, "lastOk": last}
    top = [chan[str(n)] for n in TOP if str(n) in chan]
    up = sum(1 for x in top if x["status"] != "off")
    summary = {"updated": now, "runner": "home" if home else os.environ.get("RUNNER_NAME", "local"),
               "channels": len(chan), "ok": sum(1 for x in chan.values() if x["status"] == "ok"),
               "degraded": sum(1 for x in chan.values() if x["status"] == "degraded"),
               "off": sum(1 for x in chan.values() if x["status"] == "off"),
               "top60_up_pct": round(100 * up / max(1, len(top)), 1),
               "by_source": {t: f"{sum(1 for k,v in results.items() if k.startswith(t) and v[0])}/{sum(1 for k in results if k.startswith(t))}"
                             for t in ("ns", "iptv", "pluto")}}
    json.dump({"summary": summary, "channels": chan, "sources": srcs}, open(hp, "w"), separators=(",", ":"))
    print(json.dumps(summary))
    return summary

if __name__ == "__main__":
    main()
