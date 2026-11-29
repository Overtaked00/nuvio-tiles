"""Writes anime_rows.json: MyAnimeList-style anime rows from AniList's public API.

Rows: Currently Trending, Current Season (e.g. Fall 2026), Upcoming Season (e.g. Winter 2027).
The nuvio-anime addon (../nuvio-anime) serves these rows to Nuvio. AniList refuses requests
from Cloudflare, so this runs on GitHub (every 6 hours, .github/workflows/update-anime.yml)
and the addon reads the saved file.

Usage: python3 update_anime_rows.py
"""
import datetime
import os
import urllib.parse
import json
import re
import urllib.error
import urllib.request

ANILIST = "https://graphql.anilist.co"
SEASONS = ["WINTER", "SPRING", "SUMMER", "FALL"]
PER_ROW = 50

QUERY = """query ($sort: [MediaSort], $season: MediaSeason, $seasonYear: Int, $status: MediaStatus, $format: MediaFormat, $statusNot: MediaStatus, $genre: String, $page: Int) {
  Page(page: $page, perPage: %d) {
    media(type: ANIME, isAdult: false, sort: $sort, season: $season, seasonYear: $seasonYear, status: $status, format: $format, status_not: $statusNot, genre: $genre) {
      id title { english romaji } coverImage { extraLarge large } bannerImage description(asHtml: false)
      season seasonYear format episodes genres averageScore
      relations { edges { relationType node { id type } } }
    }
  }
}""" % PER_ROW


def ani_open(req, tries=6):
    """urlopen for AniList that waits and retries when told to slow down (HTTP 429)."""
    import time
    for i in range(tries):
        try:
            return urllib.request.urlopen(req, timeout=60)
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == tries - 1:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 30) + 1)


def anilist(variables, pages=1):
    """AniList results, `pages` pages of 50 (more pages = deeper rows that load as you scroll)."""
    import time
    out = []
    for p in range(1, pages + 1):
        got = _anilist_page({**variables, "page": p})
        out += got
        if len(got) < PER_ROW:
            break
        time.sleep(1.0)   # AniList allows ~90 requests a minute
    return out


def _anilist_page(variables):
    req = urllib.request.Request(
        ANILIST,
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "AnimeSeasons/1.0 (Nuvio collection)"},
    )
    with ani_open(req) as r:
        return json.load(r)["data"]["Page"]["media"]


# AniList lists every season as its own show ("The Apothecary Diaries Season 3", "JoJo: Steel Ball Run").
# Opening one should show the WHOLE show with every season, so each entry points to its full show's IMDb id
# (Fribb's anime-lists mapping), keeping AniList's picture. Entries too new for the mapping follow AniList's
# "prequel" links back until a mapped season is found (Steel Ball Run -> JoJo's Bizarre Adventure).
MAP_URL = "https://raw.githubusercontent.com/Fribb/anime-lists/master/anime-list-full.json"
_IMDB = None


