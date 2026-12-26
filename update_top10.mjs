// Writes top10.json: today's Top 10 per streaming service, for the iGuani service pages.
//
// Official Top 10s, read from each service's own public pages (the same rows FlixPatrol reads):
//   Netflix     - official weekly file (netflix.com/tudum/top10)
//   Disney+     - "Top 10 Series/Movies in the US Today" on disneyplus.com (logged out)
//   Prime Video - "Top 10 in the US" on amazon.com/gp/video/storefront (logged out)
//   Apple TV    - "Top 10 TV Shows/Movies" on tv.apple.com (logged out)
// Services that only show their Top 10 after login get JustWatch's daily US chart instead:
//   HBO Max, Paramount+, Hulu, Peacock, Crunchyroll
//
// Every title is matched to TMDB/IMDb so it opens and plays in iGuani.
// Usage: TMDB_API_KEY=... node update_top10.mjs    (runs daily in .github/workflows/update-top10.yml)

import fs from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = (() => {
  try { return require("playwright"); } catch { return require(process.env.HOME + "/tools/rea/node_modules/playwright-core"); }
})();

const TMDB = process.env.TMDB_API_KEY;
const UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- title -> TMDB / IMDb ----------
const cleanTitle = (t) => t.replace(/\s*[-–:]\s*Season\s*\d+.*$/i, "").replace(/\s+S\d+$/i, "").replace(/_S\d+$/i, "")
  .replace(/\s*\(\d{4}\)$/, "").trim();

async function tmdb(path) {
  const r = await fetch(`https://api.themoviedb.org/3${path}${path.includes("?") ? "&" : "?"}api_key=${TMDB}`);
  return r.ok ? r.json() : null;
}
// Pick the right title when several share a name: prefer one streaming on this service in the US,
// then an English-language one, then the most popular.
async function onService(type, id, provider) {
  if (!provider) return false;
  const d = await tmdb(`/${type === "movie" ? "movie" : "tv"}/${id}/watch/providers`);
  const us = d && d.results && d.results.US;
  return !!us && [...(us.flatrate || []), ...(us.ads || []), ...(us.free || [])].some((x) => provider.includes(x.provider_id));
}
async function resolve(title, kind /* "series" | "movie" | null */, provider /* TMDB provider ids */) {
  const q = encodeURIComponent(cleanTitle(title));
  let cands = [];
  if (kind) {
    const d = await tmdb(`/search/${kind === "movie" ? "movie" : "tv"}?query=${q}&region=US`);
    cands = ((d && d.results) || []).slice(0, 6).map((x) => ({ ...x, type: kind }));
  } else {
    const d = await tmdb(`/search/multi?query=${q}`);
    cands = ((d && d.results) || []).filter((x) => x.media_type === "tv" || x.media_type === "movie").slice(0, 6)
      .map((x) => ({ ...x, type: x.media_type === "tv" ? "series" : "movie" }));
  }
  if (!cands.length) return null;
  let hit = null;
  for (const c of cands) if (await onService(c.type, c.id, provider)) { hit = c; break; }
  hit = hit || cands.find((c) => c.original_language === "en") || cands[0];
  const type = hit.type;
  const ext = await tmdb(type === "movie" ? `/movie/${hit.id}` : `/tv/${hit.id}/external_ids`);
  const imdb = ext && ext.imdb_id;
  return {
    id: imdb || `tmdb:${hit.id}`, type, name: hit.title || hit.name || title,
    poster: hit.poster_path ? `https://image.tmdb.org/t/p/w342${hit.poster_path}` : undefined, posterShape: "poster",
  };
}
async function toMetas(titles, kind, provider) {
  const out = [], seen = new Set();
  for (const t of titles) {
    if (out.length >= 10) break;
    const k = cleanTitle(t).toLowerCase();
    if (seen.has(k)) continue;
    seen.add(k);
    const m = await resolve(t, kind, provider);
    if (m && !out.some((x) => x.id === m.id)) out.push({ ...m, rank: out.length + 1 });
  }
  return out;
}

