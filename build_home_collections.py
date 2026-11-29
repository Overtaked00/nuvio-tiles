"""Builds the Genres, Live TV & Sports and Franchises collections from the mockup
(designs.html, layout 1 "Cinematic") and writes home-collections.json with all four
home collections: Streaming Services first, then these three.

Tile pictures are rendered from designs.html into images/ (genre_*, live_*, franchise_*)
and served through jsDelivr, like the Streaming Services tiles.

Usage: python3 build_home_collections.py
"""
import json

CDN = "https://cdn.jsdelivr.net/gh/Overtaked00/nuvio-tiles@main/images/"
TMDB_BD = "https://image.tmdb.org/t/p/original/"
# The CNC TV addon (CNCVerse wrapped in AIOStreams). Its catalog ids come from its manifest.
CNC = "aiostreams-nightly.viren070.com.2bd60288-fbe"
P = "cnce3b0.cnc_"
# Sports Live addon (../nuvio-sports, https://nuvio-sports.nuvio-cw.workers.dev): merged games.
SPORTS = "community.sportslive.merged"
SPORTS_ROWS = ["live", "channels", "nfl", "ncaaf", "nba", "ncaab", "nhl", "mlb", "soccer", "fights",
               "wrestling", "motorsport", "cricket", "more"]


def tmdb(title, media, sort="popularity.desc", **filters):
    return {"provider": "tmdb", "tmdbSourceType": "DISCOVER", "title": title,
            "mediaType": media, "sortBy": sort, "filters": filters}


def tmdb_id(kind, tmdb_id, title, media="MOVIE", sort="original"):
    return {"provider": "tmdb", "tmdbSourceType": kind, "title": title, "tmdbId": tmdb_id,
            "mediaType": media, "sortBy": sort, "filters": {}}


def cnc(catalog, genre=None):
    s = {"provider": "addon", "addonId": CNC, "type": "tv", "catalogId": P + catalog}
    if genre:
        s["genre"] = genre
    return s


def folder(fid, title, image, sources, backdrop=None):
    f = {"id": fid, "title": title, "coverImageUrl": CDN + image, "tileShape": "LANDSCAPE",
         "hideTitle": True, "focusGifEnabled": False, "sources": sources}
    if backdrop:
        f["heroBackdropUrl"] = TMDB_BD + backdrop + ".jpg"
    return f


NO_KIDS_TALK = "10762,10763,10764,10767"  # kids, news, reality, talk (TV genres)

# name, image, TMDB movie genre, TMDB TV genre (or None), backdrop from the mockup
GENRES = [
    ("Action", "genre_action.jpg", "28", "10759", "raph7qjAGTMXaIjVxt6ZDSXRzUr"),
    ("Comedy", "genre_comedy.jpg", "35", "35", "4bG49jVR7NrCNQjahDUsDqvIwle"),
    ("Horror", "genre_horror.jpg", "27", None, "iYqSQaWDttQIQzsxg9xHyg0bttG"),
    ("Sci-Fi", "genre_scifi.jpg", "878", "10765", "eZ239CUp1d6OryZEBPnO2n87gMG"),
    ("Drama", "genre_drama.jpg", "18", "18", "neeNHeXjMF5fXoCJRsOmkNGC7q"),
    ("Fantasy", "genre_fantasy.jpg", "14", "10765", "577eXC8wFQT0eUrJcgznSiFPRmk"),
    ("Family", "genre_family.jpg", "10751", "10751", "p5ozvmdgsmbWe0H8Xk7Rc8SCwAB"),
]


def genre_folder(name, image, mg, tg, bd):
    src = [
        tmdb("Popular Movies", "MOVIE", withGenres=mg, voteCountGte=50),
        tmdb("New Movies", "MOVIE", "primary_release_date.desc", withGenres=mg, voteCountGte=40),
        tmdb("Top Rated Movies", "MOVIE", "vote_average.desc", withGenres=mg, voteCountGte=1000),
    ]
    if tg:
        src.insert(1, tmdb("Popular Series", "TV", withGenres=tg, withoutGenres=NO_KIDS_TALK))
    return folder("genre-" + name.lower().replace("-", ""), name, image, src, bd)


genres = [genre_folder(*g) for g in GENRES]
genres.insert(6, folder("genre-anime", "Anime", "genre_anime.jpg", [
    tmdb("Popular Anime", "TV", withGenres="16", withOriginalLanguage="ja"),
    tmdb("Anime Movies", "MOVIE", withGenres="16", withOriginalLanguage="ja", voteCountGte=50),
    tmdb("Top Rated Anime", "TV", "vote_average.desc", withGenres="16", withOriginalLanguage="ja", voteCountGte=300),
], "nTvM4mhqNlHIvUkI1gVnW6XP7GG"))

def sports(*rows):
    """Rows of the nuvio-sports addon (../nuvio-sports): one tile per game."""
    return [{"provider": "addon", "addonId": SPORTS, "type": "tv", "catalogId": "sports-" + r} for r in rows]


