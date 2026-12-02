"""Health check for iGuani Live TV: tests every source of every channel, keeps a short history per source,
and writes live/health.json:
  sources[key] = {hist: [1,0,..] (last 12), ms, h (picture height), lastOk}
  channels[num] = {status: ok|degraded|off, links, quality, lastOk}
key = "ns:<id>" | "iptv:<url>" | "pluto:<id>" | "cdnlive:<name>" | "dlhd:<DaddyLive channel number>".  status: ok = >=2 working sources, degraded = 1, off = 0.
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

def is_video(b):
    """The first bytes of a real video segment: MPEG-TS sync byte, fragmented MP4 box, or an ID3-tagged TS/AAC chunk."""
    return b[:1] == b"G" or b[4:8] in (b"ftyp", b"styp", b"moof", b"sidx") or b[:3] == b"ID3"

def check_url(url, headers=None):
    """(ok, ms, height). Follows an HLS playlist down to its first video segment (2 KB of it) — a playlist that answers
    while its video does not is a black screen on the TV. A plain live stream: some MPEG-TS bytes."""
    try:
        st, body, ms = fetch(url, headers, n=200000)
        hmax, enc = 0, False
        for depth in range(4):
            txt = body.decode("utf-8", "ignore")
            if "#EXTM3U" not in txt[:300]:
                # an encrypted segment (EXT-X-KEY, e.g. Pluto) is random bytes: any real chunk counts
                return ((len(body) >= 188) if enc else is_video(body), ms, hmax)
            enc = enc or bool(re.search(r"#EXT-X-KEY:METHOD=(?!NONE)", txt))
            hs = [int(x) for x in re.findall(r"RESOLUTION=\d+x(\d+)", txt)]
            hmax = max(hs + [hmax])
            uris = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith("#")]
            if not uris:
                return False, ms, hmax
            # a master playlist: its first variant; a media playlist: its newest segment
            nxt = uris[0] if "#EXT-X-STREAM-INF" in txt else uris[-1]
            url = urllib.parse.urljoin(url, nxt)
            st, body, _ = fetch(url, headers, n=2000 if "#EXT-X-STREAM-INF" not in txt and not nxt.split("?")[0].endswith(".m3u8") else 200000)
        return False, ms, hmax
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

CDNLIVE = "https://cdnlivetv.tv"
CDN_H = {"Referer": CDNLIVE + "/", "Origin": CDNLIVE}

def cdnlive_url(name, code=""):
    """cdnlivetv free player page -> its playlist URL (the page splits it into base64 chunks)."""
    import base64
    page = f"{CDNLIVE}/api/v1/channels/player/?" + urllib.parse.urlencode({"name": name, "code": code, "user": "cdnlivetv", "plan": "free"})
    _, body, _ = fetch(page, CDN_H, n=400000, timeout=15)
    h = body.decode("utf-8", "ignore")
    dec = re.search(r"function (\w+)\(s\)\{[^}]*atob", h)
    a = dec and re.search(r"var (\w+)=((?:" + dec.group(1) + r"\(\w+\)\+?)+);\s*var _p2pMode", h)
    if not a:
        return None
    vs = dict(re.findall(r"var (\w+)='([A-Za-z0-9+/=_-]+)'", h))
    b64 = lambda v: base64.b64decode(v.replace("-", "+").replace("_", "/") + "=" * (-len(v) % 4)).decode("utf-8", "ignore")
    u = "".join(b64(vs.get(x, "")) for x in re.findall(dec.group(1) + r"\((\w+)\)", a.group(2)))
    return u if ".m3u8" in u else None

DLHD = "https://thedaddy.li"
# DaddyLive's embed hosts 403 the Windows-Chrome UA above (a common scraper UA); any other browser/app UA passes
DL_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36"
_dlhd_embed = {}
import threading
_dlhd_lock = threading.Lock()        # channel pages (650 KB) one at a time, 2 s apart: be gentle with the site
def dlhd_econfig(raw):
    """DaddyLive embed players (waterera.net / assetrage.net family) carry their config as _econfig='...':
    base64 -> 4 equal parts, drop the decoy char at index 3 of each, base64-decode each into slots [2,0,3,1],
    join, base64-decode -> JSON {stream_url, ...}."""
    import base64
    b = lambda s: base64.b64decode(s + "=" * (-len(s) % 4)).decode("latin-1")
    d = b(raw); n = -(-len(d) // 4)
    out = [""] * 4
    for i, o in enumerate((2, 0, 3, 1)):
        p = d[i * n:(i + 1) * n]
        out[o] = b(p[:3] + p[4:])
    return json.loads(b("".join(out)))

def dlhd_url(cid, embed=None):
    """DaddyLive channel <cid> -> (signed playlist URL, headers). The default player (dembed.st) needs a Cloudflare
    Turnstile ticket, so we use the site's "cast" player instead: /cast/stream-<cid>.php embeds a page whose
    _econfig holds a plain signed HLS URL (?s=..&e=<unix expiry>, valid ~6 h). Segments need the embed's Referer."""
    emb = embed or _dlhd_embed.get(cid)
    for attempt in range(2):
        if not emb:
            with _dlhd_lock:
                _, body, _ = fetch(f"{DLHD}/cast/stream-{cid}.php", {"Referer": f"{DLHD}/watch.php?id={cid}", "User-Agent": DL_UA}, n=1500000, timeout=20)
                time.sleep(2)
            m = re.search(rb'<iframe[^>]+src="(https://[^"]+)"', body)
            if not m:
                return None
            emb = m.group(1).decode()
        try:
            _, body, _ = fetch(emb, {"Referer": DLHD + "/", "User-Agent": DL_UA}, n=600000, timeout=15)
            m = re.search(rb"_econfig\s*=\s*'([^']+)'", body)
            u = m and (lambda c: c.get("stream_url") or c.get("stream_url_nop2p"))(dlhd_econfig(m.group(1).decode()))
        except Exception:
            u = None
        if u and ".m3u8" in u:
            _dlhd_embed[cid] = emb
            o = "https://" + urllib.parse.urlparse(emb).netloc
            return u, {"Referer": o + "/", "Origin": o, "User-Agent": DL_UA}
        emb = None                                   # the cached embed went stale: look it up again
    return None