// ---------- sources ----------
async function netflix() {
  const r = await fetch("https://www.netflix.com/tudum/top10/data/all-weeks-countries.tsv", { headers: { "User-Agent": UA } });
  const lines = (await r.text()).split("\n");
  const head = lines[0].split("\t");
  const col = (n) => head.indexOf(n);
  const rows = lines.slice(1).map((l) => l.split("\t")).filter((c) => c[col("country_iso2")] === "US");
  const week = rows.reduce((a, c) => (c[col("week")] > a ? c[col("week")] : a), "");
  const pick = (cat) => rows.filter((c) => c[col("week")] === week && c[col("category")] === cat)
    .sort((a, b) => +a[col("weekly_rank")] - +b[col("weekly_rank")]).map((c) => c[col("show_title")]);
  // Netflix ranks seasons separately (FROM S1/S2/S3), so the US list can have fewer than 10 different
  // titles. Fill the rest from Netflix's official worldwide English list for the same week.
  const g = await fetch("https://www.netflix.com/tudum/top10/data/all-weeks-global.tsv", { headers: { "User-Agent": UA } });
  const gl = (await g.text()).split("\n"), gh = gl[0].split("\t"), gc = (n) => gh.indexOf(n);
  const grows = gl.slice(1).map((l) => l.split("\t")).filter((c) => c[gc("week")] === week);
  const gpick = (cat) => grows.filter((c) => c[gc("category")] === cat)
    .sort((a, b) => +a[gc("weekly_rank")] - +b[gc("weekly_rank")]).map((c) => c[gc("show_title")]);
  return { week, shows: [...pick("TV"), ...gpick("TV (English)")], movies: [...pick("Films"), ...gpick("Films (English)")] };
}

async function withPage(browser, url, fn) {
  const ctx = await browser.newContext({ userAgent: UA, locale: "en-US" });
  const page = await ctx.newPage();
  try { return await fn(page); } finally { await ctx.close(); }
}
async function scroll(page) {
  await page.waitForTimeout(6000);
  for (let i = 0; i < 6; i++) { await page.mouse.wheel(0, 2000); await page.waitForTimeout(1000); }
}

async function disney(browser) {
  return withPage(browser, "", async (p) => {
    await p.goto("https://www.disneyplus.com/", { waitUntil: "domcontentloaded", timeout: 60000 });
    await scroll(p);
    const row = (src) => p.evaluate((src) => {
      const re = new RegExp(src, "i");
      const h = [...document.querySelectorAll("h1,h2,h3,h4,span,div,p")].find((e) => e.children.length === 0 && re.test((e.innerText || "").trim()));
      if (!h) return [];
      let c = h;
      for (let i = 0; i < 8 && c; i++) { c = c.parentElement; if (c && c.querySelectorAll("a img, a[aria-label], img[alt]").length >= 5) break; }
      const out = [];
      (c ? c.querySelectorAll("a") : []).forEach((a) => {
        const t = (a.getAttribute("aria-label") || (a.querySelector("img") && a.querySelector("img").getAttribute("alt")) || a.getAttribute("title") || "").trim();
        if (t && !out.includes(t) && t.length < 120) out.push(t);
      });
      return out;
    }, src);
    return { shows: await row("Top 10 Series in the US today"), movies: await row("Top 10 Movies in the US today") };
  });
}

async function prime(browser) {
  return withPage(browser, "", async (p) => {
    const found = {};
    const pending = [];
    p.on("response", (r) => {
      if (!/getLandingPage/.test(r.url())) return;
      pending.push((async () => { try {
        const walk = (o) => {
          if (Array.isArray(o)) return o.forEach(walk);
          if (!o || typeof o !== "object") return;
          const t = o.title || o.text;
          if (typeof t === "string" && /^Top 10 in the US/.test(t) && Array.isArray(o.entities))
            found[t] = o.entities.map((e) => e.title || e.displayTitle || "").filter(Boolean);
          Object.values(o).forEach(walk);
        };
        walk(await r.json());
      } catch {} })());
    });
    await p.goto("https://www.amazon.com/gp/video/storefront", { waitUntil: "domcontentloaded", timeout: 60000 });
    await scroll(p);
    await Promise.all(pending);
    return { mixed: found["Top 10 in the US"] || Object.values(found)[0] || [] };
  });
}

