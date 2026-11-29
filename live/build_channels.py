"""live/channels.json: the iGuani Live TV lineup with EVERY source that carries each channel.

Sources (each optional — if one is down or changes shape, the previous run's sources for it are kept):
  ns    nuviosports.xyz "24/7 Live TV" catalog (DaddyLive / ScoreZone / CDN feeds; links are fetched live by the Worker)
  iptv  iptv-org/iptv public API (community-maintained public stream links, re-checked by the health job)
  pluto Pluto TV free channels (the TV opens its own Pluto session)
Usage: python3 live/build_channels.py [epg.pw.xml.gz]
"""
import gzip, io, json, os, re, sys, urllib.parse, urllib.request
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lineup import LINEUP, IPTV_EXTRA, PLUTO

NS = "https://nuviosports.xyz"
IPTV = "https://iptv-org.github.io/api"
UA = {"User-Agent": "Mozilla/5.0"}
MAX_IPTV = 6

def log(*a): print(*a, flush=True)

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
        if not sources and old.get("sources"):
            sources = old["sources"]                    # vanished from its providers this run: keep, health decides
            problems.append(f"{name}: no source this run, kept previous")
        if not sources:
            continue
        eid = next((epg[e] for e in epg_names if e in epg), None) or old.get("epg")
        ns_ids = [s["id"] for s in sources if s["t"] == "ns"]
        out.append({"num": num, "name": name, "cat": cat, "id": ns_ids[0] if ns_ids else f"iguani-{num}",
                    "ids": ns_ids, "sources": sources, "logo": logo or old.get("logo"), "epg": eid,
                    "pluto": next((s["name"] for s in sources if s["t"] == "pluto"), None)})

    # self-healing: never publish a much smaller lineup than last time
    if prev and len(out) < 0.8 * len(prev):
        log(f"!! lineup shrank {len(prev)} -> {len(out)}; keeping the previous one"); problems.append("lineup shrank")
        return problems
    json.dump({"channels": out}, open(pp, "w"), indent=0)
    srcs = sum(len(c["sources"]) for c in out)
    log(f"{len(out)} channels, {srcs} sources ({sum(1 for c in out for s in c['sources'] if s['t']=='iptv')} iptv-org, "
        f"{sum(1 for c in out for s in c['sources'] if s['t']=='pluto')} pluto), {sum(1 for c in out if c['epg'])} with epg.pw schedule")
    for p in problems:
        log("!!", p)
    return problems

if __name__ == "__main__":
    main()
