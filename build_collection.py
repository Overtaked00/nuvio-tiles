"""Builds the Nuvio "Streaming Services" collection file.

Usage: python3 build_collection.py <base-url-where-images/-is-hosted>
Without a base URL it falls back to TMDB images only (works right away,
but the tiles show the show art without the service logo on top).
"""
import json
import sys

TMDB = "https://image.tmdb.org/t/p/"
RAW = "https://raw.githubusercontent.com/Overtaked00/nuvio-tiles/main"

# name, slug, TMDB US watch-provider ids, TMDB backdrop, TMDB network logo
SERVICES = [
    ("Netflix", "netflix", "8", "9P4IIMYY3HifqeruZq0ZZ9g7YUi", "wwemzKWzjKYJFfCeiB57q3r4Bcm"),
    ("Hulu", "hulu", "15", "aJtG4txtmiRHwAAqENQHZvBs6kY", "pqUTCleNUiTLAVlelGxUgWn1ELh"),
    ("Disney+", "disney", "337", "9zcbqSxdsRMZWHYtyCd1nXPr2xq", "1edZOYAfoyZyZ3rklNSiUpXX30Q"),
    ("Max", "max", "1899", "577eXC8wFQT0eUrJcgznSiFPRmk", "nmU0UMDJB3dRRQSTUqawzF2Od1a"),
    ("Prime Video", "prime", "9", "bq28ajZaoMyzEIm6REelqyqtEDZ", "w7HfLNm9CWwRmAMU58udl2L7We7"),
    ("Apple TV", "apple", "350", "ixgFmf1X59PUZam2qbAfskx2gQr", "bngHRFi794mnMq34gfVcm9nDxN1"),
    ("Paramount+", "paramount", "2303|2616", "mh2UczqEXJJVgqohbyZbHTuxwhL", "fi83B1oztoS47xxcemFdPMhIzK"),
    ("Peacock", "peacock", "386|387", "ccOzCmrglAjRGtqv5ClTaBEsWt8", "gIAcGTjKKr0KOHL5s4O36roJ8p7"),
    ("Crunchyroll", "crunchyroll", "283", "xMNH87maNLt9n2bMDYeI6db5VFm", "qqyXcZlJQKlRmAD1TCKV7mGLQlt"),
]


# TMDB network ids = each service's own shows ("Originals")
NETWORKS = {"netflix": "213", "hulu": "453", "disney": "2739", "max": "3186|49",
            "prime": "1024", "apple": "2552", "paramount": "4330", "peacock": "3353"}
NOT_SHOWS = "10762,10763,10764,10766,10767"  # kids, news, reality, soaps, talk — kept out of Originals

# Add-on ids the rows point at (both must be installed in Nuvio)
CW_ADDON = "community.cw.perservice"     # your Continue Watching by Service add-on (Cloudflare)
KITSU_ADDON = "community.anime.kitsu"    # Anime Kitsu: https://anime-kitsu.strem.fun/manifest.json


def source(title, media, providers, sort="popularity.desc", **filters):
    """A TMDB "discover" row on one service; refreshes by itself."""
    f = {"watchRegion": "US", "withWatchProviders": providers} if providers else {}
    f.update(filters)
    return {"provider": "tmdb", "tmdbSourceType": "DISCOVER", "title": title,
            "mediaType": media, "sortBy": sort, "filters": f}


def addon(addon_id, kind, catalog, genre=None):
    s = {"provider": "addon", "addonId": addon_id, "type": kind, "catalogId": catalog}
    if genre:
        s["genre"] = genre
    return s


def rows_for(slug, providers):
    """The category rows shown when a service tile is opened (Follow layout)."""
    cw = addon(CW_ADDON, "series", f"cw-{slug}")
    if slug == "crunchyroll":
        k = "kitsu-anime-popular"
        return [cw,
                addon(KITSU_ADDON, "anime", "kitsu-anime-trending"),
                addon(KITSU_ADDON, "anime", "kitsu-anime-airing"),
                addon(KITSU_ADDON, "anime", k),
                addon(KITSU_ADDON, "anime", "kitsu-anime-rating"),
                *[addon(KITSU_ADDON, "anime", k, g) for g in
                  ("Action", "Romance", "Comedy", "Fantasy", "Slice of Life", "Sports", "Horror")],
                source("Anime Movies", "MOVIE", providers)]
    return [cw,
            source("Originals", "TV", None, withNetworks=NETWORKS[slug], withOriginalLanguage="en",
                   withoutGenres=NOT_SHOWS, releaseDateGte="2018-01-01"),
            source("New Movies", "MOVIE", providers, sort="primary_release_date.desc", voteCountGte=40),
            source("Popular Series", "TV", providers, withoutGenres=NOT_SHOWS),
            source("Popular Movies", "MOVIE", providers),
            source("Action", "MOVIE", providers, withGenres="28"),
            source("Comedy", "MOVIE", providers, withGenres="35"),
            source("Sci-Fi", "MOVIE", providers, withGenres="878"),
            source("Horror", "MOVIE", providers, withGenres="27"),
            source("Documentaries", "MOVIE", providers, withGenres="99")]


def build(base=None):
    folders = []
    for name, slug, providers, backdrop, logo in SERVICES:
        hosted = base is not None
        folders.append({
            "id": f"svc-{slug}",
            "title": name,
            "coverImageUrl": f"{base}/images/tile_{slug}.jpg" if hosted else f"{TMDB}w780/{backdrop}.jpg",
            "tileShape": "LANDSCAPE",
            "hideTitle": hosted,  # logo is baked into the hosted tile
            # slideshow of 4 shows that plays while the tile is selected
            **({"focusGifUrl": f"{base}/images/slideshow_{slug}.webp", "focusGifEnabled": True} if hosted else {}),
            # big picture above the row; replaced weekly by update_hero.py (GitHub Actions).
            # Served from raw.githubusercontent (5-min cache) so the new picture shows up quickly.
            "heroBackdropUrl": f"{RAW}/images/hero_{slug}.jpg" if hosted else f"{TMDB}original/{backdrop}.jpg",
            "titleLogoUrl": f"{base}/images/logo_{slug}.png" if hosted else f"{TMDB}w500/{logo}.png",
            "sources": rows_for(slug, providers),
        })
    return [{
        "id": "streaming-services", "title": "Streaming Services", "pinToTop": True,
        # FOLLOW_LAYOUT: an opened service looks like its own home screen with category rows
        "focusGlowEnabled": True, "viewMode": "FOLLOW_LAYOUT", "showAllTab": False,
        "folders": folders,
    }]


def validate(data):
    # mirrors NuvioTV CollectionsDataStore.validateCollectionsJson
    assert isinstance(data, list) and data
    for c in data:
        assert c["id"] and c["title"] and isinstance(c["folders"], list)
        for f in c["folders"]:
            assert f["id"] and f["title"] and f["tileShape"] in {"POSTER", "LANDSCAPE", "SQUARE"}
            for s in f["sources"]:
                if s["provider"] == "tmdb":
                    assert isinstance(s["tmdbSourceType"], str)
                else:
                    assert s["provider"] == "addon" and all(isinstance(s[k], str) for k in ("addonId", "type", "catalogId"))


if __name__ == "__main__":
    base = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else None
    data = build(base)
    validate(data)
    out = "streaming-services-collection.json"
    with open(out, "w") as fh:
        json.dump(data, fh, indent=2)
    print(f"wrote {out}: {len(data[0]['folders'])} tiles, images from {base or 'TMDB only'}")
