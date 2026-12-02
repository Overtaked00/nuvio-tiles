# iGuani Live TV — data system

Everything here runs unattended. The app reads one file through the Worker:
`GET https://nuvio-sports.nuvio-cw.workers.dev/live/guide.json` (5-min cache).

## Pieces

| Piece | Where | What it does |
|---|---|---|
| `lineup.py` | this folder | The channel list: fixed number, name, category, source names/aliases, EPG names, extra iptv-org ids, Pluto names, `TOP` (the 60 watched for alerts). **Edit this to add a channel.** |
| `build_channels.py` | hourly job | Matches every lineup channel to every source that carries it → `channels.json`. If a provider is down or changes shape, the previous run's sources for it are kept; a lineup that shrinks >20 % is not saved. |
| `health.py` | hourly job (and by hand at home: `python3 live/health.py --home`) | Tests every source of every channel; keeps the last 12 results per source → `health.json` (per-source history/score/quality/latency, per-channel `status`/`links`/`quality`/`lastOk`, summary). |
| `identity.py` | every 6 h in the job (00/06/12/18 UTC), or by hand: `python3 live/identity.py --top --sheet DIR` | Grabs one frame from every working top-60 link (ffmpeg) and fingerprints it. A link whose picture matches **another** channel's link but none of its own is marked `wrong` (dropped); a picture that appears on 3+ channels or twice from one host (a "connecting…" / off-air / promo card) is marked `slate` (demoted, not counted as working) after a second look 8 s later. The same upstream URL under two channels stays only with the more specific one (NBC vs NBC News NOW). `--sheet` writes a contact sheet (`index.html`) for a human look. |
| `build_guide.py` | hourly job | Schedules (now → +14 h), show pictures (TMDB by title, cached in `title_images.json`; channel logo as fallback), status, and each channel's sources **sorted by reliability** (dead ones dropped). Validates the result; exits 2 (nothing published) if it looks broken. |
| `.github/workflows/update-live-guide.yml` | GitHub Actions, hourly (`:05`) | Runs the three scripts, publishes `guide.json`, `health.json`, `title_images.json`, `channels.json` to the orphan branch **`live-data`** (overwritten each run), and opens/closes a `live-health` issue. |
| Worker `nuvio-sports` (`~/ideas/nuvio-sports`) | Cloudflare | `/live/guide.json` = guide + live games as channels 901+. `/embeds/sports:ch:<id>` = a channel's links in reliability order for the TV plugin. Keeps the last good guide in memory for 6 h if GitHub is unreachable or the file is malformed. |
| Plugin **iGuani Live** (`~/ideas/iguani-sports-plugin`, published at `plugins/iguani-live/`) | on the TV | Opens/checks each link on the TV itself (the home IP is the truth), keeps up to 4 working links per channel, marks one RECOMMENDED. The app auto-plays it and falls back to the next. |

## Sources

1. **nuviosports.xyz** "24/7 Live TV" catalog (DaddyLive / ScoreZone / CDN feeds). Links are fetched live by the Worker; ScoreZone links expire ~15 s after they are made, so the plugin gets fresh ones.
2. **iptv-org/iptv** public API (`channels.json`, `streams.json`, `logos.json`). These are **third-party links maintained by a community; they churn**, which is why every one is re-checked hourly and dropped after 6 failed checks in a row. Its `Referer`/`User-Agent` are sent when given. "Geo-blocked" there means "only in its country" — the US, like this TV — so those are kept.
3. **Pluto TV** (free, legal, ad-supported). The TV opens its own Pluto session, so local channels match its location.
4. **usa-tv-next** (github.com/yowmamasita/usa-tv-next, one tarball download per run): a daily-checked catalog of public US
   stream links gathered from public playlists. Links that carry an IPTV login (Xtream/Stalker style) are never used.
   Up to 5 per channel, one per host. Many are Latin-American re-broadcasts, so each one's **audio language is probed once**
   (ffprobe) and links whose every audio track is tagged non-English are dropped.