def imdb_map():
    global _IMDB
    if _IMDB is None:
        req = urllib.request.Request(MAP_URL, headers={"User-Agent": "AnimeSeasons/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
        _IMDB = {}
        for e in data:
            imdb = e.get("imdb_id")
            if isinstance(imdb, list):
                imdb = imdb[0] if imdb else None
            if e.get("anilist_id") and imdb:
                _IMDB[e["anilist_id"]] = imdb
    return _IMDB


PREQUEL_Q = """query ($id: Int) { Media(id: $id) { relations { edges { relationType node { id type } } } } }"""


def full_show_id(m):
    """IMDb id of the whole show for an AniList entry, or None."""
    mp = imdb_map()
    if m["id"] in mp:
        return mp[m["id"]]
    edges = ((m.get("relations") or {}).get("edges")) or []
    seen = {m["id"]}
    for _ in range(8):   # walk back through earlier seasons
        prev = next((e["node"]["id"] for e in edges if e["relationType"] == "PREQUEL"
                     and e["node"]["type"] == "ANIME" and e["node"]["id"] not in seen), None)
        if prev is None:
            return None
        if prev in mp:
            return mp[prev]
        seen.add(prev)
        req = urllib.request.Request(ANILIST, data=json.dumps({"query": PREQUEL_Q, "variables": {"id": prev}}).encode(),
                                     headers={"Content-Type": "application/json", "Accept": "application/json",
                                              "User-Agent": "AnimeSeasons/1.0 (Nuvio collection)"})
        with ani_open(req) as r:
            edges = (json.load(r)["data"]["Media"]["relations"] or {}).get("edges") or []
    return None


TMDB_KEY = os.environ.get("TMDB_API_KEY", "")
_tmdb_cache = {}


def tmdb(path, **params):
    if not TMDB_KEY:
        return {}
    url = f"https://api.themoviedb.org/3{path}?" + urllib.parse.urlencode(dict(api_key=TMDB_KEY, language="en-US", **params))
    if url not in _tmdb_cache:
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                _tmdb_cache[url] = json.load(r)
        except Exception:
            _tmdb_cache[url] = {}
    return _tmdb_cache[url]


def season_suffix(romaji):
    m = re.search(r"(\d+)(?:st|nd|rd|th) Season|Season (\d+)|Part (\d+)", romaji or "")
    if not m:
        return ""
    n = next(g for g in m.groups() if g)
    return f" Part {n}" if "Part" in m.group(0) else f" Season {n}"


def english_name(m, show):
    """AniList's English title; when it has none yet (often new/upcoming shows), TMDB's English name."""
    if m["title"].get("english"):
        return m["title"]["english"]
    romaji = m["title"]["romaji"]
    name = None
    if show and show.startswith("tt"):
        f = tmdb(f"/find/{show}", external_source="imdb_id")
        hit = (f.get("tv_results") or f.get("movie_results") or [None])[0]
        if hit:
            name = hit.get("name") or hit.get("title")
            if name and hit.get("name"):
                name += season_suffix(romaji)
    if not name:
        base = re.split(r"\s+(?:\d+(?:st|nd|rd|th) Season|Season \d+|Part \d+)", romaji)[0]
        kind = "/search/movie" if m.get("format") == "MOVIE" else "/search/tv"
        res = tmdb(kind, query=base).get("results") or []
        res = [r for r in res if 16 in (r.get("genre_ids") or [])]   # animation only
        if res:
            name = (res[0].get("name") or res[0].get("title"))
            if name and kind == "/search/tv":
                name += season_suffix(romaji)
    # TMDB sometimes only has the romaji too; still better than nothing
    return name or romaji


def item(m):
    desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.get("description") or "")).strip()
    bits = [m["format"].replace("_", " ") if m.get("format") else None,
            f"{m['episodes']} eps" if m.get("episodes") else None,
            f"★ {m['averageScore'] / 10:.1f}" if m.get("averageScore") else None]
    season = f"{m['season'].title()} {m['seasonYear']}" if m.get("season") else str(m.get("seasonYear") or "")
    try:
        show = full_show_id(m)
    except Exception:
        show = None
    return {
        # the full show (every season) when we can find it; AniList's own entry otherwise
        "id": show or f"anilist:{m['id']}", "type": ("movie" if m.get("format") == "MOVIE" else "series") if show else "anime",
        "name": english_name(m, show),
        "poster": m["coverImage"]["extraLarge"] or m["coverImage"]["large"], "posterShape": "poster",
        **({"background": m["bannerImage"]} if m.get("bannerImage") else {}),
        "description": "\n\n".join(x for x in [" · ".join(b for b in bits if b), desc] if x)[:600],
        "releaseInfo": season, "genres": m.get("genres") or [],
    }


def main():
    today = datetime.date.today()
    cur = (SEASONS[(today.month - 1) // 3], today.year)
    i = SEASONS.index(cur[0])
    nxt = ("WINTER", cur[1] + 1) if i == 3 else (SEASONS[i + 1], cur[1])
    rows = [
        {"id": "anime-trending", "name": "Currently Trending Anime",
         "metas": anilist({"sort": ["TRENDING_DESC", "POPULARITY_DESC"]}, pages=2)},
        {"id": "anime-season", "name": f"Current Season · {cur[0].title()} {cur[1]}",
         "metas": anilist({"sort": ["POPULARITY_DESC"], "season": cur[0], "seasonYear": cur[1]}, pages=3)},
        {"id": "anime-upcoming", "name": f"Upcoming Season · {nxt[0].title()} {nxt[1]}",
         "metas": anilist({"sort": ["POPULARITY_DESC"], "season": nxt[0], "seasonYear": nxt[1]}, pages=2)},
        # trending anime movies, released only (iGuani shows the first 10 as "Top 10 Trending Anime Movies")
        # Crunchyroll's genre pills: the most popular anime in each genre (English titles, full shows)
        *[{"id": f"anime-genre-{g.lower()}", "name": g,
           "metas": anilist({"sort": ["POPULARITY_DESC"], "genre": g, "statusNot": "NOT_YET_RELEASED"}, pages=6)}
          for g in ("Action", "Fantasy", "Romance", "Comedy")],
        {"id": "anime-movies", "name": "Trending Anime Movies",
         "metas": anilist({"sort": ["TRENDING_DESC", "POPULARITY_DESC"], "format": "MOVIE", "statusNot": "NOT_YET_RELEASED"}, pages=2)},
    ]
    for r in rows:
        seen, metas = set(), []
        for m in r["metas"]:
            it = item(m)
            if it["id"] in seen:      # later seasons open the same full show: keep the first (most popular) once
                continue
            seen.add(it["id"])
            metas.append(it)
        r["metas"] = metas
    json.dump({"updated": today.isoformat(), "rows": rows}, open("anime_rows.json", "w"), ensure_ascii=False, indent=1)
    print("wrote anime_rows.json:", [(r["name"], len(r["metas"]), r["metas"][0]["name"]) for r in rows])


if __name__ == "__main__":
    main()