async function apple(browser) {
  return withPage(browser, "", async (p) => {
    await p.goto("https://tv.apple.com/us", { waitUntil: "domcontentloaded", timeout: 60000 });
    await scroll(p);
    const html = await p.content();
    const shelf = (h, next) => {
      const i = html.indexOf(">" + h + "<"), j = html.indexOf(next, i + 20);
      if (i < 0) return [];
      const seg = html.slice(i, j > i ? j : i + 80000);
      const out = [];
      for (const m of seg.matchAll(/href="https:\/\/tv\.apple\.com\/us\/(?:show|movie)\/([a-z0-9-]+)\/umc\.cmc\.[a-z0-9]+/g)) {
        const t = m[1].replace(/-/g, " ");
        if (!out.includes(t)) out.push(t);
      }
      return out;
    };
    return { shows: shelf("Top 10 TV Shows", "Top 10 Movies"), movies: shelf("Top 10 Movies", '<h2') };
  });
}

const JW_Q = `query P($country: Country!, $language: Language!, $first: Int!, $sort: PopularTitlesSorting!, $filter: TitleFilter) {
  popularTitles(country: $country, first: $first, sortBy: $sort, filter: $filter) { edges { node { objectType
    content(country: $country, language: $language) { title posterUrl externalIds { imdbId tmdbId } } } } } }`;
async function justwatch(pkg, kind) {
  const r = await fetch("https://apis.justwatch.com/graphql", {
    method: "POST", headers: { "Content-Type": "application/json", "User-Agent": UA },
    body: JSON.stringify({ query: JW_Q, variables: { country: "US", language: "en", first: 20, sort: "TRENDING", filter: { packages: [pkg], objectTypes: [kind] } } }),
  });
  const edges = ((await r.json()).data || {}).popularTitles?.edges || [];
  const out = [];
  for (const e of edges) {
    const c = e.node.content, ids = c.externalIds || {};
    const type = kind === "MOVIE" ? "movie" : "series";
    let m;
    if (ids.imdbId || ids.tmdbId) {
      const d = ids.tmdbId ? await tmdb(`/${type === "movie" ? "movie" : "tv"}/${ids.tmdbId}`) : null;
      m = { id: ids.imdbId || `tmdb:${ids.tmdbId}`, type, name: c.title,
        poster: d && d.poster_path ? `https://image.tmdb.org/t/p/w342${d.poster_path}` : undefined, posterShape: "poster" };
    } else m = await resolve(c.title, type);
    if (m && !out.some((x) => x.id === m.id)) out.push({ ...m, rank: out.length + 1 });
    if (out.length >= 10) break;
  }
  return out;
}

// Every Top 10 shows 10: if an official list comes up short (Apple's page loads its 10th title late),
// the rest comes from that service's JustWatch chart.
const JW_PKG = { disney: "dnp", prime: "amp", apple: "atp", netflix: "nfx" };
async function fillTo10(service, metas, kind) {
  if (metas.length >= 10 || !JW_PKG[service]) return metas;
  const extra = await safely(`${service} fill`, () => justwatch(JW_PKG[service], kind), []);
  const out = [...metas];
  for (const m of extra) { if (out.length >= 10) break; if (!out.some((x) => x.id === m.id)) out.push(m); }
  return out.map((m, i) => ({ ...m, rank: i + 1 }));
}

// ---------- main ----------
async function safely(name, fn, fallback) {
  try { return await fn(); } catch (e) { console.log(`${name}: ${e.message}`); return fallback; }
}

const lists = [];
const add = async (service, id, name, source, metas) => {
  metas = await fillTo10(service, metas || [], /movies/.test(id) ? "MOVIE" : "SHOW");
  if (metas && metas.length) lists.push({ id, service, name, source, metas });
  console.log(`${id}: ${metas ? metas.length : 0} | ${(metas || []).slice(0, 4).map((m) => m.name).join(", ")}`);
};

const nf = await safely("netflix", netflix, null);
if (nf) {
  await add("netflix", "top10-netflix-shows", "Top 10 Shows in the U.S. This Week", `Netflix official, week of ${nf.week}`, await toMetas(nf.shows, "series", [8]));
  await add("netflix", "top10-netflix-movies", "Top 10 Movies in the U.S. This Week", `Netflix official, week of ${nf.week}`, await toMetas(nf.movies, "movie", [8]));
}

const browser = await chromium.launch({ headless: true, ...(fs.existsSync("/Applications/Google Chrome.app") ? { executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" } : {}) });
const dp = await safely("disney", () => disney(browser), { shows: [], movies: [] });
await add("disney", "top10-disney-shows", "Top 10 Series in the US Today", "Disney+ official", await toMetas(dp.shows, "series", [337]));
await add("disney", "top10-disney-movies", "Top 10 Movies in the US Today", "Disney+ official", await toMetas(dp.movies, "movie", [337]));
await sleep(3000);
const pv = await safely("prime", () => prime(browser), { mixed: [] });
const pvAll = await toMetas(pv.mixed, null, [9, 119]);
await add("prime", "top10-prime", "Top 10 in the US Today", "Prime Video official", pvAll);
await sleep(3000);
const ap = await safely("apple", () => apple(browser), { shows: [], movies: [] });
await add("apple", "top10-apple-shows", "Top 10 TV Shows", "Apple TV official", await toMetas(ap.shows, "series", [350, 2]));
await add("apple", "top10-apple-movies", "Top 10 Movies", "Apple TV official", await toMetas(ap.movies, "movie", [350, 2]));
await browser.close();

for (const [service, pkg, label] of [["max", "mxx", "HBO Max"], ["paramount", "pmp", "Paramount+"], ["hulu", "hlu", "Hulu"], ["peacock", "pct", "Peacock"], ["crunchyroll", "cru", "Crunchyroll"]]) {
  await add(service, `top10-${service}-shows`, "Top 10 Shows Today", `JustWatch daily US chart for ${label}`, await safely(service, () => justwatch(pkg, "SHOW"), []));
  await add(service, `top10-${service}-movies`, "Top 10 Movies Today", `JustWatch daily US chart for ${label}`, await safely(service, () => justwatch(pkg, "MOVIE"), []));
}

// Keep yesterday's list for any source that failed today, so a row never goes empty.
const old = fs.existsSync("top10.json") ? JSON.parse(fs.readFileSync("top10.json", "utf8")).lists || [] : [];
for (const o of old) if (!lists.some((l) => l.id === o.id)) { lists.push({ ...o, stale: true }); console.log(`${o.id}: kept yesterday's list`); }

// Hero trailers: the official YouTube trailer of each service's #1 show today (iGuani plays it, muted,
// in the big hero when that service's tile is selected).
async function trailerFor(meta) {
  let id = meta.id.startsWith("tmdb:") ? meta.id.slice(5) : null, kind = meta.type === "movie" ? "movie" : "tv";
  if (!id) {
    const f = await tmdb(`/find/${meta.id}?external_source=imdb_id`);
    const hit = f && ((f.tv_results || [])[0] || (f.movie_results || [])[0]);
    if (!hit) return null;
    id = hit.id; kind = (f.tv_results || []).length ? "tv" : "movie";
  }
  const v = await tmdb(`/${kind}/${id}/videos?language=en-US`);
  const vids = ((v && v.results) || []).filter((x) => x.site === "YouTube" && /Trailer|Teaser/.test(x.type));
  vids.sort((a, b) => (b.official - a.official) || ((b.type === "Trailer") - (a.type === "Trailer")) || (b.published_at || "").localeCompare(a.published_at || ""));
  return vids[0] ? `https://www.youtube.com/watch?v=${vids[0].key}` : null;
}
const trailers = {};
for (const svc of ["netflix", "hulu", "disney", "max", "prime", "apple", "paramount", "peacock", "crunchyroll"]) {
  const list = lists.find((l) => l.service === svc && /shows|prime$/.test(l.id)) || lists.find((l) => l.service === svc);
  for (const m of (list ? list.metas : []).slice(0, 3)) {          // #1 show, or the next one that has a trailer
    const t = await safely(`${svc} trailer`, () => trailerFor(m), null);
    if (t) { trailers[svc] = { show: m.name, youtube: t }; break; }
  }
  console.log(`trailer ${svc}: ${trailers[svc] ? trailers[svc].show + " " + trailers[svc].youtube : "none"}`);
}

// Trending Movies for the home page: TMDB's weekly trending, but only films already out digitally
// (rent/buy/streaming = release type 4, or disc = 5) in the US, or anywhere if there's no US date.
// Films that are still only in cinemas have nothing but camera recordings, so they're left out.
async function trendingDigital() {
  const out = [], now = Date.now();
  for (let page = 1; page <= 5 && out.length < 40; page++) {
    const t = await tmdb(`/trending/movie/week?page=${page}`);
    for (const m of (t && t.results) || []) {
      if (out.length >= 40) break;
      const d = await tmdb(`/movie/${m.id}?append_to_response=release_dates,external_ids`);
      const rel = ((d && d.release_dates && d.release_dates.results) || []);
      const us = rel.find((r) => r.iso_3166_1 === "US");
      const dates = (us ? [us] : rel).flatMap((r) => r.release_dates || []).filter((x) => x.type === 4 || x.type === 5);
      const out_digitally = dates.some((x) => Date.parse(x.release_date) <= now);
      const imdb = d && d.external_ids && d.external_ids.imdb_id;
      if (!out_digitally || !imdb || !m.poster_path) continue;
      out.push({ id: imdb, type: "movie", name: m.title, poster: `https://image.tmdb.org/t/p/w342${m.poster_path}`,
        background: m.backdrop_path ? `https://image.tmdb.org/t/p/w1280${m.backdrop_path}` : undefined,
        description: m.overview, releaseInfo: (m.release_date || "").slice(0, 4), posterShape: "poster" });
    }
  }
  return out;
}
const trending = await safely("trending digital", trendingDigital, []);
console.log(`trending digital: ${trending.length} | ${trending.slice(0, 6).map((m) => m.name).join(", ")}`);

// TMDB sometimes has no poster under the id JustWatch gives (A Christmas Carol, 2019): take the one Stremio shows.
for (const m of lists.flatMap((l) => l.metas).filter((x) => !x.poster && /^tt\d+$/.test(x.id))) {
  const url = `https://images.metahub.space/poster/medium/${m.id}/img`;
  const r = await fetch(url, { method: "HEAD" }).catch(() => null);
  if (r && r.ok) { m.poster = url; console.log(`backup poster: ${m.name}`); }
  else console.log(`no poster anywhere: ${m.name}`);
}

fs.writeFileSync("top10.json", JSON.stringify({ updated: new Date().toISOString(), lists, trailers, trending }, null, 1));
console.log(`wrote top10.json with ${lists.length} lists`);
