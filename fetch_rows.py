"""Pulls example category rows for each service page in the mockup (designs.html).

TMDB rows use the same filters the real Nuvio rows would use (TMDB discover:
provider / network / genre / date). Crunchyroll rows come from the free
Anime Kitsu Stremio addon (MyAnimeList-style lists). Output: service_rows.json
Run:  python3 fetch_rows.py
"""
import json
import re
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
SERVICES = {  # slug: (TMDB US provider ids, TMDB network ids for originals)
    "netflix": ("8", "213"), "hulu": ("15", "453"), "disney": ("337", "2739"),
    "max": ("1899", "3186|49"), "prime": ("9", "1024"), "apple": ("350", "2552"),
    "paramount": ("2303|2616", "4330"),
}
KITSU = "https://anime-kitsu.strem.fun/catalog/anime/"
KITSU_ROWS = [("Trending Now", "kitsu-anime-trending", None), ("Top Airing This Season", "kitsu-anime-airing", None),
              ("Most Popular", "kitsu-anime-popular", None), ("Highest Rated", "kitsu-anime-rating", None),
              ("Action", "kitsu-anime-popular", "Action"), ("Romance", "kitsu-anime-popular", "Romance"),
              ("Comedy", "kitsu-anime-popular", "Comedy"), ("Fantasy", "kitsu-anime-popular", "Fantasy"),
              ("Sports", "kitsu-anime-popular", "Sports"), ("Horror", "kitsu-anime-popular", "Horror")]


def tmdb(kind, **params):
    body = urllib.parse.urlencode({"sort_by": "popularity.desc", "page": "1", "show_me": "everything",
                                   "vote_count.gte": "30", **params}).encode()
    req = urllib.request.Request(f"https://www.themoviedb.org/discover/{kind}/items", data=body, headers={
        "User-Agent": UA, "X-Requested-With": "XMLHttpRequest",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    seen, out = set(), []
    for path, alt in re.findall(r'<img src="[^"]*w220_and_h330_face/(\w+)\.jpg" alt="([^"]+)"', html):
        if path not in seen:
            seen.add(path)
            out.append([alt.replace("&amp;", "&").replace("&#39;", "'"), f"https://image.tmdb.org/t/p/w342/{path}.jpg"])
    time.sleep(0.4)  # be polite
    return out[:14]


def main():
    rows = {}
    for slug, (prov, net) in SERVICES.items():
        p = {"watch_region": "US", "with_watch_providers": prov, "with_watch_monetization_types": "flatrate"}
        rows[slug] = [
            ["Originals", tmdb("tv", with_networks=net, **{"air_date.gte": "2025-01-01"}, with_original_language="en")],
            ["New Movies", tmdb("movie", **p, **{"primary_release_date.gte": "2025-06-01"})],
            ["Popular Series", tmdb("tv", **p)],
            ["Action", tmdb("movie", **p, with_genres="28")],
            ["Comedy", tmdb("movie", **p, with_genres="35")],
            ["Sci-Fi", tmdb("movie", **p, with_genres="878")],
            ["Horror", tmdb("movie", **p, with_genres="27")],
            ["Documentaries", tmdb("movie", **p, with_genres="99")],
        ]
        print(slug, [f"{t}:{len(i)}" for t, i in rows[slug]])
    cr = []
    for title, cid, genre in KITSU_ROWS:
        url = KITSU + cid + (f"/genre={urllib.parse.quote(genre)}" if genre else "") + ".json"
        d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30))
        cr.append([title, [[m["name"], m["poster"]] for m in d.get("metas", []) if m.get("poster")][:14]])
    cr.append(["Anime Movies", tmdb("movie", watch_region="US", with_watch_providers="283",
                                    with_watch_monetization_types="flatrate")])
    rows["crunchyroll"] = cr
    print("crunchyroll", [f"{t}:{len(i)}" for t, i in cr])
    with open("service_rows.json", "w") as fh:
        json.dump(rows, fh)


if __name__ == "__main__":
    main()
