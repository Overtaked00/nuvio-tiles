"""live/channels.json: the iGuani Live TV lineup with EVERY source that carries each channel.

Sources (each optional — if one is down or changes shape, the previous run's sources for it are kept):
  ns    nuviosports.xyz "24/7 Live TV" catalog (DaddyLive / ScoreZone / CDN feeds; links are fetched live by the Worker)
  iptv  iptv-org/iptv public API (community-maintained public stream links, re-checked by the health job)
  pluto Pluto TV free channels (the TV opens its own Pluto session)
  iptv  (via usa-tv-next) yowmamasita/usa-tv-next: a daily-checked catalog of public US links (shared-login URLs excluded)
  iptv  (via TVNow) tvnow.st public channel API: direct HLS links (sent with its Referer)
  cdnlive cdnlivetv.tv free player pages, resolved on the TV (decode the page -> short-lived token playlist)
  iptv  (via official) the stations' own free streams from their websites (lineup.OFFICIAL)
  dlhd  DaddyLive (thedaddy.li) US 24/7 channels, each checked by ear and picture (lineup.DLHD); resolved on the TV
Usage: python3 live/build_channels.py [epg.pw.xml.gz]
"""
import gzip, io, json, os, re, sys, urllib.parse, urllib.request
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lineup import LINEUP, IPTV_EXTRA, PLUTO, PLUTO_IDS, OFFICIAL, DLHD

NS = "https://nuviosports.xyz"
IPTV = "https://iptv-org.github.io/api"
UA = {"User-Agent": "Mozilla/5.0"}
MAX_IPTV = 6
MAX_UTN = 5
UTN_TAR = "https://codeload.github.com/yowmamasita/usa-tv-next/tar.gz/refs/heads/main"
TVNOW = "https://tvnow.st"
CDNLIVE_API = "https://api.cdnlivetv.is/api/v1/channels/?user=cdnlivetv&plan=free"
# links that carry someone's IPTV login (Xtream/Stalker style) are never used
CRED = re.compile(r"/live/[^/]+/[^/]+/\d+|get\.php\?|username=|password=|/[^/]{3,}/[^/]{3,}/\d+(\.ts|\.m3u8)?$", re.I)

def log(*a): print(*a, flush=True)

# Logos the TV can show (made by live/logos.py: tv-logos PNGs, or copies in live/logos/) win over source logos,
# which were often Wikipedia SVGs that the TV can't draw or that Wikipedia refuses ("429") to apps.
try:
    LOGOS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logos.json")))
except Exception:
    LOGOS = {}

def get_json(url, headers=None, timeout=90):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=timeout))

def norm(n):
    n = (n or "").replace("📺", "").strip().lower()
    n = re.sub(r"\(.*?\)", "", n)
    return re.sub(r"[^a-z0-9+&!]+", " ", n).strip()

def ns_networks():
    out = []
    for i in range(40):
        m = get_json(f"{NS}/catalog/tv/nuvio_sports_networks/skip={i*100}.json", timeout=60).get("metas", [])
        if not m:
            break
        out += m
    if len(out) < 500:
        raise RuntimeError(f"nuviosports networks shrank to {len(out)}")
    return out

def iptv_data():
    ch = get_json(f"{IPTV}/channels.json"); st = get_json(f"{IPTV}/streams.json"); lg = get_json(f"{IPTV}/logos.json")
    if len(ch) < 1000 or len(st) < 1000:
        raise RuntimeError("iptv-org API looks broken")
    return ch, st, lg

def pluto_channels():
    import uuid
    q = urllib.parse.urlencode({"appName": "web", "appVersion": "9.0.0", "deviceVersion": "132.0.0", "deviceModel": "web",
        "deviceMake": "chrome", "deviceType": "web", "clientID": str(uuid.uuid4()), "clientModelNumber": "1.0.0", "serverSideAds": "false"})
    b = get_json("https://boot.pluto.tv/v4/start?" + q)
    d = get_json("https://service-channels.clusters.pluto.tv/v2/guide/channels?channelIds=&offset=0&limit=1000&sort=number%3Aasc",
                 headers={"Authorization": "Bearer " + b["sessionToken"]})
    return {c["name"]: c for c in d.get("data", [])}

def compact(n):
    return re.sub(r"[^a-z0-9]", "", norm(n).replace("&", "and"))

def utn_data():
    """usa-tv-next as one tarball download: {compact name: [stream, ...]}"""
    import tarfile
    raw = urllib.request.urlopen(urllib.request.Request(UTN_TAR, headers=UA), timeout=120).read()
    tf = tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz")
    files = {m.name.split("/", 1)[1]: m for m in tf.getmembers() if m.isfile() and "/" in m.name}
    cat = json.load(tf.extractfile(files["catalog/tv/all.json"]))["metas"]
    out = {}
    for m in cat:
        f = files.get(f"stream/tv/{m['id']}.json")
        if f:
            st = [x for x in json.load(tf.extractfile(f)).get("streams", []) if x.get("url") and not CRED.search(x["url"])]
            out.setdefault(compact(m["name"]), []).extend(st)
    if len(out) < 100:
        raise RuntimeError(f"usa-tv-next shrank to {len(out)} channels")
    return out

