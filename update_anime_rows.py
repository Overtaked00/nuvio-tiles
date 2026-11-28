"""Writes anime_rows.json: MyAnimeList-style anime rows from AniList's public API.

Rows: Currently Trending, Current Season (e.g. Fall 2026), Upcoming Season (e.g. Winter 2027).
The nuvio-anime addon (../nuvio-anime) serves these rows to Nuvio. AniList refuses requests
from Cloudflare, so this runs on GitHub (every 6 hours, .github/workflows/update-anime.yml)
and the addon reads the saved file.

Usage: python3 update_anime_rows.py
"""
import datetime
import json
import re
import urllib.request

ANILIST = "https://graphql.anilist.co"
SEASONS = ["WINTER", "SPRING", "SUMMER", "FALL"]
PER_ROW = 50

QUERY = """query ($sort: [MediaSort], $season: MediaSeason, $seasonYear: Int, $status: MediaStatus, $format: MediaFormat, $statusNot: MediaStatus) {
  Page(page: 1, perPage: %d) {
    media(type: ANIME, isAdult: false, sort: $sort, season: $season, seasonYear: $seasonYear, status: $status, format: $format, status_not: $statusNot) {
      id title { english romaji } coverImage { extraLarge large } bannerImage description(asHtml: false)
      season seasonYear format episodes genres averageScore
    }
  }
}""" % PER_ROW


def anilist(variables):
    req = urllib.request.Request(
        ANILIST,
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "AnimeSeasons/1.0 (Nuvio collection)"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["data"]["Page"]["media"]


def item(m):
    desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.get("description") or "")).strip()
    bits = [m["format"].replace("_", " ") if m.get("format") else None,
            f"{m['episodes']} eps" if m.get("episodes") else None,
            f"★ {m['averageScore'] / 10:.1f}" if m.get("averageScore") else None]
    season = f"{m['season'].title()} {m['seasonYear']}" if m.get("season") else str(m.get("seasonYear") or "")
    return {
        "id": f"anilist:{m['id']}", "type": "anime",
        "name": m["title"]["english"] or m["title"]["romaji"],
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
         "metas": anilist({"sort": ["TRENDING_DESC", "POPULARITY_DESC"]})},
        {"id": "anime-season", "name": f"Current Season · {cur[0].title()} {cur[1]}",
         "metas": anilist({"sort": ["POPULARITY_DESC"], "season": cur[0], "seasonYear": cur[1]})},
        {"id": "anime-upcoming", "name": f"Upcoming Season · {nxt[0].title()} {nxt[1]}",
         "metas": anilist({"sort": ["POPULARITY_DESC"], "season": nxt[0], "seasonYear": nxt[1]})},
        # trending anime movies, released only (iGuani shows the first 10 as "Top 10 Trending Anime Movies")
        {"id": "anime-movies", "name": "Trending Anime Movies",
         "metas": anilist({"sort": ["TRENDING_DESC", "POPULARITY_DESC"], "format": "MOVIE", "statusNot": "NOT_YET_RELEASED"})},
    ]
    for r in rows:
        r["metas"] = [item(m) for m in r["metas"]]
    json.dump({"updated": today.isoformat(), "rows": rows}, open("anime_rows.json", "w"), ensure_ascii=False, indent=1)
    print("wrote anime_rows.json:", [(r["name"], len(r["metas"]), r["metas"][0]["name"]) for r in rows])


if __name__ == "__main__":
    main()