def src_key(s):
    return ("iptv:" + s["url"]) if s["t"] == "iptv" else f"{s['t']}:{s['id']}"

def playable(s):
    """[(url, headers)] the TV would try for this source (ns/pluto/cdnlive/dlhd resolved now)."""
    if s["t"] == "iptv":
        h = {}
        if s.get("ref"): h["Referer"] = s["ref"]
        if s.get("ua"): h["User-Agent"] = s["ua"]
        return [(s["url"], h)]
    if s["t"] == "pluto":
        return [(pluto_url(s["id"]), {})]
    if s["t"] == "cdnlive":
        u = cdnlive_url(s["id"], s.get("code", ""))
        return [(u, dict(CDN_H))] if u else []
    if s["t"] == "dlhd":
        r = dlhd_url(str(s["id"]), s.get("emb"))
        return [r] if r else []
    d = json.load(urllib.request.urlopen(urllib.request.Request(f"{NS}/stream/tv/{s['id']}.json", headers={"User-Agent": UA}), timeout=30))
    out = []
    for st in [x for x in d.get("streams", []) if x.get("url")][:3]:
        h = ((st.get("behaviorHints") or {}).get("proxyHeaders") or {}).get("request") or {}
        out.append((st["url"], {k: v for k, v in h.items() if k in ("Referer", "Origin", "User-Agent")}))
    return out

def test_source(s, want_url=False):
    key = src_key(s)
    try:
        cands = playable(s)
    except Exception:
        cands = []
    for u, h in cands:
        ok = check_url(u, h)
        if ok[0]:
            return (key, ok, (u, h)) if want_url else (key, ok)
    bad = (False, TIMEOUT * 1000, 0)
    return (key, bad, None) if want_url else (key, bad)

ENGLISHISH = {"eng", "en", "und", "?", "mul", "mis", "zxx", "org", "qaa"}
def audio_langs(url, headers):
    """Audio language tags of a stream (ffprobe), e.g. ['eng'] / ['spa'] / ['?'] (untagged); None if it can't tell."""
    import shutil, subprocess
    if not shutil.which("ffprobe"):
        return None
    hh = "".join(f"{k}: {v}\r\n" for k, v in headers.items() if k != "User-Agent")
    cmd = ["ffprobe", "-v", "error", "-rw_timeout", "10000000", "-analyzeduration", "4000000", "-probesize", "3000000",
           "-user_agent", headers.get("User-Agent", UA)] + (["-headers", hh] if hh else []) + \
          ["-show_entries", "stream=codec_type:stream_tags=language", "-of", "json", url]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        st = [x for x in json.loads(p.stdout or "{}").get("streams", []) if x.get("codec_type") == "audio"]
        return sorted({((x.get("tags") or {}).get("language") or "?").lower() for x in st}) if st else None
    except Exception:
        return None

def foreign(langs, spoken=None):
    """True when every audio track is tagged with a non-English language, or the tags say nothing useful
    (untagged/und) and listening to it found another language (see spoken_lang)."""
    if langs and not any(l in ENGLISHISH for l in langs):
        return True
    if spoken and spoken.get("lang") != "en" and spoken.get("p", 0) >= 0.8 and not any(l in ("eng", "en") for l in (langs or [])):
        return True
    return False