def tvnow_data():
    ch = get_json(f"{TVNOW}/api/channels", timeout=30)["channels"]
    if len(ch) < 50:
        raise RuntimeError("TVNow list shrank")
    out = {}
    for c in ch:
        if c.get("playback"):
            for k in {compact(c["name"]), compact(c["slug"].replace("-and-", " and ").replace("-", " "))}:
                out.setdefault(k, c)
    return out

def cdnlive_data():
    d = get_json(CDNLIVE_API, timeout=30)
    L = next(v for v in d.values() if isinstance(v, list)) if isinstance(d, dict) else d
    out = {}
    for c in L:
        nm = c.get("name") or ""
        if not re.search(r"\sUS$", nm):                      # US feeds only (names end in " US")
            continue
        q = urllib.parse.parse_qs(urllib.parse.urlparse(c.get("url") or "").query)
        base = re.sub(r"\b(UHD|FHD|HD|SD|4K)\b", "", nm[:-3], flags=re.I)
        out.setdefault(compact(base), []).append({"t": "cdnlive", "id": (q.get("name") or [nm])[0], "code": (q.get("code") or [""])[0]})
    if not out:
        raise RuntimeError("cdnlivetv list has no US channels")
    return out

def logo_of(meta):
    u = meta.get("poster") or ""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get("url")
    return q[0] if q else None

