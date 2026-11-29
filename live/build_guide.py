"""Live TV guide for iGuani: our channels (live/channels.json) with what's on from now to +14 h, from the free
epg.pw US schedule. Writes guide.json (small, ~100-200 KB gzipped). Run by .github/workflows/update-live-guide.yml.
Usage: python3 live/build_guide.py [epg.xml.gz] [out.json]"""
import datetime, gzip, json, os, sys, urllib.request
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
EPG_URL = "https://epg.pw/xmltv/epg_US.xml.gz"
HOURS = 14

def ts(s):  # "20261129150000 +0000"
    d = datetime.datetime.strptime(s[:14], "%Y%m%d%H%M%S")
    off = s[15:].strip() if len(s) > 15 else "+0000"
    sign = 1 if off.startswith("+") else -1
    d -= sign * datetime.timedelta(hours=int(off[1:3] or 0), minutes=int(off[3:5] or 0))
    return d.replace(tzinfo=datetime.timezone.utc)

def main():
    src = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else None
    out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "guide.json")
    chans = json.load(open(os.path.join(HERE, "channels.json")))["channels"]
    want = {c["epg"]: c for c in chans if c.get("epg")}
    progs = {c["num"]: [] for c in chans}
    now = datetime.datetime.now(datetime.timezone.utc)
    lo, hi = now - datetime.timedelta(hours=1), now + datetime.timedelta(hours=HOURS)
    fh = gzip.open(src) if src else gzip.GzipFile(fileobj=urllib.request.urlopen(
        urllib.request.Request(EPG_URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=300))
    for ev, el in ET.iterparse(fh, events=("end",)):
        if el.tag == "programme":
            c = want.get(el.get("channel"))
            if c:
                st, en = ts(el.get("start")), ts(el.get("stop"))
                if en > lo and st < hi:
                    icon = el.find("icon")
                    sub = el.findtext("sub-title")
                    desc = (el.findtext("desc") or "").strip()
                    progs[c["num"]].append({
                        "start": st.isoformat().replace("+00:00", "Z"), "end": en.isoformat().replace("+00:00", "Z"),
                        "title": (el.findtext("title") or c["name"]).strip(),
                        "sub": sub.strip() if sub else None,
                        "desc": desc[:220] or None,
                        "img": icon.get("src") if icon is not None else None,
                        "isNew": el.find("new") is not None or (el.find("previously-shown") is None and el.find("premiere") is not None),
                    })
            el.clear()
        elif el.tag == "channel":
            el.clear()
    for k in progs:
        progs[k].sort(key=lambda p: p["start"])
        # drop exact duplicates some feeds repeat
        seen, uniq = set(), []
        for p in progs[k]:
            if p["start"] not in seen:
                seen.add(p["start"]); uniq.append(p)
        progs[k] = uniq
    guide = {"updated": now.isoformat().replace("+00:00", "Z"),
             "channels": [{**{k: c[k] for k in ("num", "name", "cat", "logo", "ids")}, "programs": progs[c["num"]]} for c in chans]}
    json.dump(guide, open(out_path, "w"), separators=(",", ":"))
    have = sum(1 for c in chans if progs[c["num"]])
    print(f"{len(chans)} channels, {have} with programmes, {os.path.getsize(out_path)//1024} KB")

if __name__ == "__main__":
    main()
