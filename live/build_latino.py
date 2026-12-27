"""Latin American channels for iGuani in Spanish (Ecuador, México, Colombia, Chile, novelas, films) -> live/latino.json.
Kept apart from channels.json / guide.json: the app in English never gets them. Links come from the iptv-org public list
(community-maintained) and are tested here: a link must send a whole piece of video in well under the time it plays.
  python3 live/build_latino.py [--home]     --home = run from a home connection: those results count for more, because
                                            many of these links refuse data-centre addresses.
"""
import concurrent.futures as cf, datetime, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "latino.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36"
OUR_LOGOS = "https://cdn.jsdelivr.net/gh/Overtaked00/nuvio-tiles@main/live/logos/"
KEEP, HIST = 6, 12
E, M, C, L, N, P = "Ecuador", "México", "Colombia", "Chile", "Novelas", "Cine y series"
# Seen on 2026-12-26 with another channel's picture, so left out: Gamavisión (showed TV UNAM), Win+ Fútbol (Red+).
# (number, name, button, [iptv-org channel ids]). Numbers are FIXED, like in lineup.py; 811-899 is free there.
LATINO = [
 (811,"Ecuavisa",E,["Ecuavisa.ec"]), (812,"Teleamazonas",E,["Teleamazonas.ec"]), (813,"TC Televisión",E,["TCTelevision.ec"]),
 (815,"RTS",E,["RTS.ec"]), (816,"Ecuador TV",E,["EcuadorTV.ec"]),
 (817,"RTU Noticias",E,["RTU.ec"]), (818,"Oromar TV",E,["OromarTV.ec"]), (819,"El Canal del Fútbol",E,["ElCanaldelFutbol.ec"]),
 (820,"TVC",E,["TVC.ec"]), (822,"Unsión TV",E,["UnsionTV.ec"]), (823,"UCSG TV",E,["UCSGTV.ec"]),
 (831,"Las Estrellas",M,["LasEstrellas.mx"]), (832,"Azteca Uno",M,["AztecaUno.mx"]), (833,"Azteca 7",M,["Azteca7.mx"]),
 (834,"Canal 5",M,["Canal5.mx"]), (835,"Imagen TV",M,["ImagenTV.mx"]), (836,"Milenio",M,["MilenioTelevision.mx"]),
 (837,"ADN Noticias",M,["ADN40.mx"]), (838,"Canal Once",M,["CanalOnce.mx"]), (839,"Azteca Internacional",M,["AztecaInternacional.mx"]),
 (840,"Telefórmula",M,["TeleFormula.mx"]), (841,"Bandamax",M,["Bandamax.mx"]), (842,"El Chavo TV",M,["ElChavoTV.mx"]),
 (851,"Caracol TV",C,["CaracolTV.co"]), (852,"Canal RCN",C,["CanalRCN.co"]), (853,"Noticias RCN",C,["NoticiasRCN.co"]),
 (854,"NTN24",C,["NTN24.co"]), (855,"Canal 1",C,["Canal1.co"]), (856,"Citytv",C,["CitytvBogota.co"]), (857,"Señal Colombia",C,["SenalColombia.co"]),
 (858,"Cablenoticias",C,["Cablenoticias.co"]), (859,"Win Sports",C,["WinSports.co"]),
 (861,"Red+",C,["RedPlus.co"]), (862,"Caracol Internacional",C,["CaracolInternacional.co"]),
 (866,"TVN",L,["TVN.cl"]), (867,"Mega",L,["Mega.cl"]), (868,"Chilevisión",L,["ChileVision.cl"]), (869,"Canal 13",L,["Canal13.cl"]),
 (870,"24 Horas",L,["24Horas.cl"]), (871,"BioBio TV",L,["BioBioTV.cl"]), (872,"La Red",L,["LaRed.cl"]), (873,"TV Chile",L,["TVChile.cl"]),
 (880,"tlnovelas",N,["UnivisionTlnovelas.us","TlnovelasLatinAmerica.mx"]), (881,"RCN Novelas",N,["RCNNovelas.co"]),
 (882,"Pluto TV Novelas",N,["PlutoTVNovelas.us"]), (883,"Novelas de México",N,["PlutoTVNovelasdeMexico.us"]),
 (884,"Telemundo Novelas Clásicas",N,["TelemundoTelenovelasClasicas.us"]), (885,"Sony Canal Novelas",N,["SonyCanalNovelas.us"]),
 (886,"TNT Novelas",N,["TNTNovelas.us"]), (887,"Telemundo Internacional",N,["TelemundoInternacional.us"]),
 (890,"Cinecanal",P,["Cinecanal.us"]), (891,"Star Channel",P,["StarChannelLatinAmerica.us"]), (892,"TNT",P,["TNTLatinAmerica.us"]),
 (893,"Space",P,["Space.ar"]), (894,"Golden Plus",P,["GoldenPlus.mx"]), (895,"Studio Universal",P,["StudioUniversalLatinAmerica.us"]),
 (896,"Estrella TV",P,["EstrellaTV.us"]), (897,"FX",P,["FXLatinAmerica.us","FX.mx"]),
]