def main():
    prev = {}
    pp = os.path.join(HERE, "channels.json")
    if os.path.exists(pp):
        prev = {c["num"]: c for c in json.load(open(pp)).get("channels", [])}
    problems = []

    try:
        nets = ns_networks()
        by_ns = {}
        for m in nets:
            if "vavoo" not in m["id"]:
                by_ns.setdefault(norm(m["name"]), []).append(m)
    except Exception as e:
        by_ns = None; problems.append(f"nuviosports: {e}")
    try:
        ich, ist, ilg = iptv_data()
        us = [c for c in ich if c.get("country") == "US" and not c.get("closed")]
        iptv_idx = {}
        for c in us:
            for n in [c["name"]] + (c.get("alt_names") or []):
                iptv_idx.setdefault(norm(n), []).append(c["id"])
        streams_by = {}
        for s in ist:
            if s.get("channel"):
                streams_by.setdefault(s["channel"], []).append(s)
        logos = {}
        for l in ilg:
            if l.get("in_use", True) and l.get("channel") and l.get("format") in ("PNG", "SVG", "WebP", None):
                logos.setdefault(l["channel"], l["url"])
    except Exception as e:
        iptv_idx = None; problems.append(f"iptv-org: {e}")
    try:
        pl = pluto_channels()
    except Exception as e:
        pl = None; problems.append(f"pluto: {e}")
    extra = {}
    for nm, fn in (("utn", utn_data), ("tvnow", tvnow_data), ("cdnlive", cdnlive_data)):
        try:
            extra[nm] = fn()
        except Exception as e:
            extra[nm] = None; problems.append(f"{nm}: {e}")

    epg = {}
    if len(sys.argv) > 1 and sys.argv[1]:
        for ev, el in ET.iterparse(gzip.open(sys.argv[1]), events=("end",)):
            if el.tag == "channel":
                epg.setdefault(el.findtext("display-name") or "", el.get("id"))
                el.clear()
            elif el.tag == "programme":
                el.clear()

    rank = {"dlv": 0, "scorezone": 1, "cdn": 2, "moviebox": 3}
    out = []
    for num, name, cat, aliases, epg_names in LINEUP:
        old = prev.get(num, {})
        old_src = {}
        for s in old.get("sources", []):
            old_src.setdefault(s["t"], []).append(s)
        sources, logo, iptv_ids = [], None, []
        # ns
        if by_ns is not None:
            metas = []
            for a in [name] + aliases:
                metas += [m for m in by_ns.get(norm(a), []) if m not in metas]
            metas.sort(key=lambda m: rank.get(m["id"].split("_")[2], 9))
            sources += [{"t": "ns", "id": m["id"]} for m in metas[:4]]
            logo = next((logo_of(m) for m in metas if logo_of(m)), None)
        else:
            sources += old_src.get("ns", [])
        # pluto
        if pl is not None:
            pc = pl.get(PLUTO.get(name, ""))
            if pc:
                sources.append({"t": "pluto", "id": pc["id"], "name": pc["name"]})
            elif name in PLUTO_IDS:                     # regional Pluto channel this run's (non-local) list can't see
                sources.append({"t": "pluto", "id": PLUTO_IDS[name], "name": PLUTO.get(name, name)})
        else:
            sources += old_src.get("pluto", [])
        # iptv-org
        if iptv_idx is not None:
            for a in [name] + aliases:
                for cid in iptv_idx.get(norm(a), []):
                    if cid not in iptv_ids:
                        iptv_ids.append(cid)
            for cid in IPTV_EXTRA.get(name, []):
                if cid not in iptv_ids:
                    iptv_ids.append(cid)
            cands, hosts = [], set()
            for cid in iptv_ids:
                for s in streams_by.get(cid, []):
                    # "Geo-blocked" in iptv-org = works only in its country (the US, like this TV) -> keep
                    cands.append(s)
            qv = lambda s: int(re.sub(r"\D", "", s.get("quality") or "0") or 0)
            cands.sort(key=qv, reverse=True)
            for s in cands:
                host = urllib.parse.urlparse(s["url"]).netloc
                if host in hosts:
                    continue
                hosts.add(host)
                sources.append({"t": "iptv", "url": s["url"], "q": s.get("quality"), "ref": s.get("referrer"),
                                "ua": s.get("user_agent"), "ch": s["channel"]})
                if sum(1 for x in sources if x["t"] == "iptv") >= MAX_IPTV:
                    break
            logo = next((logos[c] for c in iptv_ids if c in logos), None) or logo
        else:
            sources += old_src.get("iptv", [])
        # the stations' own free streams
        for u, lab in OFFICIAL.get(name, []):
            sources.append({"t": "iptv", "url": u, "via": "official", "q": lab})
        # DaddyLive: the US feed of the channel (static list; the TV opens the site's player itself)
        for cid, emb in DLHD.get(name, []):
            sources.append({"t": "dlhd", "id": cid, "emb": emb})
        # extra free sources: usa-tv-next + TVNow (direct links) and cdnlivetv (resolved on the TV)
        keys = [compact(a) for a in [name] + aliases]
        have = {x.get("url") for x in sources}
        hosts = {urllib.parse.urlparse(x["url"]).netloc for x in sources if x.get("url")}
        via_old = lambda v: [x for x in old_src.get("iptv", []) if x.get("via") == v]
        if extra["tvnow"] is not None:
            tc = next((extra["tvnow"][k] for k in keys if k in extra["tvnow"]), None)
            if tc and tc["playback"] not in have:
                sources.append({"t": "iptv", "url": tc["playback"], "ref": TVNOW + "/", "via": "TVNow", "ch": tc["slug"]})
        else:
            sources += via_old("TVNow")
        if extra["cdnlive"] is not None:
            seen = set()
            for k in keys:
                for x in extra["cdnlive"].get(k, []):
                    if x["id"] not in seen and len(seen) < 2:
                        seen.add(x["id"]); sources.append(x)
        else:
            sources += old_src.get("cdnlive", [])
        if extra["utn"] is not None:
            n_utn = 0
            for k in keys:
                for x in extra["utn"].get(k, []):
                    host = urllib.parse.urlparse(x["url"]).netloc
                    if n_utn >= MAX_UTN or x["url"] in have or host in hosts:
                        continue
                    hosts.add(host); have.add(x["url"]); n_utn += 1
                    sources.append({"t": "iptv", "url": x["url"], "q": x.get("name"), "via": "usa-tv-next"})
        else:
            sources += via_old("usa-tv-next")
        if not sources and old.get("sources"):
            sources = old["sources"]                    # vanished from its providers this run: keep, health decides
            problems.append(f"{name}: no source this run, kept previous")
        if not sources:
            continue
        eid = next((epg[e] for e in epg_names if e in epg), None) or old.get("epg")
        ns_ids = [s["id"] for s in sources if s["t"] == "ns"]
        out.append({"num": num, "name": name, "cat": cat, "id": ns_ids[0] if ns_ids else f"iguani-{num}",
                    "ids": ns_ids, "sources": sources, "logo": LOGOS.get(name) or logo or old.get("logo"), "epg": eid,
                    "pluto": next((s["name"] for s in sources if s["t"] == "pluto"), None)})

    # self-healing: never publish a much smaller lineup than last time
    if prev and len(out) < 0.8 * len(prev):
        log(f"!! lineup shrank {len(prev)} -> {len(out)}; keeping the previous one"); problems.append("lineup shrank")
        return problems
    json.dump({"channels": out}, open(pp, "w"), indent=0)
    srcs = sum(len(c["sources"]) for c in out)
    kind = lambda s: s.get("via") or {"iptv": "iptv-org"}.get(s["t"], s["t"])
    cnt = {}
    for c in out:
        for s in c["sources"]:
            cnt[kind(s)] = cnt.get(kind(s), 0) + 1
    log(f"{len(out)} channels, {srcs} sources {cnt}, {sum(1 for c in out if c['epg'])} with epg.pw schedule")
    for p in problems:
        log("!!", p)
    return problems

if __name__ == "__main__":
    main()
