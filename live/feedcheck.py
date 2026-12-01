"""Wrong-feed check: is each English link really the US channel, or the same brand from another country?

Why: on 2026-11-30 "CNBC" played CNBC Europe/International (English, so the language check kept it) with Squawk Box
while US CNBC had Shark Tank; Nat Geo links ran Europe's schedule. This job listens to every link of a few channels
per run (20 s, faster-whisper "tiny", English transcript) and compares the words with what the US guide says is on
now (title + episode + description). A link is marked "wrong" only on solid evidence:
  - at least 4 usable checks (>= 12 words heard) with no match at all, and
  - in those same runs a sibling link of that channel DID match the guide (so the guide was right and readable).
A link that matches once is cleared. Results live in live/feedcheck.json; build_guide.py drops direct links marked
wrong and publishes ns ones in guide.json "badLinks" (the worker drops those).
Usage: python3 live/feedcheck.py [channels_per_run=10]
"""
import concurrent.futures as cf, datetime, json, os, re, subprocess, sys, tempfile, wave
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from health import UA, foreign
from linklang import link_key, ns_links

STOP = set("""the and for that this with from have will your what when they them their there were been into about
over just like more some than then very also only even much here such each make made does done said says show shows
live news today tonight episode season series part new latest more home time year years week day days people""".split())
_M = None

def words(t):
    return {w for w in re.findall(r"[a-z][a-z']{3,}", (t or "").lower()) if w not in STOP}

def transcript(url, headers):
    global _M
    import numpy as np
    from faster_whisper import WhisperModel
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
    if len(a) < 16000 * 8:
        return None
    if _M is None:
        _M = WhisperModel("tiny", device="cpu", compute_type="int8")
    try:
        seg, _ = _M.transcribe(a, beam_size=1, language="en")
        return " ".join(s.text for s in seg)
    except Exception:
        return None

def on_now(ch, now):
    """Words of the programmes on now (plus 30 min either side, for feeds a little early/late)."""
    out = set()
    for p in ch.get("programs", []):
        st = datetime.datetime.fromisoformat(p["start"].replace("Z", "+00:00"))
        en = datetime.datetime.fromisoformat(p["end"].replace("Z", "+00:00"))
        if st - datetime.timedelta(minutes=30) <= now <= en + datetime.timedelta(minutes=30):
            out |= words(p.get("title")) | words(p.get("sub")) | words(p.get("desc"))
    return out

def links_of(c):
    out = []
    for s in c["sources"]:
        if s["t"] == "iptv":
            h = {}
            if s.get("ref"): h["Referer"] = s["ref"]
            if s.get("ua"): h["User-Agent"] = s["ua"]
            out.append((s["url"], h))
        elif s["t"] == "ns":
            try: out += ns_links(s["id"])
            except Exception: pass
    return out

def main():
    per_run = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    now = datetime.datetime.now(datetime.timezone.utc)
    guide = json.load(open(os.path.join(HERE, "guide.json")))
    by_num = {c["num"]: c for c in guide["channels"]}
    chans = [c for c in json.load(open(os.environ.get("IGUANI_CHANNELS") or os.path.join(HERE, "channels.json")))["channels"]
             if c["num"] in by_num and on_now(by_num[c["num"]], now)]
    path = os.path.join(HERE, "feedcheck.json")
    db = json.load(open(path)) if os.path.exists(path) else {"links": {}, "turn": {}}
    ll = json.load(open(os.path.join(HERE, "linklang.json"))) if os.path.exists(os.path.join(HERE, "linklang.json")) else {}
    # channels not looked at for the longest come first
    chans.sort(key=lambda c: db["turn"].get(str(c["num"]), ""))
    stamp = now.isoformat()[:19] + "Z"
    for c in chans[:per_run]:
        db["turn"][str(c["num"])] = stamp
        want = on_now(by_num[c["num"]], now)
        lst = {}
        for u, h in links_of(c):
            k = link_key(u)
            v = ll.get(k, {})
            if not foreign(v.get("tags"), v.get("spoken")):      # foreign ones are the language check's job
                lst.setdefault(k, (u, h))
        if len(lst) < 2:
            continue                                            # nothing to compare against
        with cf.ThreadPoolExecutor(4) as ex:
            heard = dict(zip(lst, ex.map(lambda k: transcript(*lst[k]), lst)))
        res = {}
        for k, t in heard.items():
            ws = words(t)
            if t is None or len(ws) < 12:
                continue                                        # dead, silent or too little speech: no verdict
            hit = ws & want
            res[k] = len(hit) >= 2
        if not any(res.values()):
            print(f"  {c['name']}: no link matched the guide this run ({len(res)} usable) - no verdicts")
            continue
        for k, ok in res.items():
            e = db["links"].setdefault(k, {"miss": 0, "ch": c["name"]})
            if ok:
                e["miss"] = 0; e.pop("wrong", None)
            else:
                e["miss"] += 1
                if e["miss"] >= 4: e["wrong"] = stamp
            e["at"] = stamp
        print(f"  {c['name']}: " + ", ".join(f"{'match' if ok else 'MISS'}" for ok in res.values()))
    json.dump(db, open(path, "w"), separators=(",", ":"))
    print(f"{sum(1 for e in db['links'].values() if e.get('wrong'))} links marked wrong feed")

if __name__ == "__main__":
    main()
