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
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p/w1280"

# What counts as "this service's show":
#   networks  -> the service's own originals (TMDB network ids), e.g. Netflix originals
#   providers -> anything streaming on it (used for Crunchyroll, which has no originals),
#                limited to shows with an episode in the last 90 days (what's airing now)
SERVICES = {
    "netflix": {"networks": "213"},
    "hulu": {"networks": "453"},
    "disney": {"networks": "2739"},
    "max": {"networks": "3186|49"},       # HBO Max + HBO
    "prime": {"networks": "1024"},
    "apple": {"networks": "2552"},
    "paramount": {"networks": "4330"},
    "peacock": {"networks": "3353"},
    "crunchyroll": {"providers": "283"},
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


def pick(rule, used):
    """Most popular show for the service with a background picture, not used by another tile."""
    params = dict(sort_by="popularity.desc", include_adult="false", language="en-US",
                  without_genres="10762|10763|10764|10766|10767",  # no kids, news, reality, soaps or talk shows
                  with_type="2|4",                     # miniseries or scripted series only
                  **{"vote_count.gte": 20})
    today = datetime.date.today()
    if "networks" in rule:
        # originals with a new episode in the last year (skips old classics like The Wire)
        since = (today - datetime.timedelta(days=365)).isoformat()
        params.update(with_networks=rule["networks"], with_original_language="en",
                      **{"air_date.gte": since})  # TMDB popularity is worldwide; keep US-style picks
    else:
        since = (today - datetime.timedelta(days=90)).isoformat()
        params.update(watch_region="US", with_watch_providers=rule["providers"],
                      with_watch_monetization_types="flatrate", **{"air_date.gte": since})
    for show in get("/discover/tv", **params).get("results", []):
        if show.get("backdrop_path") and show["id"] not in used:
            return show
    return None


def main():
    if not (KEY or TOKEN):
        sys.exit("Missing TMDB_API_KEY or TMDB_TOKEN")
    os.makedirs("images", exist_ok=True)
    picked, used = {}, set()
    for slug, rule in SERVICES.items():
        try:
            show = pick(rule, used)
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
            used.add(show["id"])
            print(f"{slug}: {show['name']}")
        except Exception as e:  # one service failing must not stop the others
            print(f"{slug}: failed ({e}), keeping old picture")
    with open("images/hero_shows.json", "w") as fh:
        json.dump(picked, fh, indent=2)


if __name__ == "__main__":
    main()
