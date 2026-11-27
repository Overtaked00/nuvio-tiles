"""Weekly refresh of the big "hero" picture for each streaming-service tile.

For every service it asks TMDB for the most popular show streaming on it in
the US right now, takes that show's text-free background picture, and saves it
as images/hero_<service>.jpg. The Nuvio collection file points at those fixed
file names, so Nuvio picks up the new picture without re-importing anything.

Needs a free TMDB key in the environment, either:
  TMDB_API_KEY   (v3 "API Key")   or
  TMDB_TOKEN     (v4 "API Read Access Token")
Runs on GitHub Actions every week (.github/workflows/update-hero.yml).
"""
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p/w1280"

# slug -> TMDB US watch-provider ids (same as build_collection.py)
SERVICES = {
    "netflix": "8",
    "hulu": "15",
    "disney": "337",
    "max": "1899",
    "prime": "9",
    "apple": "350",
    "paramount": "2303|2616",
    "crunchyroll": "283",
}

KEY = os.environ.get("TMDB_API_KEY", "").strip()
TOKEN = os.environ.get("TMDB_TOKEN", "").strip()


def get(path, **params):
    if KEY:
        params["api_key"] = KEY
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"accept": "application/json"})
    if TOKEN and not KEY:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def textless_backdrop(show_id, fallback):
    """Prefer a background with no title text on it (like the original tiles)."""
    imgs = get(f"/tv/{show_id}/images", include_image_language="null").get("backdrops", [])
    imgs = [i for i in imgs if i.get("width", 0) >= 1280]
    imgs.sort(key=lambda i: (i.get("vote_average", 0), i.get("vote_count", 0)), reverse=True)
    return imgs[0]["file_path"] if imgs else fallback


def pick(providers):
    """Most popular show on the service that has a background picture."""
    data = get("/discover/tv", watch_region="US", with_watch_providers=providers,
               with_watch_monetization_types="flatrate", sort_by="popularity.desc",
               include_adult="false", language="en-US")
    for show in data.get("results", []):
        if show.get("backdrop_path"):
            return show
    return None


def main():
    if not (KEY or TOKEN):
        sys.exit("Missing TMDB_API_KEY or TMDB_TOKEN")
    os.makedirs("images", exist_ok=True)
    picked = {}
    for slug, providers in SERVICES.items():
        try:
            show = pick(providers)
            if not show:
                print(f"{slug}: no show found, keeping old picture")
                continue
            path = textless_backdrop(show["id"], show["backdrop_path"])
            with urllib.request.urlopen(f"{IMG}{path}", timeout=60) as r:
                data = r.read()
            if len(data) < 10_000:  # guard against an error page
                print(f"{slug}: picture too small, keeping old one")
                continue
            with open(f"images/hero_{slug}.jpg", "wb") as fh:
                fh.write(data)
            picked[slug] = show["name"]
            print(f"{slug}: {show['name']}")
        except Exception as e:  # one service failing must not stop the others
            print(f"{slug}: failed ({e}), keeping old picture")
    with open("images/hero_shows.json", "w") as fh:
        json.dump(picked, fh, indent=2)


if __name__ == "__main__":
    main()