5. **TVNow** (tvnow.st `/api/channels`): direct HLS playlists by stable channel slug, sent with its Referer.
6. **cdnlivetv** (cdnlivetv.tv free player, US feeds): the TV opens the player page itself and decodes the playlist address
   (base64 chunks) — the token it gets is made for that TV. Health checks resolve the same way.
7. **Stations' own free streams** (`lineup.OFFICIAL`): plain HLS from the stations' websites, no login (WDIV Local 4+,
   WXYZ 7 News Detroit). Regional Pluto channels that the job's (non-Michigan) Pluto list can't see are kept by id
   (`lineup.PLUTO_IDS`, e.g. FOX LOCAL Detroit); the TV in Detroit opens them in its own session.
8. **DaddyLive** (thedaddy.li, `lineup.DLHD`, each US feed checked by picture + ear): source `dlhd:<channel number>`.
   Its default player needs a Cloudflare Turnstile ticket, so the TV uses the site's "cast" player instead:
   `/cast/stream-<n>.php` -> iframe embed page -> `_econfig` blob (base64, 4 shuffled parts) -> a plain signed HLS
   address valid ~6 h; segments need the embed page's Referer. The embed hosts refuse the Windows-Chrome UA.
   The worker also adds DaddyLive links to games (schedule entries + the US channel ESPN says airs the game).
9. Schedules: **epg.pw** (US XMLTV, 130+ channels) and **Pluto's** guide for Pluto-only channels. Pictures: **TMDB**.

## Status

`status`: `ok` (≥2 working sources) · `degraded` (1) · `off` (0 — the app greys it out "Off air right now").
The hourly check runs on a GitHub runner (a datacenter IP). Some links only work from a home IP, so the runner's view is a
**lower bound**; run `python3 live/health.py --home` on the Mac to see the TV's view.

## Alerts

If fewer than **70 %** of the `TOP` channels have a working source, the job opens a GitHub issue labelled `live-health`
in Overtaked00/nuvio-tiles (comments on it while it stays bad, closes it on recovery).

## Limits respected

Cloudflare free plan: no KV writes for Live TV (state lives in the `live-data` branch), 10 ms CPU per request (the guide is
pre-built; the Worker only merges live games), ≤50 subrequests (at most 2 nuviosports fetches per channel request).
GitHub Actions: public repo, ~10 min per hourly run. Requests are paced (12 parallel checks, 8 s timeout).

## Checked and not used (Nov 2026)

DaddyLive/DLHD direct (all 7 players failed from home: Turnstile, "forbidden", provider-cap, or PNG-wrapped segments the TV
can't play), RoxieStreams (sports events only, no 24/7), thetvapp.to / tvpass.org (not reachable), lmao.love (a few
public-domain channels), globetv.app / tv.garden / pflix / Famelack (front-ends over iptv-org, which we already use),
CXTV (links to YouTube), shared IPTV logins (never).
Dec 2026: i.mjh.nz no longer publishes playlists (EPG only); Samsung TV Plus / Plex / Roku carry FAST spin-offs
("Oxygen True Crime Archives", "Grit Xtra", "Logo Pluto TV"...) but not the cable networks themselves, so they are not
used as backups. C-SPAN's site streams need a TV-provider login; NewsNation's site blocks non-browsers; Cozi's site has
no live stream. TVNow (tvnow.st) links all answered 502 "upstream_unavailable" on 2026-12-01.

## Add a source

1. Fetch it in `build_channels.py` (wrap in `try`, keep the previous ones on failure) and append `{"t": "<type>", ...}` to a channel's `sources`.
2. Teach `health.py: test_source` how to test it and `src_key` (build_guide) its key.
3. Teach the Worker `channelLinks()` how to turn it into a link (and the plugin, if the TV must resolve it like Pluto).
