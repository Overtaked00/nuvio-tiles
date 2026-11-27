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
    ("Crunchyroll", "crunchyroll", "283", "xMNH87maNLt9n2bMDYeI6db5VFm", "qqyXcZlJQKlRmAD1TCKV7mGLQlt"),
]


def source(title, media, providers):
    # TMDB "discover": what's popular on that service in the US; refreshes by itself
    return {
        "provider": "tmdb", "tmdbSourceType": "DISCOVER", "title": title,
        "mediaType": media, "sortBy": "popularity.desc",
        "filters": {"watchRegion": "US", "withWatchProviders": providers},
    }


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
            "sources": [source("Movies", "MOVIE", providers), source("Series", "TV", providers)],
        })
    return [{
        "id": "streaming-services", "title": "Streaming Services", "pinToTop": True,
        "focusGlowEnabled": True, "viewMode": "TABBED_GRID", "showAllTab": True,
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
                assert s["provider"] == "tmdb" and isinstance(s["tmdbSourceType"], str)


if __name__ == "__main__":
    base = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else None
    data = build(base)
    validate(data)
    out = "streaming-services-collection.json"
    with open(out, "w") as fh:
        json.dump(data, fh, indent=2)
    print(f"wrote {out}: {len(data[0]['folders'])} tiles, images from {base or 'TMDB only'}")