# Logo tiles from the mockup (make_live_tiles.py -> images/live_<key>.jpg), in mockup order.
live = [
    folder("live-now", "Live Now", "live_live.jpg", sports("live", "channels")),
    folder("live-nfl", "NFL", "live_nfl.jpg", sports("nfl", "ncaaf")),
    folder("live-nba", "NBA", "live_nba.jpg", sports("nba", "ncaab")),
    folder("live-fight", "UFC · Boxing · PPV", "live_fight.jpg",
           sports("fights") + [cnc("ClownIPTV_tv", "PPV & Events")]),
    folder("live-wwe", "WWE", "live_wwe.jpg", sports("wrestling") + [cnc("Raw_tv"), cnc("SmackDown_tv")]),
    folder("live-f1", "F1 & Motorsport", "live_f1.jpg", sports("motorsport")),
    folder("live-soccer", "Soccer", "live_soccer.jpg", sports("soccer")),
    folder("live-nhl", "NHL", "live_nhl.jpg", sports("nhl")),
    folder("live-cricket", "Cricket", "live_cricket.jpg", sports("cricket")),
    folder("live-news", "News", "live_news.jpg", [
        cnc("UNITEDSTATES_tv", "News"), cnc("ROKU_LivXowProvider_tv", "News"),
        cnc("UNITEDSTATES_tv", "Business"), cnc("UNITEDSTATES_tv", "Weather"),
    ]),
    # Free channels, plus the US broadcast channels (CBS, NBC, FOX...) from USA LIVE.
    folder("live-free", "Free TV Channels", "live_free.jpg", [
        cnc("PLUTOTV_LivXowProvider_tv", "United States"), cnc("TUBITV_SKTechProvider_tv"),
        cnc("ROKU_LivXowProvider_tv", "Entertainment"), cnc("PLEX_tv", "United States"),
        cnc("USALIVE_SKTechProvider_2_tv", "TV"),
    ]),
    folder("live-kids", "Kids", "live_kids.jpg", [
        cnc("UNITEDSTATES_tv", "Kids"), cnc("UNITEDSTATES_tv", "Animation"),
        cnc("UNITEDSTATES_tv", "Family"),
    ]),
    folder("live-movies", "Movies 24/7", "live_movies.jpg", [
        cnc("UNITEDSTATES_tv", "Movies"), cnc("ROKU_LivXowProvider_tv", "Action"),
        cnc("ROKU_LivXowProvider_tv", "Comedy"), cnc("ROKU_LivXowProvider_tv", "Horror"),
        cnc("ROKU_LivXowProvider_tv", "Western"),
    ]),
    folder("live-india", "India · JioHotstar", "live_india.jpg", [cnc("JioTvPlus_tv")]),
]

franchises = [
    folder("fr-marvel", "Marvel", "franchise_marvel.jpg", [
        tmdb_id("COMPANY", 420, "Marvel Studios", sort="primary_release_date.desc"),
        tmdb_id("COLLECTION", 86311, "The Avengers"),
    ], "q3jHCb4dMfYF6ojikKuHd6LscxC"),
    folder("fr-starwars", "Star Wars", "franchise_starwars.jpg",
           [tmdb_id("COLLECTION", 10, "Star Wars Saga")], "ajztm40qDPqMONaSJhQ2PaNe2Xd"),
    folder("fr-spiderverse", "Spider-Verse", "franchise_spiderverse.jpg",
           [tmdb_id("COLLECTION", 573436, "Spider-Verse")], "kVd3a9YeLGkoeR50jGEXM6EqseS"),
    folder("fr-dune", "Dune", "franchise_dune.jpg",
           [tmdb_id("COLLECTION", 726871, "Dune")], "eZ239CUp1d6OryZEBPnO2n87gMG"),
    folder("fr-alien", "Alien", "franchise_alien.jpg",
           [tmdb_id("COLLECTION", 8091, "Alien")], "iYqSQaWDttQIQzsxg9xHyg0bttG"),
]


def collection(cid, title, folders):
    return {"id": cid, "title": title, "pinToTop": False, "focusGlowEnabled": True,
            "viewMode": "FOLLOW_LAYOUT", "showAllTab": False, "folders": folders}


streaming = json.load(open("streaming-services-collection.json"))[0]
# Service pages: tab bar on top (All, Continue Watching, Originals, New Movies, ...), a grid
# under the selected tab. Rows under the tab bar would need the custom build.
streaming["viewMode"] = "TABBED_GRID"
streaming["showAllTab"] = False
# Crunchyroll: MyAnimeList-style rows from the Anime Seasons addon (../nuvio-anime) right after
# Continue Watching; Kitsu's own "trending" is years out of date, so it goes.
ANIME = "community.anime.seasons"
for f in streaming["folders"]:
    if f["id"] == "svc-crunchyroll":
        src = [x for x in f["sources"] if x.get("catalogId") not in ("kitsu-anime-trending",)
               and x.get("addonId") != ANIME]
        new = [{"provider": "addon", "addonId": ANIME, "type": "anime", "catalogId": c}
               for c in ("anime-trending", "anime-season", "anime-upcoming")]
        cw = [x for x in src if x.get("catalogId", "").startswith("cw-")]
        f["sources"] = cw + new + [x for x in src if x not in cw]
# Live TV (its own guide in the sidebar) carries channels now; this row keeps only sports.
LIVE_CHANNEL_TILES = {"live-now", "live-news", "live-free", "live-kids", "live-movies"}
home = [
    streaming,
    collection("genres", "Genres", genres),
    collection("live-tv-sports", "Sports", [f for f in live if f["id"] not in LIVE_CHANNEL_TILES]),
    collection("franchises", "Franchises", franchises),
]
json.dump(home, open("home-collections.json", "w"), indent=2, ensure_ascii=False)
print("wrote home-collections.json:", [(c["title"], len(c["folders"])) for c in home])
