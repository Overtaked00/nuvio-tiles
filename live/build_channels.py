"""Builds live/channels.json: the iGuani Live TV lineup matched to every source that carries each channel
(backups) and to an epg.pw schedule id. Run when the lineup changes:  python3 live/build_channels.py [epg.xml.gz]"""
import gzip, io, json, re, sys, urllib.parse, urllib.request
from xml.etree import ElementTree as ET
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lineup import LINEUP

NS = "https://nuviosports.xyz"
UA = {"User-Agent": "Mozilla/5.0"}
FOREIGN = re.compile(r"\b(mx|au|arg|ca|uk|es|it|de|fr|br|pt|dk|se|fi|no|nl|tr|ru|pl|ro|gr|cy|hr|rs|ba|al|ksa|mena)\b")

def norm(n):
    n = n.replace("📺", "").strip().lower()
    n = re.sub(r"\(.*?\)", "", n)
    return re.sub(r"[^a-z0-9+&!]+", " ", n).strip()

def networks():
    out = []
    for i in range(30):
        m = json.load(urllib.request.urlopen(urllib.request.Request(
            f"{NS}/catalog/tv/nuvio_sports_networks/skip={i*100}.json", headers=UA), timeout=60)).get("metas", [])
        if not m:
            break
        out += m
    return out

def logo_of(meta):
    u = meta.get("poster") or ""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get("url")
    return q[0] if q else (u or None)

def main():
    nets = networks()
    by = {}
    for m in nets:
        if "vavoo" in m["id"]:
            continue                                   # vavoo = mostly foreign feeds
        by.setdefault(norm(m["name"]), []).append(m)
    epg = {}
    if len(sys.argv) > 1:
        for ev, el in ET.iterparse(gzip.open(sys.argv[1]), events=("end",)):
            if el.tag == "channel":
                epg.setdefault(el.findtext("display-name") or "", el.get("id"))
                el.clear()
            elif el.tag == "programme":
                el.clear()
    out, missing = [], []
    for num, name, cat, aliases, epg_names in LINEUP:
        metas = []
        for a in aliases:
            metas += [m for m in by.get(norm(a), []) if m not in metas]
        # prefer the sources that tend to work best: DaddyLive, then scorezone, cdn, moviebox
        rank = {"dlv": 0, "scorezone": 1, "cdn": 2, "moviebox": 3}
        metas.sort(key=lambda m: rank.get(m["id"].split("_")[2], 9))
        if not metas:
            missing.append(name)
            continue
        eid = next((epg[e] for e in epg_names if e in epg), None)
        out.append({"num": num, "name": name, "cat": cat, "ids": [m["id"] for m in metas],
                    "logo": next((logo_of(m) for m in metas if logo_of(m)), None), "epg": eid})
    json.dump({"channels": out}, open(__file__.rsplit("/", 1)[0] + "/channels.json", "w"), indent=0)
    print(len(out), "channels;", sum(1 for c in out if c["epg"]), "with a schedule; missing sources:", missing)
    print("no schedule:", [c["name"] for c in out if not c["epg"]])

if __name__ == "__main__":
    main()