def our_logo(num):
    """Our own copy, with its dark parts made white for the app's dark background. Wikipedia answers "429 Too Many
    Requests" to the TV, so a channel without a copy here can come up blank: add live/logos/latino-<number>.png."""
    f = f"latino-{num}.png"
    return OUR_LOGOS + f if os.path.exists(os.path.join(HERE, "logos", f)) else None

def get(url, h, n, timeout=8):
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, **h}), timeout=timeout)
    return r.geturl(), r.read(n)

def headers(s):
    return {k: v for k, v in (("Referer", s.get("ref")), ("User-Agent", s.get("ua"))) if v}

def test(s):
    """(works, how long a piece takes to arrive / how long it plays, picture height the list names)."""
    try:
        h = headers(s)
        base, b = get(s["url"], h, 400000); t = b.decode("utf8", "ignore"); res = 0
        if "#EXT-X-STREAM-INF" in t:
            v = re.findall(r"#EXT-X-STREAM-INF:([^\n]*)\n\s*([^#\s][^\n]*)", t)
            v = sorted(((int((re.search(r"RESOLUTION=\d+x(\d+)", a) or [0, 0])[1]), u.strip()) for a, u in v), reverse=True)
            res = v[0][0]
            base, b = get(urllib.parse.urljoin(base, v[0][1]), h, 400000); t = b.decode("utf8", "ignore")
        segs = re.findall(r"#EXTINF:([\d.]+)[^\n]*\n(?:#[^\n]*\n)*([^#\s][^\n]*)", t)
        if not segs or "#EXT-X-ENDLIST" in t: return False, 0, 0
        dur, u = segs[-2 if len(segs) > 1 else -1]
        t0 = time.time(); _, d = get(urllib.parse.urljoin(base, u.strip()), h, 30_000_000, 10); took = time.time() - t0
        ratio = took / max(1.0, float(dur))
        return len(d) > 40000 and ratio < 0.8, round(ratio, 2), res
    except Exception:
        return False, 0, 0

def main():
    home = "--home" in sys.argv
    api = lambda f: json.load(urllib.request.urlopen(urllib.request.Request(f"https://iptv-org.github.io/api/{f}.json", headers={"User-Agent": UA}), timeout=90))
    old = {c["num"]: c for c in json.load(open(OUT))["channels"]} if os.path.exists(OUT) else {}
    streams, logos = {}, {}
    try:
        for s in api("streams"): streams.setdefault(s.get("channel"), []).append(s)
        for l in api("logos"):
            if l.get("in_use", True) and l.get("format") in ("PNG", "SVG", "WebP", "JPEG", None): logos.setdefault(l.get("channel"), l["url"])
    except Exception as e:
        print("iptv-org unavailable, keeping the known links:", e)
    cand = {}
    for num, name, cat, ids in LATINO:
        have = {s["url"]: dict(s) for s in old.get(num, {}).get("sources", [])}
        for s in sorted((s for i in ids for s in streams.get(i, [])), key=lambda s: -int(re.sub(r"\D", "", s.get("quality") or "0") or 0))[:40 if home else 16]:
            x = have.setdefault(s["url"], {"t": "iptv", "url": s["url"]})
            x.update({k: v for k, v in (("q", s.get("quality")), ("ref", s.get("referrer")), ("ua", s.get("user_agent"))) if v})
        cand[num] = list(have.values())
    jobs = [s for v in cand.values() for s in v]
    with cf.ThreadPoolExecutor(24) as ex:
        for s, (ok, ratio, h) in zip(jobs, ex.map(test, jobs)):
            s["hist"] = (s.get("hist", []) + [1 if ok else 0])[-HIST:]
            if home: s["home"] = 1 if ok else 0
            if ok: s["r"] = ratio
            if ok and h: s["h"] = h
    rank = lambda s: (2 * s.get("home", 0) + sum(s["hist"]) / len(s["hist"]) - min(1, s.get("r", 1)) / 2, s.get("h", 0))
    out = []
    for num, name, cat, ids in LATINO:
        good = sorted((s for s in cand[num] if s.get("home") or any(s["hist"])), key=rank, reverse=True)
        pick, hosts = [], set()
        for s in good:                                           # different servers first: one going down takes one link
            h = urllib.parse.urlparse(s["url"]).netloc
            if h not in hosts: hosts.add(h); pick.append(s)
        pick = (pick + [s for s in good if s not in pick])[:KEEP] or old.get(num, {}).get("sources", [])
        if pick:
            out.append({"num": num, "name": name, "cat": cat, "region": cat, "id": f"iguani-{num}", "ids": [], "sources": pick,
                        "logo": our_logo(num) or next((logos[i] for i in ids if i in logos), None) or old.get(num, {}).get("logo"),
                        "links": sum(1 for s in pick if s.get("home") or s["hist"][-1])})
    if old and len(out) < 0.8 * len(old): sys.exit(f"only {len(out)} of {len(old)} channels: keeping the last list")
    json.dump({"updated": datetime.datetime.now(datetime.timezone.utc).isoformat()[:19] + "Z", "channels": out}, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    missing = [n[1] for n in LATINO if n[0] not in {c["num"] for c in out}]
    print(f"{len(out)}/{len(LATINO)} channels,", len(jobs), "links tested; without a link:", missing)
    print(" · ".join(f"{c['name']} {c['links']}" for c in out))

if __name__ == "__main__":
    main()