_WHISPER = None
def spoken_lang(url, headers):
    """Listen to 20 s of a stream and name its spoken language (faster-whisper "tiny", language detection only).
    Catches dubbed feeds whose audio is untagged: e.g. a Nat Geo link playing a Spanish or Polish voice-over.
    Returns {"lang": "es", "p": 0.97, "at": iso} or None (no ffmpeg/whisper, dead link, silence)."""
    global _WHISPER
    import shutil, subprocess, tempfile, wave
    if not shutil.which("ffmpeg"):
        return None
    try:
        from faster_whisper import WhisperModel
        import numpy as np
    except Exception:
        return None
    hh = "".join(f"{k}: {v}\r\n" for k, v in headers.items() if k != "User-Agent")
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "a.wav")
        cmd = ["ffmpeg", "-v", "error", "-rw_timeout", "10000000", "-user_agent", headers.get("User-Agent", UA)] + \
              (["-headers", hh] if hh else []) + ["-i", url, "-t", "20", "-vn", "-ac", "1", "-ar", "16000", wav]
        try:
            subprocess.run(cmd, capture_output=True, timeout=45)
            w = wave.open(wav); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        except Exception:
            return None
    if len(a) < 16000 * 8 or float(np.abs(a).mean()) < 0.003:
        return None
    if _WHISPER is None:
        _WHISPER = WhisperModel("tiny", device="cpu", compute_type="int8")
    try:
        lang, p, _ = _WHISPER.detect_language(a)
    except Exception:
        _, info = _WHISPER.transcribe(a, beam_size=1); lang, p = info.language, info.language_probability
    return {"lang": lang, "p": round(float(p), 2), "at": datetime.datetime.now(datetime.timezone.utc).isoformat()[:19] + "Z"}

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
    results, played = {}, {}
    with cf.ThreadPoolExecutor(12) as ex:
        for key, (ok, ms, h), pu in ex.map(lambda s: test_source(s, True), jobs.values()):
            results[key] = (ok, ms, h); played[key] = pu
    srcs = prev.get("sources", {})
    # audio language of direct links, probed once per link (kept in health.json), at most 150 new ones per run
    todo = [k for k, pu in played.items() if pu and k.startswith("iptv:") and "lang" not in srcs.get(k, {})][:150]
    with cf.ThreadPoolExecutor(6) as ex:
        for k, lg in zip(todo, ex.map(lambda k: audio_langs(*played[k]), todo)):
            if lg is not None:
                srcs.setdefault(k, {"hist": []})["lang"] = lg
    # spoken language of working links whose tags don't say English: 40 per run, re-checked after 3 days
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3)).isoformat()[:19] + "Z"
    need = [k for k, pu in played.items() if pu and results.get(k, (False,))[0]
            and not any(l in ("eng", "en") for l in (srcs.get(k, {}).get("lang") or []))
            and (srcs.get(k, {}).get("spoken") or {}).get("at", "") < cutoff]
    need.sort(key=lambda k: (srcs.get(k, {}).get("spoken") or {}).get("at", ""))
    with cf.ThreadPoolExecutor(4) as ex:
        for k, sp in zip(need[:40], ex.map(lambda k: spoken_lang(*played[k]), need[:40])):
            if sp:
                srcs.setdefault(k, {"hist": []})["spoken"] = sp
    for key, (ok, ms, h) in results.items():
        e = srcs.get(key, {"hist": []})
        if key.startswith("dlhd:") and _dlhd_embed.get(key[5:]):
            e["emb"] = _dlhd_embed[key[5:]]                      # the embed page that worked: the TV's shortcut
        e["hist"] = (e["hist"] + [1 if ok else 0])[-HIST:]
        e["ms"], e["h"] = ms, h or e.get("h", 0)
        if ok: e["lastOk"] = now
        srcs[key] = e
    keys = set(results)
    srcs = {k: v for k, v in srcs.items() if k in keys}           # forget sources no longer in the lineup
    chan = {}
    for c in chans:
        ks = [src_key(s) for s in c["sources"]]
        working = [k for k in ks if results.get(k, (False,))[0] and not foreign(srcs.get(k, {}).get("lang"), srcs.get(k, {}).get("spoken"))
                   and not srcs.get(k, {}).get("wrong") and not srcs.get(k, {}).get("slate")]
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
                             for t in ("ns", "iptv", "pluto", "cdnlive", "dlhd")}}
    json.dump({"summary": summary, "channels": chan, "sources": srcs}, open(hp, "w"), separators=(",", ":"))
    print(json.dumps(summary))
    return summary

if __name__ == "__main__":
    main()
